// REMOVE WHEN: the verdict of export-compression-pr11540-20261112 is posted or dropped and its raw/ files are read.
// The settings of ArcadeData/arcadedb PR 11540 (compressionLevel, compressionThreads) as the user meets them: the SQL WITH clause, the Exporter setters, the settings map
// (what the Python bindings and the HTTP path pass), the command-line parser. One JVM per (JDK, engine); a tiny database (300 vertices with float[768], so a file spans three
// 1 MiB chunks); every case gets its own directory, and what is left in it after the call is recorded (README, rule R: nothing after a refusal).
// Compiled against the base jars: the setters are called by reflection, so the same class runs on the base (where they must be missing: the control).
// One JSON row per case on --out: {"phase":"case","id","group","desc","result":"ok|refused","exc","error","dir":[name:bytes,...],"gz_ok","java_len","java_lines","records_sha256","header_ok"}.
import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.integration.exporter.Exporter;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.ByteArrayOutputStream;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.PrintStream;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.stream.Stream;
import java.util.zip.GZIPInputStream;

public final class SettingsProbe {
  /** name = the file name of the case (p-ID.jsonl.tgz); the SQL statement takes it as file://name and the engine writes it below ./exports of the working directory (the way ExportProbe of the PR 11524 study ran). */
  interface Body {
    void run(String name) throws Throwable;
  }

  static String engine;
  static String jdk;
  static Path root;
  static PrintStream out;
  static Path manifest;
  static Database db;
  static String dbcliPath;
  static final StringBuilder man = new StringBuilder();

  public static void main(final String[] args) throws Exception {
    final Map<String, String> o = new HashMap<>();
    for (int i = 0; i < args.length; i++)
      o.put(args[i].substring(2), args[++i]);
    engine = o.get("engine");
    root = Paths.get(o.get("work")).toAbsolutePath().normalize();
    manifest = Paths.get(o.get("manifest")).toAbsolutePath().normalize();
    jdk = System.getProperty("java.version");
    Files.createDirectories(root);
    Files.createDirectories(Paths.get(o.get("out")).toAbsolutePath().getParent());
    out = new PrintStream(new FileOutputStream(o.get("out"), true), true, "UTF-8");
    final String build = Constants.getBuildNumber();
    if (build == null || !build.contains(o.get("expect-build")))
      throw new IllegalStateException("engine build " + build + " does not contain " + o.get("expect-build"));
    row("env", "\"engine_build\":" + q(build) + ",\"java_version\":" + q(jdk) + ",\"cpus\":" + Runtime.getRuntime().availableProcessors());

    db = fill(new DatabaseFactory(root.resolve("db").toString()).create(), 300, 768);
    // the command line opens its database itself: a second one, closed here
    dbcliPath = root.resolve("dbcli").toString();
    final Database cli = fill(new DatabaseFactory(dbcliPath).create(), 40, 16);
    cli.close();

    // ---- controls (both engines): a plain export, and a plain WITH clause that exists in both
    sql("P00", "ctl", "(no WITH clause)", "");
    sql("P00b", "ctl", "overwrite = true", "overwrite = true");
    // ---- the SQL WITH clause: what the PR accepts
    sql("P01", "ok", "compressionLevel = 1", "compressionLevel = 1");
    sql("P02", "ok", "compressionLevel = 0", "compressionLevel = 0");
    sql("P03", "ok", "compressionLevel = 9", "compressionLevel = 9");
    sql("P04", "ok", "compressionThreads = 0", "compressionThreads = 0");
    sql("P05", "ok", "compressionThreads = 1", "compressionThreads = 1");
    sql("P06", "ok", "compressionThreads = 4", "compressionThreads = 4");
    sql("P07", "ok", "compressionThreads = -1", "compressionThreads = -1");
    sql("P08", "ok", "compressionThreads = 256", "compressionThreads = 256");
    sql("P09", "ok", "compressionLevel = 1, compressionThreads = 2", "compressionLevel = 1, compressionThreads = 2");
    // ---- refused (the PR: out-of-range or non-integer values refused before anything is written; a misspelled name gets a did-you-mean)
    sql("P11", "refuse", "compresionLevel = 1 (misspelled name)", "compresionLevel = 1");
    sql("P12", "refuse", "compresionThreads = 2 (misspelled name)", "compresionThreads = 2");
    sql("P13", "refuse", "compressionLevel = 10", "compressionLevel = 10");
    sql("P14", "refuse", "compressionLevel = -1", "compressionLevel = -1");
    sql("P15", "refuse", "compressionLevel = 'abc'", "compressionLevel = 'abc'");
    sql("P16", "refuse", "compressionThreads = 257", "compressionThreads = 257");
    sql("P17", "refuse", "compressionThreads = -2", "compressionThreads = -2");
    sql("P18", "refuse", "compressionLevel = 'true'", "compressionLevel = 'true'");
    sql("P19", "refuse", "compressionLevel = true", "compressionLevel = true");
    sql("P20", "refuse", "compressionLevel = '' (empty value)", "compressionLevel = ''");
    sql("P21", "refuse", "compressionThreads = '' (empty value)", "compressionThreads = ''");
    sql("P22", "refuse", "compressionThreads = 'abc'", "compressionThreads = 'abc'");
    sql("P23", "refuse", "compressionLevel = 1.5", "compressionLevel = 1.5");
    // ---- information (not claims of the PR)
    sql("P24", "info", "compressionLevel = '6' (a string with a number)", "compressionLevel = '6'");
    sql("P25", "info", "compressionLevel = ' 6 ' (blanks around the number)", "compressionLevel = ' 6 '");
    sql("P26", "info", "COMPRESSIONLEVEL = 1 (name in capitals)", "COMPRESSIONLEVEL = 1");
    sql("P27", "info", "compressionLevel = 6.0", "compressionLevel = 6.0");
    // ---- the other two formats go through the same stream opener
    sql("P28", "ok", "format = 'graphml', compressionLevel = 1, compressionThreads = 4", "format = 'graphml', compressionLevel = 1, compressionThreads = 4");
    sql("P29", "ok", "format = 'graphson', compressionLevel = 0, compressionThreads = 0", "format = 'graphson', compressionLevel = 0, compressionThreads = 0");
    // ---- the Exporter API
    api("A01", "refuse", "setCompressionLevel(10)", ex -> setter(ex, "setCompressionLevel", 10));
    api("A02", "refuse", "setCompressionLevel(-1)", ex -> setter(ex, "setCompressionLevel", -1));
    api("A03", "refuse", "setCompressionThreads(257)", ex -> setter(ex, "setCompressionThreads", 257));
    api("A04", "refuse", "setCompressionThreads(-2)", ex -> setter(ex, "setCompressionThreads", -2));
    api("A05", "ok", "setCompressionLevel(1).setCompressionThreads(2)", ex -> {
      setter(ex, "setCompressionLevel", 1);
      setter(ex, "setCompressionThreads", 2);
    });
    api("A06", "ok", "settings map {compressionLevel=9, compressionThreads=0, verboseLevel=1}",
        ex -> ex.setSettings(Map.of("compressionLevel", "9", "compressionThreads", "0", "verboseLevel", "1")));
    api("A07", "refuse", "settings map {compresionLevel=1}", ex -> ex.setSettings(Map.of("compresionLevel", "1")));
    api("A08", "refuse", "settings map {compressionLevel=abc}", ex -> ex.setSettings(Map.of("compressionLevel", "abc")));
    // ---- the command-line parser (needs its own control: C00)
    cli("C00", "ctl", "-d <db> -f <file> -format jsonl -o (no compression option)", List.of());
    cli("C01", "ok", "-compressionLevel 1 -compressionThreads 2", List.of("-compressionLevel", "1", "-compressionThreads", "2"));
    cli("C02", "refuse", "-compressionLevel 10", List.of("-compressionLevel", "10"));
    cli("C03", "refuse", "-compressionThreads 257", List.of("-compressionThreads", "257"));
    cli("C04", "refuse", "-compressionLevel -o (a name is not a value)", List.of("-compressionLevel", "-o"));
    cli("C05", "refuse", "-compresionLevel 1 (misspelled)", List.of("-compresionLevel", "1"));

    db.close();
    Files.writeString(manifest, man.toString(), StandardCharsets.UTF_8, StandardOpenOption.CREATE, StandardOpenOption.APPEND);
    row("done", "\"ok\":true");
    System.exit(0);
  }

  static Database fill(final Database d, final int n, final int dim) {
    d.command("sql", "CREATE VERTEX TYPE Item");
    d.command("sql", "CREATE PROPERTY Item.p_id LONG");
    d.command("sql", "CREATE PROPERTY Item.p_long LONG");
    d.command("sql", "CREATE PROPERTY Item.p_vec ARRAY_OF_FLOATS");
    d.command("sql", "CREATE EDGE TYPE Link");
    final Random r = new Random(20261112L);
    final RID[] rids = new RID[n];
    d.begin();
    for (int i = 0; i < n; i++) {
      final float[] v = new float[dim];
      for (int k = 0; k < dim; k++)
        v[k] = r.nextFloat() * 2f - 1f;
      final MutableVertex mv = d.newVertex("Item");
      mv.set("p_id", (long) i);
      mv.set("p_long", r.nextLong() >> 24);
      mv.set("p_vec", v);
      mv.save();
      rids[i] = mv.getIdentity();
    }
    d.commit();
    d.begin();
    for (int i = 0; i < n; i++) {
      final Vertex src = rids[i].asVertex();
      for (int j = 0; j < 5; j++)
        src.newEdge("Link", rids[(int) (((long) i * 7919 + (j + 1) * 104729L + 13) % n)]);
    }
    d.commit();
    return d;
  }

  // ---------------------------------------------------------------- case runners

  static void sql(final String id, final String group, final String desc, final String with) throws Exception {
    runCase(id, group, "sql", desc, name -> {
      final String clause = with.isEmpty() ? "" : " WITH " + with;
      try (final ResultSet rs = db.command("sql", "EXPORT DATABASE file://" + name + clause)) {
        while (rs.hasNext())
          rs.next();
      }
    });
  }

  interface ExBody {
    void run(Exporter ex) throws Throwable;
  }

  static void api(final String id, final String group, final String desc, final ExBody b) throws Exception {
    runCase(id, group, "api", desc, name -> {
      final Exporter ex = new Exporter(db, "exports/" + name);
      ex.setFormat("jsonl");
      b.run(ex);
      ex.exportDatabase();
    });
  }

  static void cli(final String id, final String group, final String desc, final List<String> extra) throws Exception {
    runCase(id, group, "cli", desc, name -> {
      final List<String> a = new ArrayList<>(List.of("-d", dbcliPath, "-f", "exports/" + name, "-format", "jsonl", "-o"));
      a.addAll(extra);
      new Exporter(a.toArray(new String[0])).exportDatabase();
    });
  }

  /** The Exporter setter by reflection (the base has none: NoSuchMethodException is its refusal). */
  static void setter(final Exporter ex, final String name, final int v) throws Throwable {
    try {
      final Method m = Exporter.class.getMethod(name, int.class);
      m.invoke(ex, v);
    } catch (final InvocationTargetException e) {
      throw e.getCause();
    }
  }

  static void runCase(final String id, final String group, final String kind, final String desc, final Body body) throws Exception {
    final Path dir = Paths.get("exports").toAbsolutePath();
    Files.createDirectories(dir);
    final String name = "p-" + id + ".jsonl.tgz";
    final String prefix = "p-" + id + ".";
    final Path file = dir.resolve(name);
    try (final Stream<Path> s0 = Files.list(dir)) {
      final List<Path> old = new ArrayList<>();
      s0.filter(p -> p.getFileName().toString().startsWith(prefix)).forEach(old::add);
      for (final Path p : old)
        Files.delete(p);
    }
    String result = "ok";
    String exc = "";
    String err = "";
    try {
      body.run(name);
    } catch (final Throwable t) {
      result = "refused";
      exc = t.getClass().getSimpleName();
      final StringBuilder sb = new StringBuilder(String.valueOf(t.getMessage()));
      Throwable c = t.getCause();
      for (int i = 0; c != null && i < 3; i++, c = c.getCause())
        sb.append(" <- ").append(c.getClass().getSimpleName()).append(": ").append(c.getMessage());
      err = sb.toString().replace('\n', ' ').replace('\r', ' ').replace('\t', ' ');
      if (err.length() > 600)
        err = err.substring(0, 600) + "...";
    }
    final List<String> names = new ArrayList<>();
    try (final Stream<Path> s = Files.list(dir)) {
      s.filter(p -> p.getFileName().toString().startsWith(prefix)).sorted().forEach(p -> names.add(p.getFileName() + ":" + sizeOf(p)));
    }
    String gz = "";
    if (Files.exists(file)) {
      try {
        final long[] t = new long[2];
        final String[] sha = new String[2];
        readGz(file, t, sha);
        gz = ",\"gz_ok\":true,\"java_len\":" + t[0] + ",\"java_lines\":" + t[1] + ",\"records_sha256\":" + q(sha[0]) + ",\"header_ok\":" + (sha[1].equals("true"));
      } catch (final Throwable t) {
        gz = ",\"gz_ok\":false,\"gz_error\":" + q(t.getClass().getSimpleName() + ": " + t.getMessage());
      }
      man.append("probe-").append(engine).append('-').append(id).append('\t').append(file).append('\t').append(engine).append('\t').append(id)
          .append("\tprobe\tok\t-\t-\t-\t-\n");
    }
    final StringBuilder dj = new StringBuilder("[");
    for (int i = 0; i < names.size(); i++)
      dj.append(i > 0 ? "," : "").append(q(names.get(i)));
    dj.append(']');
    row("case", "\"id\":" + q(id) + ",\"group\":" + q(group) + ",\"kind\":" + q(kind) + ",\"desc\":" + q(desc) + ",\"result\":" + q(result) + ",\"exc\":" + q(exc)
        + ",\"error\":" + q(err) + ",\"dir\":" + dj + gz);
  }

  /** Reads a gzip export: [length, lines], records sha256 (from the fourth line on) and whether the first two lines are the info and db lines of a JSONL export. */
  static void readGz(final Path f, final long[] t, final String[] sha) throws Exception {
    final MessageDigest rec = MessageDigest.getInstance("SHA-256");
    final ByteArrayOutputStream first = new ByteArrayOutputStream();
    long lines = 0;
    long len = 0;
    try (final InputStream in = new GZIPInputStream(new FileInputStream(f.toFile()), 1 << 16)) {
      final byte[] buf = new byte[1 << 16];
      int r;
      while ((r = in.read(buf)) > 0) {
        len += r;
        for (int i = 0; i < r; i++) {
          if (lines < 2 && first.size() < 4096)
            first.write(buf[i]);
          if (lines >= 3)
            rec.update(buf[i]);
          if (buf[i] == '\n')
            lines++;
        }
      }
    }
    t[0] = len;
    t[1] = lines;
    sha[0] = hex(rec.digest());
    final String head = first.toString(StandardCharsets.UTF_8);
    sha[1] = String.valueOf(head.contains("\"t\":\"info\"") && head.contains("\"t\":\"db\""));
  }

  static long sizeOf(final Path p) {
    try {
      return Files.size(p);
    } catch (final Exception e) {
      return -1;
    }
  }

  static String hex(final byte[] b) {
    final StringBuilder sb = new StringBuilder();
    for (final byte x : b)
      sb.append(String.format("%02x", x));
    return sb.toString();
  }

  static String q(final String s) {
    final StringBuilder sb = new StringBuilder("\"");
    for (int i = 0; i < s.length(); i++) {
      final char c = s.charAt(i);
      if (c == '\\' || c == '"')
        sb.append('\\').append(c);
      else if (c < 0x20)
        sb.append(String.format("\\u%04x", (int) c));
      else
        sb.append(c);
    }
    return sb.append('"').toString();
  }

  static void row(final String phase, final String rest) {
    final String line = "{\"study\":\"export-compression-pr11540-20261112\",\"tool\":\"SettingsProbe\",\"engine\":" + q(engine) + ",\"jdk\":" + q(jdk) + ",\"phase\":" + q(phase)
        + (rest.isEmpty() ? "" : "," + rest) + "}";
    out.println(line);
    System.out.println("ROW " + line);
    System.out.flush();
  }
}
