// REMOVE WHEN: the draft issue of this study (ISSUE-DRAFT.md) is posted or dropped and its result files are read.
// Engine-API reproducer, no Python, no server: how much of an EXPORT DATABASE (JSONL) of a vector-heavy graph is gzip, and what
// would a fast level, a parallel gzip or no compression cost in file size. See README.md for the question and the rules.
//
// One process per (JDK, N) cell:
//   gen      N vertices (float[768] p_vec + 4 plain properties) and 5 Link edges per vertex, built with the engine API
//   export   the engine's own Exporter (new Exporter(db, file).setFormat("jsonl")), 1 warm-up + REPS timed runs
//   plain    gunzip of the last export file = exactly the bytes the exporter fed to its GZIPOutputStream
//   compress the SAME plain bytes through each arm (read-only, none, gzip default, gzip level 6, gzip level 1, 4-thread parallel
//            gzip at level 6 and 1; with --aux also a 64 KiB deflater buffer), 1 warm-up + REPS timed runs, arms rotated per rep
//   verify   every output decompresses to the plain sha256; the engine's Importer reads each distinct file back (same counts)
// Rows go to --out as JSON lines (one object per line) and to stdout prefixed ROW.
import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.integration.exporter.Exporter;
import com.arcadedb.integration.importer.Importer;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.PrintStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Stream;
import java.util.zip.Deflater;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public final class ExportCompressionRepro {
  static final long SEED = 20261112L;
  static final int DIM = 768;
  static final int EDGES_PER_VERTEX = 5;
  static final int CHUNK = 8192;       // what the exporter's OutputStreamWriter hands to the gzip stream per write
  static final int BLOCK = 8 << 20;    // 8 MiB input per parallel gzip member
  static final String[] MAIN_ARMS = { "read-only", "none", "gzip-default", "gzip-level6", "gzip-level1", "par4-level6", "par4-level1" };
  static final String AUX_ARM = "gzip-default-buf64k";

  static PrintStream rows;
  static String jdk;
  static int n;

  /** GZIPOutputStream with an explicit deflate level (the JDK class has no constructor for it). */
  static final class LevelGzip extends GZIPOutputStream {
    LevelGzip(final OutputStream out, final int level, final int buf) throws IOException {
      super(out, buf);
      def.setLevel(level);
    }
  }

  public static void main(final String[] args) throws Exception {
    final Map<String, String> o = new HashMap<>();
    for (int i = 0; i < args.length; i++) {
      if (!args[i].startsWith("--"))
        throw new IllegalArgumentException("bad argument " + args[i]);
      final String k = args[i].substring(2);
      if (k.equals("aux"))
        o.put(k, "1");
      else
        o.put(k, args[++i]);
    }
    n = Integer.parseInt(req(o, "n"));
    final int reps = Integer.parseInt(o.getOrDefault("reps", "3"));
    final Path work = Paths.get(req(o, "work")).toAbsolutePath().normalize();
    final Path outFile = Paths.get(req(o, "out")).toAbsolutePath().normalize();
    final String expectBuild = req(o, "expect-build");
    Files.createDirectories(work);
    Files.createDirectories(outFile.getParent());
    rows = new PrintStream(new FileOutputStream(outFile.toFile(), true), true, "UTF-8");
    jdk = System.getProperty("java.version");

    final String build = Constants.getBuildNumber();
    row("phase", q("env"), "java_version", q(jdk), "java_vm", q(System.getProperty("java.vm.version")), "vendor", q(System.getProperty("java.vendor")),
        "cpus", String.valueOf(Runtime.getRuntime().availableProcessors()), "max_heap_mib", String.valueOf(Runtime.getRuntime().maxMemory() >> 20),
        "engine_version", q(Constants.getRawVersion()), "engine_build", q(String.valueOf(build)), "reps", String.valueOf(reps),
        "cpus_allowed", q(cpusAllowed()), "block_bytes", String.valueOf(BLOCK), "chunk_bytes", String.valueOf(CHUNK));
    if (build == null || !build.contains(expectBuild))
      throw new IllegalStateException("engine build " + build + " does not contain " + expectBuild);

    final List<String> arms = new ArrayList<>(List.of(MAIN_ARMS));
    if (o.containsKey("aux"))
      arms.add(AUX_ARM);

    // ---- gen
    final Path dbDir = work.resolve("db");
    rmTree(dbDir, work);
    long t0 = System.nanoTime();
    final Database db = gen(dbDir);
    final long srcSum = sumLong(db);
    row("phase", q("gen"), "wall_s", secs(t0), "items", String.valueOf(db.countType("Item", true)), "links", String.valueOf(db.countType("Link", true)),
        "sum_p_long", String.valueOf(srcSum));

    // ---- stock export (the engine's own call), rep 0 = warm-up
    final Path stock = work.resolve("stock.jsonl.tgz");
    for (int rep = 0; rep <= reps; rep++) {
      Files.deleteIfExists(stock);
      t0 = System.nanoTime();
      final Map<String, Object> res = new Exporter(db, stock.toString()).setOverwrite(true).setFormat("jsonl").exportDatabase();
      final double w = (System.nanoTime() - t0) / 1e9;
      row("phase", q("export"), "variant", q("stock"), "rep", String.valueOf(rep), "warmup", String.valueOf(rep == 0), "wall_s", f(w),
          "bytes", String.valueOf(Files.size(stock)), "records", String.valueOf(res.get("totalRecords")));
    }
    final String stockSha = sha256(stock, false);

    // ---- plain bytes = what the exporter fed to its GZIPOutputStream
    final Path plain = work.resolve("plain.jsonl");
    t0 = System.nanoTime();
    final String[] pl = gunzipToFile(stock, plain);
    row("phase", q("plain"), "wall_s", secs(t0), "bytes", pl[1], "lines", pl[2], "sha256", q(pl[0]), "stock_sha256", q(stockSha));

    // ---- compress-only arms on the same plain bytes
    final Map<String, Path> files = new HashMap<>();
    for (final String arm : arms)
      files.put(arm, work.resolve("c-" + arm + (arm.equals("none") ? ".jsonl" : ".jsonl.tgz")));
    for (int rep = 0; rep <= reps; rep++) {
      for (int k = 0; k < arms.size(); k++) {
        final String arm = arms.get((k + rep) % arms.size());
        final Path f = files.get(arm);
        Files.deleteIfExists(f);
        t0 = System.nanoTime();
        compress(arm, plain, f);
        final double w = (System.nanoTime() - t0) / 1e9;
        row("phase", q("compress"), "variant", q(arm), "rep", String.valueOf(rep), "warmup", String.valueOf(rep == 0), "wall_s", f(w),
            "bytes", String.valueOf(arm.equals("read-only") ? -1L : Files.size(f)));
      }
    }

    // ---- verify: decompress each output, compare with the plain sha256; list the files for the shell check
    final StringBuilder tsv = new StringBuilder();
    final Map<String, String> shaByArm = new HashMap<>();
    for (final String arm : arms) {
      if (arm.equals("read-only"))
        continue;
      final Path f = files.get(arm);
      final String fileSha = sha256(f, false);
      final String content = arm.equals("none") ? fileSha : sha256(f, true);
      shaByArm.put(arm, fileSha);
      row("phase", q("verify"), "variant", q(arm), "bytes", String.valueOf(Files.size(f)), "file_sha256", q(fileSha), "content_sha256", q(content),
          "content_equals_plain", String.valueOf(content.equals(pl[0])), "file_equals_stock", String.valueOf(fileSha.equals(stockSha)));
      tsv.append(arm).append('\t').append(f).append('\t').append(arm.equals("none") ? "plain" : "gzip").append('\n');
    }
    tsv.append("plain\t").append(plain).append('\t').append(pl[0]).append('\n');
    Files.writeString(outFile.resolveSibling(outFile.getFileName() + ".files.tsv"), tsv.toString());

    // ---- the engine's own import of every distinct output file: same record counts, same sum(p_long)
    final Map<String, String> imported = new HashMap<>();
    for (final String arm : arms) {
      if (arm.equals("read-only"))
        continue;
      final String sha = shaByArm.get(arm);
      if (imported.containsKey(sha)) {
        row("phase", q("import"), "variant", q(arm), "same_file_as", q(imported.get(sha)), "ok", "true");
        continue;
      }
      imported.put(sha, arm);
      importCheck(arm, files.get(arm), work, srcSum);
    }

    db.close();
    // the files stay: run.sh checks them with gzip and removes the work directory itself
    row("phase", q("done"), "ok", "true");
    System.exit(0);
  }

  // ---------------------------------------------------------------- data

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

  // ---------------------------------------------------------------- arms

  static void compress(final String arm, final Path plain, final Path out) throws Exception {
    if (arm.startsWith("par")) {
      final int threads = Integer.parseInt(arm.substring(3, arm.indexOf('-')));
      final int level = Integer.parseInt(arm.substring(arm.indexOf("level") + 5));
      parallel(plain, out, threads, level);
      return;
    }
    try (final InputStream in = new BufferedInputStream(new FileInputStream(plain.toFile()), 1 << 20); final OutputStream os = sink(arm, out)) {
      final byte[] buf = new byte[CHUNK];
      int r;
      while ((r = in.read(buf, 0, CHUNK)) > 0)
        os.write(buf, 0, r);
    }
  }

  /** The stream the arm writes through. gzip-default is the exact expression of JsonlExporterFormat lines 100 and 101 (minus the writer). */
  static OutputStream sink(final String arm, final Path out) throws IOException {
    switch (arm) {
    case "read-only":
      return OutputStream.nullOutputStream();
    case "none":
      return new FileOutputStream(out.toFile());
    case "gzip-default":
      return new GZIPOutputStream(new FileOutputStream(out.toFile()));
    case "gzip-level6":
      return new LevelGzip(new FileOutputStream(out.toFile()), 6, 512);
    case "gzip-level1":
      return new LevelGzip(new FileOutputStream(out.toFile()), Deflater.BEST_SPEED, 512);
    case AUX_ARM:
      return new GZIPOutputStream(new FileOutputStream(out.toFile()), 65536);
    default:
      throw new IllegalArgumentException("no such arm " + arm);
    }
  }

  /** Independent 8 MiB blocks, each a complete gzip member, written in input order: a valid multi-member gzip file. */
  static void parallel(final Path plain, final Path out, final int threads, final int level) throws Exception {
    final ExecutorService pool = Executors.newFixedThreadPool(threads, run -> {
      final Thread t = new Thread(run, "gz-worker");
      t.setDaemon(true);
      return t;
    });
    try (final InputStream in = new FileInputStream(plain.toFile());
        final OutputStream os = new BufferedOutputStream(new FileOutputStream(out.toFile()), 1 << 20)) {
      final ArrayDeque<Future<byte[]>> pending = new ArrayDeque<>();
      byte[] b;
      while ((b = in.readNBytes(BLOCK)).length > 0) {
        final byte[] blk = b;
        pending.add(pool.submit(() -> gzipBlock(blk, level)));
        if (pending.size() >= 2 * threads)
          os.write(pending.removeFirst().get());
      }
      while (!pending.isEmpty())
        os.write(pending.removeFirst().get());
    } finally {
      pool.shutdownNow();
    }
  }

  static byte[] gzipBlock(final byte[] b, final int level) throws IOException {
    final ByteArrayOutputStream bo = new ByteArrayOutputStream(b.length / 3 + 1024);
    try (final LevelGzip g = new LevelGzip(bo, level, 512)) {
      g.write(b, 0, b.length);
    }
    return bo.toByteArray();
  }

  // ---------------------------------------------------------------- verification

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
    row("phase", q("import"), "variant", q(arm), "wall_s", secs(t0), "items", String.valueOf(items), "links", String.valueOf(links), "sum_p_long",
        String.valueOf(sum), "expected_items", String.valueOf(n), "expected_links", String.valueOf((long) n * EDGES_PER_VERTEX), "ok", String.valueOf(ok),
        "error", q(err));
    db2.close();
    rmTree(d, work);
  }

  /** sha256 of the file bytes, or of the decompressed bytes when gunzip is true. */
  static String sha256(final Path f, final boolean gunzip) throws Exception {
    final MessageDigest md = MessageDigest.getInstance("SHA-256");
    try (final InputStream raw = new FileInputStream(f.toFile()); final InputStream in = gunzip ? new GZIPInputStream(raw, 1 << 16) : raw) {
      final byte[] buf = new byte[1 << 16];
      int r;
      while ((r = in.read(buf)) > 0)
        md.update(buf, 0, r);
    }
    return hex(md.digest());
  }

  /** gunzip gz to plain; returns {sha256, bytes, lines}. */
  static String[] gunzipToFile(final Path gz, final Path plain) throws Exception {
    final MessageDigest md = MessageDigest.getInstance("SHA-256");
    long bytes = 0, lines = 0;
    try (final InputStream in = new GZIPInputStream(new FileInputStream(gz.toFile()), 1 << 16);
        final OutputStream os = new BufferedOutputStream(new FileOutputStream(plain.toFile()), 1 << 20)) {
      final byte[] buf = new byte[1 << 16];
      int r;
      while ((r = in.read(buf)) > 0) {
        os.write(buf, 0, r);
        md.update(buf, 0, r);
        bytes += r;
        for (int i = 0; i < r; i++)
          if (buf[i] == '\n')
            lines++;
      }
    }
    return new String[] { hex(md.digest()), String.valueOf(bytes), String.valueOf(lines) };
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
    return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
  }

  /** kv = key, already-encoded JSON value, key, value, ... */
  static void row(final String... kv) {
    final StringBuilder sb = new StringBuilder("{\"study\":\"export-compression-java-20261112\",\"jdk\":" + q(jdk) + ",\"n\":" + n);
    for (int i = 0; i < kv.length; i += 2)
      sb.append(",\"").append(kv[i]).append("\":").append(kv[i + 1]);
    sb.append('}');
    rows.println(sb);
    System.out.println("ROW " + sb);
    System.out.flush();
  }
}
