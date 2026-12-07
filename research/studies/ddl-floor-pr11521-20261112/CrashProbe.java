import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.index.Index;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.DocumentType;
import com.arcadedb.schema.Type;

import java.io.File;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Crash probe for ArcadeData/arcadedb PR 11521 (issue 11514): what is left on disk after a kill -9 during a burst of DDL
 * statements, and does the database reopen with the schema it should have. Engine API only, one class, no test framework.
 * It never kills anything itself: the driver (crash_probe.py) kills it, from outside, at a chosen point.
 *
 * <pre>
 * setup   --dir D [--props N]   create D with type S0 (one property), N properties on each of 10 types W0..W9 when N &gt; 0, close
 * burst   --dir D [--barrier K] open D, run the 10 statements of DdlFloor one by one, close; prints BEGIN/END lines, flushed.
 *                               With --barrier K it blocks on stdin after statement K (the driver kills it there).
 * hold    --dir D               open D, run one CREATE PROPERTY on W0, print READY, block on stdin (kill target for the big schema)
 * bigopen --dir D [--clean]     time open + close of D, print BIGOPEN ms
 * check   --dir D --v0 V --ends N [--mutate none|empty|zeros|half|missing]
 *                               optionally damage schema.prev.json (the states a power failure can leave a copy in), then
 *                               report the files, reopen read-write, report the schema, run CHECK DATABASE, close, report again
 * </pre>
 *
 * Every output line is tab separated, first column the kind. Not compiled by the session that wrote it (the laptop guard
 * forbids javac in a shell): the smoke line in MEASURE-QUEUE.txt is the first compile.
 */
public class CrashProbe {
  static final Pattern VERSION = Pattern.compile("\"schemaVersion\"\\s*:\\s*(\\d+)");

  public static void main(final String[] args) throws Exception {
    final String role = args[0];
    final Map<String, String> o = new HashMap<>();
    for (int i = 1; i < args.length; i++) {
      if (args[i].equals("--clean"))
        o.put("clean", "1");
      else if (args[i].startsWith("--"))
        o.put(args[i].substring(2), args[++i]);
    }
    final String dir = o.get("dir");
    engineLine();
    switch (role) {
    case "setup":
      setup(dir, Integer.parseInt(o.getOrDefault("props", "0")));
      break;
    case "burst":
      burst(dir, Integer.parseInt(o.getOrDefault("barrier", "-1")));
      break;
    case "hold":
      hold(dir);
      break;
    case "bigopen":
      bigopen(dir);
      break;
    case "check":
      check(dir, Long.parseLong(o.getOrDefault("v0", "0")), Integer.parseInt(o.getOrDefault("ends", "0")),
          o.getOrDefault("mutate", "none"));
      break;
    default:
      throw new IllegalArgumentException(role);
    }
  }

  // ------------------------------------------------------------------ roles

  static void setup(final String dir, final int props) {
    try (final DatabaseFactory factory = new DatabaseFactory(dir)) {
      final Database db = factory.create();
      exec(db, "CREATE VERTEX TYPE S0");
      exec(db, "CREATE PROPERTY S0.k STRING");
      if (props > 0) {
        final Database dbf = db;
        db.getSchema().bulkChange(() -> {
          for (int t = 0; t < 10; t++) {
            final DocumentType type = dbf.getSchema().createVertexType("W" + t);
            for (int p = 0; p < props; p++)
              type.createProperty("prop_" + p + "_with_a_longer_name_to_weigh_the_json", Type.STRING);
          }
        });
      }
      db.close();
    }
    p("SETUP_OK", "schemaVersion", String.valueOf(schemaVersion(new File(dir))), "schemaBytes",
        String.valueOf(new File(dir, "schema.json").length()));
  }

  static void burst(final String dir, final int barrier) throws Exception {
    final String[] st = statements();
    try (final DatabaseFactory factory = new DatabaseFactory(dir)) {
      final Database db = factory.open();
      p("V0", String.valueOf(schemaVersion(new File(dir))));
      for (int i = 0; i < st.length; i++) {
        p("BEGIN", String.valueOf(i), st[i]);
        exec(db, st[i]);
        p("END", String.valueOf(i));
        if (i == barrier) {
          p("WAIT", String.valueOf(i));
          System.in.read();
        }
      }
      p("CLOSING");
      db.close();
    }
    p("CLOSED");
  }

  static void hold(final String dir) throws Exception {
    try (final DatabaseFactory factory = new DatabaseFactory(dir)) {
      final Database db = factory.open();
      exec(db, "CREATE PROPERTY W0.extra STRING");
      p("READY");
      System.in.read();
      db.close();
    }
  }

  static void bigopen(final String dir) {
    try (final DatabaseFactory factory = new DatabaseFactory(dir)) {
      final long t = System.nanoTime();
      final Database db = factory.open();
      final double openMs = (System.nanoTime() - t) / 1e6;
      final long t2 = System.nanoTime();
      db.close();
      p("BIGOPEN", String.format(java.util.Locale.ROOT, "%.3f", openMs),
          String.format(java.util.Locale.ROOT, "%.3f", (System.nanoTime() - t2) / 1e6));
    }
  }

  static void check(final String dir, final long v0, final int ends, final String mutate) throws Exception {
    final File d = new File(dir);
    final File prev = new File(d, "schema.prev.json");
    if (mutate.equals("missing") && prev.exists()) {
      // the name lost in a power failure (the copy's rename never reached the directory): the copy is gone
      final long len = prev.length();
      p("MUTATED", mutate, "from", String.valueOf(len), String.valueOf(prev.delete()));
    } else if (!mutate.equals("none") && prev.exists()) {
      // the states a power failure can leave an unflushed file in: length 0, same length of zero bytes, cut in half
      final long len = prev.length();
      try (final RandomAccessFile raf = new RandomAccessFile(prev, "rw")) {
        switch (mutate) {
        case "empty":
          raf.setLength(0);
          break;
        case "zeros":
          raf.seek(0);
          raf.write(new byte[(int) len]);
          break;
        case "half":
          raf.setLength(len / 2);
          break;
        default:
          throw new IllegalArgumentException(mutate);
        }
      }
      p("MUTATED", mutate, "from", String.valueOf(len));
    }
    p("FILES", "before", filesState(d));
    final long svBefore = schemaVersion(d);
    p("SV_OK", String.valueOf(svBefore >= v0 + ends), "sv", String.valueOf(svBefore), "v0", String.valueOf(v0), "ends",
        String.valueOf(ends));

    try (final DatabaseFactory factory = new DatabaseFactory(dir)) {
      final Database db;
      final long t = System.nanoTime();
      try {
        db = factory.open();
      } catch (final Throwable e) {
        p("OPEN_FAIL", e.getClass().getName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ').replace('\t', ' '));
        return;
      }
      p("OPEN_OK", String.format(java.util.Locale.ROOT, "%.3f", (System.nanoTime() - t) / 1e6));
      p("FILES", "after_open", filesState(d));
      p("FELL_BACK", fellBack(db));
      signature(db, ends);
      try {
        final ResultSet rs = db.command("sql", "CHECK DATABASE");
        int rows = 0;
        while (rs.hasNext()) {
          final Result r = rs.next();
          final StringBuilder sb = new StringBuilder();
          for (final String n : new TreeSet<>(r.getPropertyNames())) {
            final Object v = r.getProperty(n);
            sb.append(n).append('=').append(String.valueOf(v).replace('\n', ' ').replace('\t', ' ')).append(';');
          }
          p("CHECK", sb.toString());
          rows++;
        }
        rs.close();
        p("CHECK_ROWS", String.valueOf(rows));
      } catch (final Throwable e) {
        p("CHECK_FAIL", e.getClass().getName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ').replace('\t', ' '));
      }
      db.close();
      p("FILES", "after_close", filesState(d));
    }
  }

  // ------------------------------------------------------------------ the schema the statements build

  static String[] statements() {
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

  /** The schema after k of the ten statements, as a string: type present, properties, indexes. */
  static String expected(final int k) {
    final StringBuilder sb = new StringBuilder();
    for (int t = 0; t < 2; t++) {
      final int n = k - 5 * t; // statements of this type done
      sb.append(t == 0 ? 'A' : 'B').append(':').append(n >= 1 ? 1 : 0).append(',').append(Math.max(0, Math.min(n - 1, 2))).append(',')
          .append(Math.max(0, Math.min(n - 3, 2))).append(' ');
    }
    return sb.toString();
  }

  static void signature(final Database db, final int ends) {
    final Set<String> typeNames = new HashSet<>();
    final Map<String, Integer> props = new HashMap<>();
    final Collection<? extends DocumentType> types = db.getSchema().getTypes();
    for (final DocumentType t : types) {
      typeNames.add(t.getName());
      props.put(t.getName(), t.getPropertyNames().size());
    }
    final Set<String> indexNames = new HashSet<>();
    for (final Index idx : db.getSchema().getIndexes())
      indexNames.add(idx.getName());
    final StringBuilder sb = new StringBuilder();
    for (final String t : new String[] { "A", "B" }) {
      final boolean has = typeNames.contains(t);
      int idx = 0;
      if (indexNames.contains(t + "[key]"))
        idx++;
      if (indexNames.contains(t + "[seq]"))
        idx++;
      sb.append(t).append(':').append(has ? 1 : 0).append(',').append(has ? props.get(t) : 0).append(',').append(idx).append(' ');
    }
    // the observed signature must be the one of some k, and the one of k = ends or ends + 1 (the statement in flight may have landed)
    final List<Integer> ks = new ArrayList<>();
    for (int k = 0; k <= 10; k++)
      if (expected(k).equals(sb.toString()))
        ks.add(k);
    final boolean ok = ks.contains(ends) || ks.contains(ends + 1);
    final boolean unexpectedTypes = !typeNames.contains("S0") || typeNames.size() > 3;
    p("SIG", sb.toString().trim(), "prefix_k", ks.toString(), "ends", String.valueOf(ends), "SIG_OK",
        String.valueOf(ok && !unexpectedTypes), "types", String.valueOf(new TreeSet<>(typeNames)));
  }

  // ------------------------------------------------------------------ helpers

  static String fellBack(final Database db) {
    try {
      final Object s = db.getSchema();
      return String.valueOf(s.getClass().getMethod("isLoadedFromPreviousSchema").invoke(s));
    } catch (final Throwable e) {
      return "unknown(" + e.getClass().getSimpleName() + ")";
    }
  }

  static String filesState(final File d) {
    return "schema=" + fileState(new File(d, "schema.json")) + " prev=" + fileState(new File(d, "schema.prev.json")) + " schemaV="
        + schemaVersion(d) + " prevV=" + schemaVersion(new File(d, "schema.prev.json")) + " lck=" + new File(d, "database.lck").exists();
  }

  /** missing, empty, whole (starts with an object brace, ends with its closing one, braces balanced outside strings) or torn. */
  static String fileState(final File f) {
    if (!f.exists())
      return "missing";
    if (f.length() == 0)
      return "empty";
    try {
      final String s = new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8).trim();
      if (s.isEmpty() || s.charAt(0) != '{' || s.charAt(s.length() - 1) != '}')
        return "torn";
      int depth = 0;
      boolean inStr = false;
      for (int i = 0; i < s.length(); i++) {
        final char c = s.charAt(i);
        if (inStr) {
          if (c == '\\')
            i++;
          else if (c == '"')
            inStr = false;
        } else if (c == '"')
          inStr = true;
        else if (c == '{' || c == '[')
          depth++;
        else if (c == '}' || c == ']')
          depth--;
      }
      return depth == 0 && !inStr ? "whole" : "torn";
    } catch (final Exception e) {
      return "unreadable";
    }
  }

  /** schemaVersion read from a schema file, or -1 when absent or the file does not hold it. */
  static long schemaVersion(final File f) {
    final File file = f.isDirectory() ? new File(f, "schema.json") : f;
    try {
      final String s = new String(Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8);
      final Matcher m = VERSION.matcher(s);
      return m.find() ? Long.parseLong(m.group(1)) : -1;
    } catch (final Exception e) {
      return -2;
    }
  }

  static void engineLine() {
    boolean hasPr = false;
    try {
      Class.forName("com.arcadedb.utility.FileUtils").getField("TEST_FILE_SYNC_HOOK");
      hasPr = true;
    } catch (final Throwable ignore) {
      // the base has no such field: the arm identity proof that does not depend on a directory name
    }
    String jar = "?";
    try {
      jar = DatabaseFactory.class.getProtectionDomain().getCodeSource().getLocation().toString();
    } catch (final Throwable ignore) {
      // keep ?
    }
    p("ENGINE", Constants.getRawVersion(), Constants.getBuildNumber(), "has_pr11521=" + hasPr, jar,
        System.getProperty("java.vendor") + " " + System.getProperty("java.version"));
  }

  static void exec(final Database db, final String sql) {
    final ResultSet rs = db.command("sql", sql);
    while (rs.hasNext())
      rs.next();
    rs.close();
  }

  static void p(final String... cols) {
    System.out.println(String.join("\t", cols));
    System.out.flush();
  }
}
