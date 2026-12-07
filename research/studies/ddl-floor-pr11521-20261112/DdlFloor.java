import com.arcadedb.Constants;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * What does a schema statement cost on disk, and what batching buys. Single file, engine API only.
 *
 * <pre>
 * java -cp 'lib/*:cls' DdlFloor --label jdk25 --jvm 1 --dir /path/on/the/disk/under/test [--reps 10]
 *      [--variants perstmt,script,bulk,tx,nofsync,reopen] [--mark] [--big 100000]
 * </pre>
 *
 * Variants (each repeated --reps times, every repetition in a fresh database in this JVM):
 * perstmt: the 10 statements one by one with db.command("sql", ...), each timed alone;
 * script: all 10 in one db.command("sqlscript", ...);
 * bulk: all 10 inside Schema.bulkChange(...);
 * tx: all 10 between begin() and commit();
 * nofsync: as perstmt with GlobalConfiguration.FILE_SYNC off (a counterfactual, not a setting to run with);
 * reopen: as perstmt, but in a database that was created, given one type, closed and opened again (PR 11521: the first schema write of an open).
 *
 * Output: one tab-separated line per measurement on stdout (STMT, BATCH, EVT, FSYNC, BIG, INFO, ERR).
 * With --mark, a stat() of /DDLMARK-... is issued before each statement so that an strace of the run
 * can attribute fsync calls to statements.
 */
public class DdlFloor {
  static final Pattern VERSION = Pattern.compile("\"schemaVersion\"\\s*:\\s*(\\d+)");
  static final String[] NAMES = { "CREATE VERTEX TYPE", "CREATE PROPERTY key STRING", "CREATE PROPERTY seq LONG",
      "CREATE INDEX (key) UNIQUE", "CREATE INDEX (seq) NOTUNIQUE" };

  static String label = "x";
  static String jvm = "0";
  static boolean mark = false;

  public static void main(final String[] args) throws Exception {
    final Map<String, String> o = new HashMap<>();
    for (int i = 0; i < args.length; i++) {
      if (args[i].equals("--mark"))
        mark = true;
      else if (args[i].startsWith("--"))
        o.put(args[i].substring(2), args[++i]);
    }
    label = o.getOrDefault("label", "x");
    jvm = o.getOrDefault("jvm", "0");
    final String dir = o.get("dir");
    final int reps = Integer.parseInt(o.getOrDefault("reps", "10"));
    final int big = Integer.parseInt(o.getOrDefault("big", "0"));
    final String[] variants = o.getOrDefault("variants", "perstmt,script,bulk,tx,nofsync,reopen").split(",");

    out("INFO", "engine", Constants.getRawVersion() + " build " + Constants.getBuildNumber());
    out("INFO", "java", System.getProperty("java.vendor") + " " + System.getProperty("java.version"));
    out("INFO", "dir", dir);
    out("INFO", "fileSync", String.valueOf(GlobalConfiguration.FILE_SYNC.getValueAsBoolean()));
    out("INFO", "schemaBulkDDLScript", String.valueOf(GlobalConfiguration.SCHEMA_BULK_DDL_SCRIPT.getValueAsBoolean()));

    for (final String variant : variants)
      for (int r = 0; r < reps; r++) {
        try {
          round(variant, r, dir);
        } catch (final Throwable t) {
          out("ERR", variant + "-" + r, t.toString());
          GlobalConfiguration.FILE_SYNC.setValue(true);
        }
      }

    try {
      fsyncMicro(dir, 200);
    } catch (final Throwable t) {
      out("ERR", "fsync-micro", t.toString());
    }
    if (big > 0)
      try {
        bigIndex(dir, big);
      } catch (final Throwable t) {
        out("ERR", "big", t.toString());
      }
  }

  static String[] tenStatements() {
    final List<String> s = new ArrayList<>();
    for (final String t : new String[] { "A", "B" }) {
      s.add("CREATE VERTEX TYPE " + t);
      s.add("CREATE PROPERTY " + t + ".key STRING");
      s.add("CREATE PROPERTY " + t + ".seq LONG");
      s.add("CREATE INDEX ON " + t + " (key) UNIQUE");
      s.add("CREATE INDEX ON " + t + " (seq) NOTUNIQUE");
    }
    return s.toArray(new String[0]);
  }

  static void round(final String variant, final int r, final String dir) throws Exception {
    final String path = dir + File.separator + variant + "_" + r;
    deleteTree(new File(path));
    final String[] st = tenStatements();
    final String id = variant + "-" + r;

    try (final DatabaseFactory factory = new DatabaseFactory(path)) {
      final File f = new File(path);
      long t = System.nanoTime();
      Database db = factory.create();
      evt(variant, r, "create_db", ms(t));

      if (variant.equals("reopen")) {
        // the first schema write of an OPEN of an existing database: create, one type, close, open, then the ten statements
        exec(db, "CREATE VERTEX TYPE S0");
        db.close();
        db = factory.open();
      }
      final long v0 = schemaVersion(f);
      if (variant.equals("perstmt") || variant.equals("nofsync") || variant.equals("reopen")) {
        if (variant.equals("nofsync"))
          GlobalConfiguration.FILE_SYNC.setValue(false);
        double total = 0;
        long vPrev = v0;
        for (int i = 0; i < st.length; i++) {
          mark(id + "-" + i);
          final long t0 = System.nanoTime();
          exec(db, st[i]);
          final double d = ms(t0);
          final long v1 = schemaVersion(f);
          total += d;
          stmt(variant, r, i, NAMES[i % NAMES.length], d, v1 - vPrev);
          vPrev = v1;
        }
        mark(id + "-end");
        batch(variant, r, total, schemaVersion(f) - v0);
        GlobalConfiguration.FILE_SYNC.setValue(true);
      } else {
        final String[] script = st;
        mark(id + "-0");
        final long t0 = System.nanoTime();
        switch (variant) {
        case "script":
          db.command("sqlscript", String.join(";\n", script) + ";").close();
          break;
        case "bulk":
          final Database dbf = db;
          db.getSchema().bulkChange(() -> {
            for (final String s : script)
              exec(dbf, s);
          });
          break;
        case "tx":
          db.begin();
          for (final String s : script)
            exec(db, s);
          db.commit();
          break;
        default:
          throw new IllegalArgumentException(variant);
        }
        final double d = ms(t0);
        mark(id + "-end");
        batch(variant, r, d, schemaVersion(f) - v0);
      }

      // The first rows and the reopen, in the same database
      for (int k = 0; k < 2; k++) {
        t = System.nanoTime();
        db.begin();
        final MutableVertex v = db.newVertex("A");
        v.set("key", "k" + k);
        v.set("seq", (long) k);
        v.save();
        db.commit();
        evt(variant, r, k == 0 ? "first_insert" : "second_insert", ms(t));
      }
      t = System.nanoTime();
      db.close();
      evt(variant, r, "close", ms(t));
      t = System.nanoTime();
      db = factory.open();
      evt(variant, r, "reopen", ms(t));
      db.drop();
    }
    deleteTree(new File(path));
  }

  /** The cost of the files a schema write touches, on this disk, without the engine: 2 files fsync'd + 1 directory fsync. */
  static void fsyncMicro(final String dir, final int n) throws IOException {
    final Path d = Paths.get(dir, "fsync-micro");
    deleteTree(d.toFile());
    Files.createDirectories(d);
    final byte[] buf = new byte[4096];
    Arrays.fill(buf, (byte) 'x');
    final double[] file = new double[n];
    final double[] dirForce = new double[n];
    final double[] emu = new double[n];
    final double[] emu1 = new double[n];
    final double[] noSyncWrite = new double[n];
    final Path target = d.resolve("schema.json");
    Files.write(target, buf);
    for (int i = 0; i < n; i++) {
      // one fsync of a 4 KiB file
      final Path p = d.resolve("f" + i);
      try (final FileChannel c = FileChannel.open(p, StandardOpenOption.CREATE, StandardOpenOption.WRITE)) {
        c.write(ByteBuffer.wrap(buf));
        final long t = System.nanoTime();
        c.force(true);
        file[i] = ms(t);
      }
      // one fsync of the directory
      try (final FileChannel dc = FileChannel.open(d, StandardOpenOption.READ)) {
        final long t = System.nanoTime();
        dc.force(true);
        dirForce[i] = ms(t);
      }
      // what writeSchemaFile does, in order: tmp + fsync + rename (prev), tmp + fsync + rename (new) + directory fsync
      final long t = System.nanoTime();
      for (final String name : new String[] { "schema.prev.json", "schema.json" }) {
        final Path tmp = Files.createTempFile(d, name + ".", ".tmp");
        try (final FileChannel c = FileChannel.open(tmp, StandardOpenOption.WRITE)) {
          c.write(ByteBuffer.wrap(buf));
          c.force(true);
        }
        Files.move(tmp, d.resolve(name), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
      }
      try (final FileChannel dc = FileChannel.open(d, StandardOpenOption.READ)) {
        dc.force(true);
      }
      emu[i] = ms(t);
      // the same with the schema.prev.json copy not fsync'd (its own file data), schema.json fsync'd and the directory fsync'd
      final long t3 = System.nanoTime();
      {
        final Path tmpPrev = Files.createTempFile(d, "schema.prev.json.", ".tmp");
        Files.write(tmpPrev, buf);
        Files.move(tmpPrev, d.resolve("schema.prev.json"), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        final Path tmpNew = Files.createTempFile(d, "schema.json.", ".tmp");
        try (final FileChannel c = FileChannel.open(tmpNew, StandardOpenOption.WRITE)) {
          c.write(ByteBuffer.wrap(buf));
          c.force(true);
        }
        Files.move(tmpNew, d.resolve("schema.json"), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        try (final FileChannel dc = FileChannel.open(d, StandardOpenOption.READ)) {
          dc.force(true);
        }
      }
      emu1[i] = ms(t3);
      // the same without any fsync
      final long t2 = System.nanoTime();
      for (final String name : new String[] { "schema.prev.json", "schema.json" }) {
        final Path tmp = Files.createTempFile(d, name + ".", ".tmp");
        Files.write(tmp, buf);
        Files.move(tmp, d.resolve(name), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
      }
      noSyncWrite[i] = ms(t2);
    }
    for (int i = 0; i < n; i++) {
      out("FSYNC", "file_force", String.format(Locale.ROOT, "%d\t%.4f", i, file[i]));
      out("FSYNC", "dir_force", String.format(Locale.ROOT, "%d\t%.4f", i, dirForce[i]));
      out("FSYNC", "schema_write_emulation_2files_1dir", String.format(Locale.ROOT, "%d\t%.4f", i, emu[i]));
      out("FSYNC", "schema_write_emulation_1file_1dir", String.format(Locale.ROOT, "%d\t%.4f", i, emu1[i]));
      out("FSYNC", "schema_write_emulation_no_fsync",String.format(Locale.ROOT, "%d\t%.4f", i, noSyncWrite[i]));
    }
    deleteTree(d.toFile());
  }

  /** CREATE INDEX on a type that already holds n rows (the index build, not the DDL floor). */
  static void bigIndex(final String dir, final int n) throws Exception {
    final String path = dir + File.separator + "big";
    deleteTree(new File(path));
    try (final DatabaseFactory factory = new DatabaseFactory(path)) {
      final Database db = factory.create();
      exec(db, "CREATE VERTEX TYPE C");
      exec(db, "CREATE PROPERTY C.key STRING");
      exec(db, "CREATE PROPERTY C.seq LONG");
      long t = System.nanoTime();
      final int batch = 10000;
      for (int i = 0; i < n; i += batch) {
        db.begin();
        for (int j = i; j < Math.min(n, i + batch); j++) {
          final MutableVertex v = db.newVertex("C");
          v.set("key", "key-" + j);
          v.set("seq", (long) j);
          v.save();
        }
        db.commit();
      }
      out("BIG", "insert_rows", String.format(Locale.ROOT, "%d\t%.2f", n, ms(t)));
      t = System.nanoTime();
      exec(db, "CREATE INDEX ON C (key) UNIQUE");
      out("BIG", "create_index_key_unique", String.format(Locale.ROOT, "%d\t%.2f", n, ms(t)));
      t = System.nanoTime();
      exec(db, "CREATE INDEX ON C (seq) NOTUNIQUE");
      out("BIG", "create_index_seq_notunique", String.format(Locale.ROOT, "%d\t%.2f", n, ms(t)));
      db.drop();
    }
    deleteTree(new File(path));
  }

  // ---------------------------------------------------------------- helpers

  static void exec(final Database db, final String sql) {
    final ResultSet rs = db.command("sql", sql);
    while (rs.hasNext())
      rs.next();
    rs.close();
  }

  /** schema.json's own generation counter: it moves once per write of the file. */
  static long schemaVersion(final File dbDir) {
    try {
      final String s = new String(Files.readAllBytes(new File(dbDir, "schema.json").toPath()), StandardCharsets.UTF_8);
      final Matcher m = VERSION.matcher(s);
      return m.find() ? Long.parseLong(m.group(1)) : -1;
    } catch (final IOException e) {
      return -2;
    }
  }

  static void mark(final String what) {
    if (mark) {
      Files.exists(Paths.get("/DDLMARK-" + what));
      // PR 11521: the stat() marker did not show in the strace of the first run; the wall clock does: summarize.py joins the
      // strace -ttt lines to these by time (both CLOCK_REALTIME, microseconds)
      final Instant n = Instant.now();
      out("MARK", what, String.valueOf(n.getEpochSecond() * 1_000_000L + n.getNano() / 1000));
    }
  }

  static double ms(final long since) {
    return (System.nanoTime() - since) / 1e6;
  }

  static void out(final String kind, final String name, final String value) {
    System.out.println(kind + "\t" + label + "\t" + jvm + "\t" + name + "\t" + value);
  }

  static void stmt(final String variant, final int r, final int i, final String name, final double ms, final long writes) {
    out("STMT", variant, String.format(Locale.ROOT, "%d\t%d\t%s\t%.4f\t%d", r, i, name, ms, writes));
  }

  static void batch(final String variant, final int r, final double ms, final long writes) {
    out("BATCH", variant, String.format(Locale.ROOT, "%d\t%.4f\t%d", r, ms, writes));
  }

  static void evt(final String variant, final int r, final String name, final double ms) {
    out("EVT", variant, String.format(Locale.ROOT, "%d\t%s\t%.4f", r, name, ms));
  }

  static void deleteTree(final File f) {
    if (!f.exists())
      return;
    final File[] children = f.listFiles();
    if (children != null)
      for (final File c : children)
        deleteTree(c);
    f.delete();
  }
}
