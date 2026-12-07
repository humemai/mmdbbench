// REMOVE WHEN: the vector-paths-20261028 study (README.md here) is reported or dropped.
// PathsBench: per-path cost of an ArcadeDB top-10 vector query over ONE LSM_VECTOR index (OPEN-ITEMS #83). Two modes, one file, compiled once by prep.sh (javac inside eclipse-temurin:25-jdk).
//   prep PREPDIR DATADIR N NQ   untimed: build PREPDIR/db (type Doc BUCKETS 1: id INTEGER, grp INTEGER uniform [0,1000) from Random(7), embedding ARRAY_OF_FLOATS; CREATE INDEX grp NOTUNIQUE; CREATE INDEX embedding
//                               LSM_VECTOR at engine defaults + buildVectorGraphIfPending(null); same loader and schema as ../search-10783-20261028/Search10783.java), exact truth for the first NQ queries
//                               of q.npy (unfiltered and grp < 500/100/10/1) in PREPDIR/truth.bin, PREPDIR/prep.txt, PREPDIR/db.pins (file names and sizes).
//   run  PREP DATA UNIT SHAPE T NQ WARM WARMS EF   ONE shape in ONE fresh JVM: open PREP/db READ_ONLY, untimed setup (record id map, allow-list for grp < T), warm-up (WARM queries at most, WARMS seconds at most),
//                               then NQ timed queries one at a time; prints FIG lines (p50/p95/p99/mean ms), recall@10 against the exact truth, the efSearch the shape ran with, CHECK ok|FAIL.
// Shapes: java-api, java-api-default, java-allow (LSMVectorIndex.findNeighbors, the call SQL vectorNeighbors makes), sql-plain, sql-filter, cypher-search, cypher-search-where, cypher-querynodes.
import com.arcadedb.database.*;
import com.arcadedb.engine.ComponentFile;
import com.arcadedb.index.Index;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.query.sql.executor.WorkGuard;
import com.arcadedb.utility.Pair;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;

public class PathsBench {
  static final int K = 10;
  static final int[] TS = {0, 500, 100, 10, 1};   // truth sets: 0 = unfiltered; T = keep grp < T (50 / 10 / 1 / 0.1 %)
  interface Q { Object run(int qi) throws Exception; }

  public static void main(String[] a) {
    try {
      if (a[0].equals("prep")) prep(a[1], a[2], Integer.parseInt(a[3]), Integer.parseInt(a[4]));
      else if (a[0].equals("run")) run(a[1], a[2], a[3], a[4], Integer.parseInt(a[5]), Integer.parseInt(a[6]), Integer.parseInt(a[7]), Double.parseDouble(a[8]), Integer.parseInt(a[9]));
      else throw new IllegalArgumentException("mode " + a[0]);
    } catch (Throwable e) {
      System.out.println("CHECK FAIL EXC " + e.getClass().getName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
      e.printStackTrace(System.out);
      System.exit(2);
    }
  }

  // ---------------------------------------------------------------- prep
  static void prep(final String prepDir, final String dataDir, final int n, final int nq) throws Exception {
    final Path pd = Paths.get(prepDir); Files.createDirectories(pd);
    final float[][] baseAll = npy(Paths.get(dataDir, "base.npy")), qAll = npy(Paths.get(dataDir, "q.npy"));
    if (n > baseAll.length || nq > qAll.length) throw new IllegalArgumentException("data has " + baseAll.length + " rows and " + qAll.length + " queries, asked " + n + " and " + nq);
    final String meta = new String(Files.readAllBytes(Paths.get(dataDir, "meta.json")));
    if (!meta.contains("EUCLIDEAN")) throw new IllegalArgumentException("truth is written for EUCLIDEAN data only: " + meta);
    final float[][] base = Arrays.copyOf(baseAll, n), qs = Arrays.copyOf(qAll, nq);
    final int dim = base[0].length;
    final int[] grp = new int[n]; { final Random r = new Random(7); for (int i = 0; i < n; i++) grp[i] = r.nextInt(1000); }
    final String dbPath = pd.resolve("db").toString();
    final long t0 = System.nanoTime();
    try (DatabaseFactory f = new DatabaseFactory(dbPath)) {
      if (f.exists()) throw new IllegalStateException("db exists: " + dbPath);
      try (Database db = f.create()) {
        db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS 1"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.grp INTEGER");
        db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        for (int b = 0; b < n; b += 5000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 5000); i++) db.newVertex("Doc").set("id", i).set("grp", grp[i]).set("embedding", base[i]).save(); }); }
        db.command("sql", "CREATE INDEX ON Doc (grp) NOTUNIQUE");
        final long c0 = System.nanoTime();
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"EUCLIDEAN\"}");
        final double createS = (System.nanoTime() - c0) / 1e9;
        for (Index i : ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()) {
          final LSMVectorIndex l = (LSMVectorIndex) i; final long g0 = System.nanoTime(); final boolean built = l.buildVectorGraphIfPending(null);
          System.out.println("INFO prep create_index_s " + String.format(Locale.ROOT, "%.1f", createS) + " buildVectorGraphIfPending_built " + built + " seconds " + String.format(Locale.ROOT, "%.1f", (System.nanoTime() - g0) / 1e9) + " entries " + l.countEntries());
          if (l.countEntries() != n) throw new IllegalStateException("index holds " + l.countEntries() + " of " + n);
          System.out.println("INFO prep index_metadata " + metaDump(l.getMetadata()));
        }
      }
    }
    System.out.println("INFO prep built n " + n + " dim " + dim + " seconds " + String.format(Locale.ROOT, "%.1f", (System.nanoTime() - t0) / 1e9));
    // exact truth, once: top-10 smallest squared Euclidean distance per query, over all rows and over the rows kept by each filter
    final int[][][] truth = new int[TS.length][nq][];
    IntStream.range(0, nq).parallel().forEach(qi -> {
      final double[] d = new double[n]; final float[] q = qs[qi];
      for (int i = 0; i < n; i++) { double s = 0; final float[] v = base[i]; for (int j = 0; j < dim; j++) { final double dd = q[j] - v[j]; s += dd * dd; } d[i] = s; }
      for (int ti = 0; ti < TS.length; ti++) truth[ti][qi] = topK(d, grp, TS[ti]);
    });
    try (DataOutputStream o = new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(pd.resolve("truth.bin"))))) {
      o.writeInt(nq); o.writeInt(TS.length);
      for (int ti = 0; ti < TS.length; ti++) { o.writeInt(TS[ti]); for (int qi = 0; qi < nq; qi++) { o.writeInt(truth[ti][qi].length); for (int x : truth[ti][qi]) o.writeInt(x); } }
    }
    int[] hist = new int[TS.length]; for (int ti = 0; ti < TS.length; ti++) for (int qi = 0; qi < nq; qi++) if (truth[ti][qi].length < K) hist[ti]++;
    System.out.println("INFO prep truth queries_with_under10_matches " + Arrays.toString(hist) + " (sets " + Arrays.toString(TS) + ")");
    Files.write(pd.resolve("prep.txt"), ("n=" + n + "\ndim=" + dim + "\nnq=" + nq + "\nsimilarity=EUCLIDEAN\ngrp_seed=7\n").getBytes());
    Files.write(pd.resolve("db.pins"), (files(dbPath) + "\n").getBytes());
    System.out.println("PREP ok n " + n + " dim " + dim + " nq " + nq);
  }

  static int[] topK(final double[] d, final int[] grp, final int t) {
    final int[] id = new int[K]; final double[] ds = new double[K]; int m = 0;
    for (int i = 0; i < d.length; i++) {
      if (t > 0 && grp[i] >= t) continue;
      if (m == K && d[i] >= ds[K - 1]) continue;
      int p = m < K ? m++ : K - 1;
      while (p > 0 && ds[p - 1] > d[i]) { ds[p] = ds[p - 1]; id[p] = id[p - 1]; p--; }
      ds[p] = d[i]; id[p] = i;
    }
    return Arrays.copyOf(id, m);
  }

  // ---------------------------------------------------------------- run
  @SuppressWarnings("unchecked")
  static void run(final String prepDir, final String dataDir, final String unit, final String shape, final int t, final int nq, final int warm, final double warmS, final int ef) throws Exception {
    final Properties pp = new Properties(); try (InputStream in = Files.newInputStream(Paths.get(prepDir, "prep.txt"))) { pp.load(in); }
    final int n = Integer.parseInt(pp.getProperty("n")), nqPrep = Integer.parseInt(pp.getProperty("nq"));
    final float[][] qs = Arrays.copyOf(npy(Paths.get(dataDir, "q.npy")), nq);
    if (nq > nqPrep) throw new IllegalArgumentException("truth holds " + nqPrep + " queries, asked " + nq);
    int ti = -1; for (int i = 0; i < TS.length; i++) if (TS[i] == t) ti = i;
    if (ti < 0) throw new IllegalArgumentException("T " + t);
    final int[][] truth = new int[nq][];
    try (DataInputStream in = new DataInputStream(new BufferedInputStream(Files.newInputStream(Paths.get(prepDir, "truth.bin"))))) {
      in.readInt(); final int sets = in.readInt();
      for (int s = 0; s < sets; s++) { final int tt = in.readInt(); for (int qi = 0; qi < nqPrep; qi++) { final int len = in.readInt(); final int[] x = new int[len]; for (int j = 0; j < len; j++) x[j] = in.readInt(); if (tt == t && qi < nq) truth[qi] = x; } }
    }
    final String dbPath = prepDir + "/db";
    final String before = files(dbPath);
    final DatabaseFactory factory = new DatabaseFactory(dbPath);
    final Database db = factory.open(ComponentFile.MODE.READ_ONLY);
    final LSMVectorIndex idx = lsm(db);
    final long entries = idx.countEntries();
    // untimed setup: RID -> id for the answers of the Java shapes, and the allow-list (grp < T) of java-allow
    final Map<RID, Integer> idOf = new HashMap<>(); final Set<RID> allow = new HashSet<>();
    final Iterator<? extends com.arcadedb.database.Record> it = db.iterateType("Doc", false);
    while (it.hasNext()) { final Document doc = it.next().asDocument(); final RID rid = doc.getIdentity(); idOf.put(rid, doc.getInteger("id")); if (t > 0 && doc.getInteger("grp") < t) allow.add(rid); }
    final WorkGuard guard = WorkGuard.forCommandDeadline(null);
    final List<List<Float>> ql = new ArrayList<>(); final List<Map<String, Object>> pm = new ArrayList<>();
    for (final float[] q : qs) { final List<Float> l = new ArrayList<>(q.length); for (float x : q) l.add(x); ql.add(l); final Map<String, Object> m = new HashMap<>(); m.put("q", l); if (t > 0) m.put("t", t); pm.add(m); }
    final String efNote; final boolean javaShape; final Q fn;
    final String sqlPlain = "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, {efSearch: " + ef + "})))";
    final String sqlFilter = "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, {efSearch: " + ef + ", filter: (SELECT @rid FROM Doc WHERE grp < " + t + ")})))";
    final String cySearch = "MATCH (d:Doc) SEARCH d IN (VECTOR INDEX `Doc[embedding]` FOR $q LIMIT 10) SCORE AS s RETURN d.id AS id";
    final String cyWhere = "MATCH (d:Doc) SEARCH d IN (VECTOR INDEX `Doc[embedding]` FOR $q WHERE d.grp < $t LIMIT 10) SCORE AS s RETURN d.id AS id";
    final String cyNodes = "CALL db.index.vector.queryNodes('Doc[embedding]', 10, $q) YIELD node, score RETURN node.id AS id";
    switch (shape) {
      case "java-api": javaShape = true; efNote = "efSearch=" + ef + " explicit (findNeighbors)"; fn = qi -> idx.findNeighbors(qs[qi], K, ef, -1, null, guard); break;
      case "java-api-default": javaShape = true; efNote = "efSearch=-1 explicit (index default; what Cypher SEARCH passes)"; fn = qi -> idx.findNeighbors(qs[qi], K, -1, -1, null, guard); break;
      case "java-allow": need(t > 0, shape); javaShape = true; efNote = "efSearch=" + ef + " explicit (findNeighbors with a precomputed allow-list of " + allow.size() + " RIDs)"; fn = qi -> idx.findNeighbors(qs[qi], K, ef, -1, allow, guard); break;
      case "sql-plain": need(t == 0, shape); javaShape = false; efNote = "efSearch=" + ef + " explicit (vectorNeighbors option)"; fn = qi -> drain(db.query("sql", sqlPlain, (Object) qs[qi])); break;
      case "sql-filter": need(t > 0, shape); javaShape = false; efNote = "efSearch=" + ef + " explicit (vectorNeighbors option, filter subquery)"; fn = qi -> drain(db.query("sql", sqlFilter, (Object) qs[qi])); break;
      case "cypher-search": need(t == 0, shape); javaShape = false; efNote = "no efSearch knob (SEARCH has no option; engine default)"; fn = qi -> drain(db.query("opencypher", cySearch, pm.get(qi))); break;
      case "cypher-search-where": need(t > 0, shape); javaShape = false; efNote = "no efSearch knob (SEARCH has no option; engine default)"; fn = qi -> drain(db.query("opencypher", cyWhere, pm.get(qi))); break;
      case "cypher-querynodes": need(t == 0, shape); javaShape = false; efNote = "no efSearch knob (queryNodes takes index, k, vector; engine default)"; fn = qi -> drain(db.query("opencypher", cyNodes, pm.get(qi))); break;
      default: throw new IllegalArgumentException("shape " + shape);
    }
    // warm-up: queries in order from 0, at most WARM of them and at most WARMS seconds; not timed
    int warmed = 0; final long w0 = System.nanoTime();
    while (warmed < warm && (warmed < 50 || (System.nanoTime() - w0) / 1e9 < warmS)) { fn.run(warmed % nq); warmed++; }
    final Object[] res = new Object[nq]; final long[] ns = new long[nq];
    for (int qi = 0; qi < nq; qi++) { final long s = System.nanoTime(); final Object r = fn.run(qi); ns[qi] = System.nanoTime() - s; res[qi] = r; }
    // untimed scoring
    long rows = 0, under = 0, hit = 0, den = 0;
    for (int qi = 0; qi < nq; qi++) {
      final int[] got;
      if (javaShape) { final List<Pair<RID, Float>> l = (List<Pair<RID, Float>>) res[qi]; got = new int[l.size()]; for (int i = 0; i < got.length; i++) { final Integer id = idOf.get(l.get(i).getFirst()); if (id == null) throw new IllegalStateException("RID not in the id map: " + l.get(i).getFirst()); got[i] = id; } }
      else got = (int[]) res[qi];
      rows += got.length; if (got.length < K) under++;
      final Set<Integer> want = new HashSet<>(); for (int x : truth[qi]) want.add(x);
      den += Math.min(K, truth[qi].length);
      for (int g : got) if (want.contains(g)) hit++;
    }
    final long[] sorted = ns.clone(); Arrays.sort(sorted);
    final double p50 = pct(sorted, 0.50), p95 = pct(sorted, 0.95), p99 = pct(sorted, 0.99); double sum = 0; for (long x : ns) sum += x; final double mean = sum / nq / 1e6;
    final double recall = hit / (double) Math.max(1, den);
    final String desc = unit + "." + shape;
    System.out.println("INFO " + desc + " java " + System.getProperty("java.version") + " cpus " + Runtime.getRuntime().availableProcessors() + " maxheap_mb " + Runtime.getRuntime().maxMemory() / 1048576
        + " flags " + java.lang.management.ManagementFactory.getRuntimeMXBean().getInputArguments());
    System.out.println("INFO " + desc + " ef " + efNote + "; entries " + entries + "; warm-up queries " + warmed + "; index_metadata " + metaDump(idx.getMetadata()));
    System.out.printf(Locale.ROOT, "FIG p50_ms %.4f%nFIG p95_ms %.4f%nFIG p99_ms %.4f%nFIG mean_ms %.4f%nFIG recall10 %.4f%nFIG rows_mean %.3f%n", p50, p95, p99, mean, recall, rows / (double) nq);
    System.out.printf(Locale.ROOT, "RESULT unit %s shape %s sel %.1f%% nq %d rows_mean %.2f under10 %d/%d recall10 %.4f p50_ms %.4f p95_ms %.4f p99_ms %.4f ef \"%s\"%n", unit, shape, t == 0 ? 100.0 : t / 10.0, nq, rows / (double) nq, under, nq, recall, p50, p95, p99, efNote);
    db.close(); factory.close();
    final String after = files(dbPath);
    final String why = rows == 0 ? "no rows returned" : entries != n ? "index holds " + entries + " of " + n : !before.equals(after) ? "DBFILES changed by the read-only open:\n" + before + "\n--- after\n" + after : null;
    if (why != null) { System.out.println("CHECK FAIL " + desc + " " + why); System.exit(3); }
    System.out.println("CHECK ok " + desc);
  }

  static void need(final boolean ok, final String shape) { if (!ok) throw new IllegalArgumentException("shape " + shape + " does not fit this unit (T)"); }
  static double pct(final long[] sorted, final double p) { return sorted[Math.max(0, (int) Math.ceil(p * sorted.length) - 1)] / 1e6; }

  static int[] drain(final ResultSet rs) {
    int[] out = new int[16]; int m = 0;
    try (rs) {
      while (rs.hasNext()) { final Result x = rs.next(); final Object v = x.getProperty("id"); if (v instanceof Number) { if (m == out.length) out = Arrays.copyOf(out, m * 2); out[m++] = ((Number) v).intValue(); } }
    }
    return Arrays.copyOf(out, m);
  }

  static LSMVectorIndex lsm(final Database db) {
    final Index idx = db.getSchema().getIndexByName("Doc[embedding]");
    if (!(idx instanceof TypeIndex)) throw new IllegalStateException("not a TypeIndex: " + idx);
    final Index[] subs = ((TypeIndex) idx).getIndexesOnBuckets();
    if (subs.length != 1) throw new IllegalStateException("expected exactly one bucket index, got " + subs.length);
    return (LSMVectorIndex) subs[0];
  }

  /** every file under the database directory with its size, sorted; lock files (*.lck) are listed apart (the engine may create one on any open) and not compared. */
  static String files(final String dir) throws IOException {
    final Path root = Paths.get(dir);
    try (Stream<Path> s = Files.walk(root)) {
      return s.filter(Files::isRegularFile).filter(p -> !p.getFileName().toString().endsWith(".lck")).map(p -> {
        try { return root.relativize(p) + " " + Files.size(p); } catch (IOException e) { throw new UncheckedIOException(e); } }).sorted().collect(Collectors.joining("\n"));
    }
  }

  static String metaDump(final Object meta) {
    final StringBuilder sb = new StringBuilder("{");
    for (final java.lang.reflect.Field f : meta.getClass().getFields()) {
      if (java.lang.reflect.Modifier.isStatic(f.getModifiers())) continue;
      try { final Object v = f.get(meta); if (v instanceof Number || v instanceof Boolean || v instanceof Enum || v instanceof String) sb.append(f.getName()).append('=').append(v).append(' '); } catch (final Exception e) { }
    }
    return sb.append('}').toString();
  }

  static float[][] npy(final Path p) throws IOException {   // float32 little-endian C-order 2-D, npy format 1.0 (as Search10783)
    final byte[] b = Files.readAllBytes(p); final int hl = (b[8] & 0xff) | ((b[9] & 0xff) << 8); final String h = new String(b, 10, hl, java.nio.charset.StandardCharsets.ISO_8859_1);
    if (!h.contains("<f4") || h.contains("True")) throw new IllegalArgumentException("not a float32 C-order npy: " + h);
    final java.util.regex.Matcher m = java.util.regex.Pattern.compile("\\((\\d+), (\\d+)\\)").matcher(h); if (!m.find()) throw new IllegalArgumentException(h);
    final int rows = Integer.parseInt(m.group(1)), cols = Integer.parseInt(m.group(2));
    final java.nio.FloatBuffer fb = java.nio.ByteBuffer.wrap(b, 10 + hl, rows * cols * 4).order(java.nio.ByteOrder.LITTLE_ENDIAN).asFloatBuffer();
    final float[][] out = new float[rows][cols]; for (int i = 0; i < rows; i++) fb.get(out[i]); return out;
  }
}
