// REMOVE WHEN: the verdict of export-compression-pr11540-20261112 is posted or dropped and its raw/ files are read.
// One JVM = one engine (base or head of ArcadeData/arcadedb PR 11540) in one (JDK, N) cell: build the database of export-compression-java-20261112 (same generator, same seed),
// export it with the engine's own Exporter, 1 warm-up + REPS timed runs per arm, then verify what each arm wrote. README.md (section 3 and the pre-registered rules in section 4)
// says what is checked. Compiled against the base jars (only API both engines have: Exporter.setSettings(Map)); the head's settings are passed as the settings map.
//   arms of --engine base: B                      (stock)
//   arms of --engine head: H0 H1 H4 H41 HA HN     (see ARMS; H0 threads 0 level 6, HA default, H4 threads 4 level 6, H1 level 1 threads 0, H41 level 1 threads 4, HN level 0)
// Rows go to --out as JSON lines (one object per line, also on stdout prefixed ROW); the kept files of the last repetition go to --work/out/ and are listed in --manifest.
import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.integration.exporter.Exporter;
import com.arcadedb.integration.importer.Importer;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.ByteArrayOutputStream;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.DigestOutputStream;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.stream.Stream;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public final class ExportCompression11540 {
  static final String STUDY = "export-compression-pr11540-20261112";
  static final long SEED = 20261112L;
  static final int DIM = 768;
  static final int EDGES_PER_VERTEX = 5;
  static final int CHUNK = 8192;       // what the exporter's OutputStreamWriter hands to the gzip stream per write
  static final int HEADER_LINES = 3;   // info, db, schema: then the records

  static PrintStream rows;
  static String jdk;
  static String engine;
  static int n;

  /** arm name -> settings map (insertion order = the arm order of the first repetition). */
  static Map<String, Map<String, String>> arms(final String eng) {
    final Map<String, Map<String, String>> a = new LinkedHashMap<>();
    if (eng.equals("base")) {
      a.put("B", Map.of());
      return a;
    }
    a.put("H0", Map.of("compressionThreads", "0", "compressionLevel", "6"));
    a.put("HA", Map.of());
    a.put("H4", Map.of("compressionThreads", "4", "compressionLevel", "6"));
    a.put("H1", Map.of("compressionLevel", "1", "compressionThreads", "0"));
    a.put("H41", Map.of("compressionLevel", "1", "compressionThreads", "4"));
    a.put("HN", Map.of("compressionLevel", "0"));
    return a;
  }

  public static void main(final String[] args) throws Exception {
    final Map<String, String> o = new HashMap<>();
    for (int i = 0; i < args.length; i++) {
      if (!args[i].startsWith("--"))
        throw new IllegalArgumentException("bad argument " + args[i]);
      o.put(args[i].substring(2), args[++i]);
    }
    n = Integer.parseInt(req(o, "n"));
    engine = req(o, "engine");
    if (!engine.equals("base") && !engine.equals("head"))
      throw new IllegalArgumentException("--engine base|head");
    final int reps = Integer.parseInt(o.getOrDefault("reps", "3"));
    final Path work = Paths.get(req(o, "work")).toAbsolutePath().normalize();
    final Path outFile = Paths.get(req(o, "out")).toAbsolutePath().normalize();
    final Path manifest = Paths.get(req(o, "manifest")).toAbsolutePath().normalize();
    final String expectBuild = req(o, "expect-build");
    Files.createDirectories(work);
    Files.createDirectories(outFile.getParent());
    rows = new PrintStream(new FileOutputStream(outFile.toFile(), true), true, "UTF-8");
    jdk = System.getProperty("java.version");

    final String build = Constants.getBuildNumber();
    final int cpus = Runtime.getRuntime().availableProcessors();
    row("phase", q("env"), "java_version", q(jdk), "java_vm", q(System.getProperty("java.vm.version")), "vendor", q(System.getProperty("java.vendor")),
        "cpus", String.valueOf(cpus), "max_heap_mib", String.valueOf(Runtime.getRuntime().maxMemory() >> 20), "engine_version", q(Constants.getRawVersion()),
        "engine_build", q(String.valueOf(build)), "reps", String.valueOf(reps), "cpus_allowed", q(cpusAllowed()), "auto_threads_formula", String.valueOf(autoThreads(cpus)));
    if (build == null || !build.contains(expectBuild))
      throw new IllegalStateException("engine build " + build + " does not contain " + expectBuild);

    final Map<String, Map<String, String>> arms = arms(engine);
    final List<String> names = new ArrayList<>(arms.keySet());

    // ---- gen (the generator of export-compression-java-20261112, unchanged)
    final Path dbDir = work.resolve("db");
    rmTree(dbDir, work);
    long t0 = System.nanoTime();
    final Database db = gen(dbDir);
    final long srcSum = sumLong(db);
    row("phase", q("gen"), "wall_s", secs(t0), "items", String.valueOf(db.countType("Item", true)), "links", String.valueOf(db.countType("Link", true)),
        "sum_p_long", String.valueOf(srcSum));

    // ---- timed exports, rep 0 = warm-up (the gzip worker threads are counted on it only: the sampler must not disturb the timed runs)
    final Path outDir = work.resolve("out");
    Files.createDirectories(outDir);
    final Map<String, Path> files = new HashMap<>();
    for (final String a : names)
      files.put(a, outDir.resolve(a + ".jsonl.tgz"));
    for (int rep = 0; rep <= reps; rep++) {
      for (int k = 0; k < names.size(); k++) {
        final String arm = names.get((k + rep) % names.size());
        final Path f = files.get(arm);
        Files.deleteIfExists(f);
        final Sampler sampler = rep == 0 ? new Sampler() : null;
        if (sampler != null)
          sampler.start();
        t0 = System.nanoTime();
        final Exporter ex = new Exporter(db, f.toString()).setOverwrite(true).setFormat("jsonl");
        if (!arms.get(arm).isEmpty())
          ex.setSettings(arms.get(arm));
        final Map<String, Object> res = ex.exportDatabase();
        final double w = (System.nanoTime() - t0) / 1e9;
        int peak = -1;
        if (sampler != null) {
          sampler.finish();
          peak = sampler.peak;
        }
        final long bytes = Files.size(f);
        final String sha = sha256(f);
        row("phase", q("export"), "arm", q(arm), "rep", String.valueOf(rep), "warmup", String.valueOf(rep == 0), "wall_s", f(w), "bytes", String.valueOf(bytes),
            "file_sha256", q(sha), "records", String.valueOf(res.get("totalRecords")), "peak_gzip_threads", String.valueOf(peak));
      }
    }

    // ---- verify the kept files (the last repetition), still outside any timing
    final StringBuilder tsv = new StringBuilder();
    final Map<String, String> shaByArm = new HashMap<>();
    for (final String arm : names) {
      final Path f = files.get(arm);
      final String fileSha = sha256(f);
      shaByArm.put(arm, fileSha);
      final Scan s = scan(f);
      String recompress = "n/a";
      if (arm.equals("B") || arm.equals("H0"))
        recompress = recompressSha(f);
      row("phase", q("verify"), "arm", q(arm), "bytes", String.valueOf(Files.size(f)), "file_sha256", q(fileSha), "java_records_sha256", q(s.recordsSha),
          "java_len", String.valueOf(s.len), "java_lines", String.valueOf(s.lines), "line1", q(s.line[0]), "line2", q(s.line[1]), "schema_line_sha256", q(s.schemaSha),
          "recompress_old_path_sha256", q(recompress), "recompress_equals_file", String.valueOf(recompress.equals(fileSha)));
      tsv.append(engine).append('-').append(arm).append('\t').append(f).append('\t').append(engine).append('\t').append(arm).append("\tcell\tok\t-\t-\t-\t-\n");
    }
    Files.createDirectories(manifest.getParent());
    Files.writeString(manifest, tsv.toString(), StandardCharsets.UTF_8, java.nio.file.StandardOpenOption.CREATE, java.nio.file.StandardOpenOption.APPEND);

    // ---- the engine's own import of every distinct file: same counts, same sum(p_long)
    final Map<String, String> imported = new HashMap<>();
    for (final String arm : names) {
      final String sha = shaByArm.get(arm);
      if (imported.containsKey(sha)) {
        row("phase", q("import"), "arm", q(arm), "same_file_as", q(imported.get(sha)), "ok", "true");
        continue;
      }
      imported.put(sha, arm);
      importCheck(arm, files.get(arm), work, srcSum);
    }

    db.close();
    rmTree(dbDir, work);
    // the kept files stay: run.sh checks them with gzip and Python and then removes the work directory
    row("phase", q("done"), "ok", "true");
    System.exit(0);
  }

  /** The PR's own formula, as written in ParallelDeflater.autoThreads. */
  static int autoThreads(final int cpus) {
    return Math.max(1, Math.min(cpus / 2, 8));
  }

  // ---------------------------------------------------------------- the gzip worker threads, counted on the warm-up run

  static final class Sampler extends Thread {
    volatile boolean stop;
    volatile int peak;

    Sampler() {
      super("gzip-thread-sampler");
      setDaemon(true);
    }

    @Override
    public void run() {
      ThreadGroup root = Thread.currentThread().getThreadGroup();
      while (root.getParent() != null)
        root = root.getParent();
      while (!stop) {
        final Thread[] ts = new Thread[root.activeCount() + 32];
        final int c = root.enumerate(ts, true);
        int live = 0;
        for (int i = 0; i < c; i++)
          if (ts[i] != null && ts[i].getName().startsWith("arcadedb-gzip-compressor"))
            live++;
        if (live > peak)
          peak = live;
        try {
          Thread.sleep(20);
        } catch (final InterruptedException e) {
          return;
        }
      }
    }

    void finish() throws InterruptedException {
      stop = true;
      join(2000);
    }
  }

  // ---------------------------------------------------------------- data (copied from export-compression-java-20261112/src/ExportCompressionRepro.java)

  static Database gen(final Path dbDir) {
    final Database db = new DatabaseFactory(dbDir.toString()).create();
    db.command("sql", "CREATE VERTEX TYPE Item");
    db.command("sql", "CREATE PROPERTY Item.p_id LONG");
    db.command("sql", "CREATE PROPERTY Item.p_str STRING");
    db.command("sql", "CREATE PROPERTY Item.p_long LONG");
    db.command("sql", "CREATE PROPERTY Item.p_double DOUBLE");
    db.command("sql", "CREATE PROPERTY Item.p_vec ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON Item (p_id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE Link");
    db.command("sql", "CREATE PROPERTY Link.e_k LONG");

    final RID[] rids = new RID[n];
    final Random r = new Random(SEED);
    for (int s = 0; s < n; s += 1000) {
      db.begin();
      for (int i = s; i < Math.min(n, s + 1000); i++) {
        final float[] v = new float[DIM];
        for (int k = 0; k < DIM; k++)
          v[k] = r.nextFloat() * 2f - 1f;
        final MutableVertex mv = db.newVertex("Item");
        mv.set("p_id", (long) i);
        mv.set("p_str", "name-" + i);
        mv.set("p_long", r.nextLong() >> 24);
        mv.set("p_double", r.nextDouble());
        mv.set("p_vec", v);
        mv.save();
        rids[i] = mv.getIdentity();
      }
      db.commit();
    }
    for (int s = 0; s < n; s += 1000) {
      db.begin();
      for (int i = s; i < Math.min(n, s + 1000); i++) {
        final Vertex src = rids[i].asVertex();
        for (int j = 0; j < EDGES_PER_VERTEX; j++) {
          final RID dst = rids[(int) (((long) i * 7919 + (j + 1) * 104729L + 13) % n)];
          src.newEdge("Link", dst, "e_k", (long) i * EDGES_PER_VERTEX + j);
        }
      }
      db.commit();
    }
    return db;
  }

  static long sumLong(final Database db) {
    try (final ResultSet rs = db.query("sql", "SELECT sum(p_long) AS s FROM Item")) {
      final Number s = rs.next().getProperty("s");
      return s.longValue();
    }
  }

  // ---------------------------------------------------------------- verification

  /** What a Java read of a gzip export file finds: totals, the first three lines (info, db, schema) and the sha256 of everything after them (the records). */
  static final class Scan {
    String recordsSha;
    String schemaSha;
    long len;
    long lines;
    final String[] line = new String[HEADER_LINES];
  }

  static Scan scan(final Path f) throws Exception {
    final Scan s = new Scan();
    final MessageDigest rec = MessageDigest.getInstance("SHA-256");
    final ByteArrayOutputStream[] hdr = { new ByteArrayOutputStream(), new ByteArrayOutputStream(), new ByteArrayOutputStream() };
    long lines = 0;
    long len = 0;
    try (final InputStream in = new GZIPInputStream(new FileInputStream(f.toFile()), 1 << 16)) {
      final byte[] buf = new byte[1 << 16];
      int r;
      while ((r = in.read(buf)) > 0) {
        len += r;
        int pos = 0;
        while (pos < r) {
          if (lines < HEADER_LINES) {
            int nl = -1;
            for (int i = pos; i < r; i++)
              if (buf[i] == '\n') {
                nl = i;
                break;
              }
            if (nl < 0) {
              hdr[(int) lines].write(buf, pos, r - pos);
              pos = r;
            } else {
              hdr[(int) lines].write(buf, pos, nl + 1 - pos);
              lines++;
              pos = nl + 1;
            }
          } else {
            rec.update(buf, pos, r - pos);
            for (int i = pos; i < r; i++)
              if (buf[i] == '\n')
                lines++;
            pos = r;
          }
        }
      }
    }
    s.recordsSha = hex(rec.digest());
    s.len = len;
    s.lines = lines;
    for (int i = 0; i < HEADER_LINES; i++)
      s.line[i] = i < 2 ? hdr[i].toString(StandardCharsets.UTF_8).trim() : "(schema line " + hdr[i].size() + " bytes)";
    s.schemaSha = hex(MessageDigest.getInstance("SHA-256").digest(hdr[2].toByteArray()));
    return s;
  }

  /** The decompressed bytes through the base engine's own stream expression (new GZIPOutputStream(file stream), default level); the sha256 of what it writes. */
  static String recompressSha(final Path f) throws Exception {
    final MessageDigest md = MessageDigest.getInstance("SHA-256");
    try (final InputStream in = new GZIPInputStream(new FileInputStream(f.toFile()), 1 << 16);
        final OutputStream gz = new GZIPOutputStream(new DigestOutputStream(OutputStream.nullOutputStream(), md))) {
      final byte[] buf = new byte[CHUNK];
      int r;
      while ((r = in.read(buf, 0, CHUNK)) > 0)
        gz.write(buf, 0, r);
    }
    return hex(md.digest());
  }

  static void importCheck(final String arm, final Path file, final Path work, final long srcSum) throws Exception {
    final Path d = work.resolve("imp-" + arm);
    rmTree(d, work);
    final Database db2 = new DatabaseFactory(d.toString()).create();
    final long t0 = System.nanoTime();
    boolean ok = false;
    String err = "";
    long items = -1, links = -1, sum = -1;
    try {
      new Importer(db2, "file://" + file).load();
      items = db2.countType("Item", true);
      links = db2.countType("Link", true);
      sum = sumLong(db2);
      ok = items == n && links == (long) n * EDGES_PER_VERTEX && sum == srcSum;
    } catch (final Exception e) {
      err = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ');
    }
    row("phase", q("import"), "arm", q(arm), "wall_s", secs(t0), "items", String.valueOf(items), "links", String.valueOf(links), "sum_p_long", String.valueOf(sum),
        "expected_items", String.valueOf(n), "expected_links", String.valueOf((long) n * EDGES_PER_VERTEX), "expected_sum_p_long", String.valueOf(srcSum), "ok", String.valueOf(ok),
        "error", q(err));
    db2.close();
    rmTree(d, work);
  }

  static String sha256(final Path f) throws Exception {
    final MessageDigest md = MessageDigest.getInstance("SHA-256");
    try (final InputStream in = new FileInputStream(f.toFile())) {
      final byte[] buf = new byte[1 << 16];
      int r;
      while ((r = in.read(buf)) > 0)
        md.update(buf, 0, r);
    }
    return hex(md.digest());
  }

  // ---------------------------------------------------------------- small helpers

  static void rmTree(final Path p, final Path root) throws IOException {
    if (!Files.exists(p))
      return;
    if (!p.normalize().startsWith(root.normalize()) || p.normalize().equals(root.normalize()))
      throw new IllegalStateException("refusing to delete " + p + " outside " + root);
    try (final Stream<Path> s = Files.walk(p)) {
      final List<Path> all = new ArrayList<>();
      s.forEach(all::add);
      for (int i = all.size() - 1; i >= 0; i--)
        Files.delete(all.get(i));
    }
  }

  static String cpusAllowed() {
    try {
      for (final String l : Files.readAllLines(Paths.get("/proc/self/status")))
        if (l.startsWith("Cpus_allowed_list:"))
          return l.substring("Cpus_allowed_list:".length()).trim();
    } catch (final IOException e) {
      // not Linux
    }
    return "unknown";
  }

  static String req(final Map<String, String> o, final String k) {
    final String v = o.get(k);
    if (v == null)
      throw new IllegalArgumentException("missing --" + k);
    return v;
  }

  static String hex(final byte[] b) {
    final StringBuilder sb = new StringBuilder();
    for (final byte x : b)
      sb.append(String.format("%02x", x));
    return sb.toString();
  }

  static String f(final double d) {
    return String.format(Locale.ROOT, "%.4f", d);
  }

  static String secs(final long t0) {
    return f((System.nanoTime() - t0) / 1e9);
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

  /** kv = key, already-encoded JSON value, key, value, ... */
  static void row(final String... kv) {
    final StringBuilder sb = new StringBuilder("{\"study\":\"" + STUDY + "\",\"engine\":" + q(engine) + ",\"jdk\":" + q(jdk) + ",\"n\":" + n);
    for (int i = 0; i < kv.length; i += 2)
      sb.append(",\"").append(kv[i]).append("\":").append(kv[i + 1]);
    sb.append('}');
    rows.println(sb);
    System.out.println("ROW " + sb);
    System.out.flush();
  }
}
