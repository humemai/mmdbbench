// ArcadeData/arcadedb#10713 (PR #10844, merged as cfd380fae6): a PRODUCT (PQ) LSM_VECTOR index created with fusedPQ true writes the neighbour PQ codes of every node into its
// graph file, but before the fix only the Java exact walk read them; SQL vector.neighbors, Cypher db.index.vector.queryNodes and Java findNeighbors /
// findNeighborsFromVectorApproximate walked on the in-memory PQ codes. The fix counts the walks that score on the fused codes in the index getStats() map ("fusedPQWalks").
// Untimed (2026-10-28). Data: SIFT 100k (EUCLIDEAN), the first NQ queries, exact top-10 truth over all rows. Two databases, PRODUCT pqSubspaces 16 pqClusters 256, fusedPQ true and false.
// Each is built (CREATE INDEX over the loaded rows, then buildVectorGraphIfPending), CLOSED and REOPENED before it is searched: the fused walk reads the graph file, and the
// graph the building session holds is the in-heap one (PR #10844, "Known gaps"). Searches: SQL vector.neighbors(k 10, efSearch 100) and Java findNeighbors (the PQ walk).
// INFO/RESULT lines per index and path: recall@10, rows returned, stats keys, graph (vecgraph) and PQ (vecpq) file bytes.
// CHECKs (after side): fusedPQ true -> fusedPQWalks > 0 after the searches; fusedPQ false -> fusedPQWalks == 0; recall@10 (true) >= recall@10 (false) - 0.01, on both paths.
// With the 4th argument `control` (the parent of the fix, which has no such counter): a missing counter is printed, not failed; the recall CHECK stays.
import com.arcadedb.database.*;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.query.sql.executor.WorkGuard;
import com.arcadedb.utility.Pair;
import java.io.File;
import java.util.*;

public class Verify10713 {
  static final int NQ = 200, K = 10, EF = 100;
  static final String COUNTER = "fusedPQWalks";

  /** One index: per path recall and rows, the stats map after the searches, the walk counter after each path, file bytes. */
  static final class Res {
    double recSql, recJava; long rowsSql, rowsJava, graphBytes, pqBytes; Map<String, Long> stats; Long afterSql, afterJava; String files;
  }

  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final boolean control = a.length > 3 && a[3].equals("control");
    final float[][] vec = npy(java.nio.file.Paths.get(a[1]), Integer.MAX_VALUE), Q = npy(java.nio.file.Paths.get(a[2]), NQ); final int n = vec.length, dim = vec[0].length;
    System.out.println("INFO data n " + n + " dim " + dim + " queries " + NQ + " k " + K + " efSearch " + EF + " control " + control);
    final int[][] truth = new int[NQ][];
    for (int qi = 0; qi < NQ; qi++) {
      final double[] d = new double[n];
      for (int i = 0; i < n; i++) { double s = 0; for (int j = 0; j < dim; j++) { final double x = Q[qi][j] - vec[i][j]; s += x * x; } d[i] = s; }
      truth[qi] = top(d, K);
    }
    System.out.println("INFO truth exact top-" + K + " for " + NQ + " queries");
    int fails = 0;
    final Res rt, rf;
    try (DatabaseFactory f = new DatabaseFactory(dir + "-true")) { rt = one(f, vec, Q, truth, true); }
    try (DatabaseFactory f = new DatabaseFactory(dir + "-false")) { rf = one(f, vec, Q, truth, false); }
    for (boolean fused : new boolean[]{true, false}) {
      final Res r = fused ? rt : rf; final String t = "fusedPQ=" + fused;
      System.out.printf(Locale.ROOT, "RESULT %s path sql  recall10 %.4f rows %d (%.2f per query)%n", t, r.recSql, r.rowsSql, r.rowsSql / (double) NQ);
      System.out.printf(Locale.ROOT, "RESULT %s path java recall10 %.4f rows %d (%.2f per query)%n", t, r.recJava, r.rowsJava, r.rowsJava / (double) NQ);
      System.out.printf(Locale.ROOT, "RESULT %s bytes vecgraph %d vecpq %d graph_to_pq %.2f files [%s]%n", t, r.graphBytes, r.pqBytes, r.pqBytes > 0 ? r.graphBytes / (double) r.pqBytes : -1.0, r.files);
      final String counter = r.stats.containsKey(COUNTER) ? COUNTER + " " + r.stats.get(COUNTER) + " (after sql " + r.afterSql + ", after java " + r.afterJava + ")" : COUNTER + " absent (the engine has no such counter)";
      System.out.println("INFO " + t + " stats " + counter + "; searchOperations " + r.stats.get("searchOperations") + " graphNodeCount " + r.stats.get("graphNodeCount")
          + " bruteForceScans " + r.stats.get("bruteForceScans") + " preFilterSearches " + r.stats.get("preFilterSearches"));
      System.out.println("INFO " + t + " stats keys (" + r.stats.size() + ") " + new TreeSet<>(r.stats.keySet()));
    }
    // CHECK 1 and 2: the counter
    final boolean has = rt.stats.containsKey(COUNTER) && rf.stats.containsKey(COUNTER);
    if (!has) {
      if (control) System.out.println("INFO control: " + COUNTER + " absent, counter CHECKs skipped (parent of the fix)");
      else { System.out.println("CHECK FAIL " + COUNTER + " is absent from getStats()"); fails++; }
    } else {
      final long wt = rt.stats.get(COUNTER), wf = rf.stats.get(COUNTER); final boolean ok1 = wt > 0, ok2 = wf == 0; if (!ok1) fails++; if (!ok2) fails++;
      System.out.printf(Locale.ROOT, "CHECK %s fusedPQ=true: %s > 0 after the searches (%d)%n", ok1 ? "ok  " : "FAIL", COUNTER, wt);
      System.out.printf(Locale.ROOT, "CHECK %s fusedPQ=false: %s == 0 after the searches (%d)%n", ok2 ? "ok  " : "FAIL", COUNTER, wf);
    }
    // CHECK 3: recall with the fused codes is not lower than without by more than 0.01, per path
    final double[][] rec = {{rt.recSql, rf.recSql}, {rt.recJava, rf.recJava}}; final String[] pn = {"sql", "java"};
    for (int p = 0; p < 2; p++) {
      final boolean ok = rec[p][0] >= rec[p][1] - 0.01; if (!ok) fails++;
      System.out.printf(Locale.ROOT, "CHECK %s %s recall@10 fusedPQ=true %.4f >= fusedPQ=false %.4f - 0.01%n", ok ? "ok  " : "FAIL", pn[p], rec[p][0], rec[p][1]);
    }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
  }

  static Res one(final DatabaseFactory f, final float[][] vec, final float[][] Q, final int[][] truth, final boolean fused) {
    final int n = vec.length, dim = vec[0].length; final String t = "fusedPQ=" + fused; final Res r = new Res();
    if (f.exists()) f.open().drop();
    try (Database db = f.create()) {
      db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS 1");
      for (String p : new String[]{"id INTEGER", "embedding ARRAY_OF_FLOATS"}) db.command("sql", "CREATE PROPERTY Doc." + p);
      for (int b = 0; b < n; b += 5000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 5000); i++) db.newVertex("Doc").set("id", i).set("embedding", vec[i]).save(); }); }
      db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"EUCLIDEAN\", \"quantization\": \"PRODUCT\", \"pqSubspaces\": 16, \"pqClusters\": 256, \"fusedPQ\": " + fused + "}");
      for (IndexInternal i : ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()) ((LSMVectorIndex) i).buildVectorGraphIfPending(null);   // CREATE INDEX over loaded rows already built it
      System.out.println("INFO " + t + " built n " + n + " dim " + dim);
    }
    try (Database db = f.open()) {   // reopened: the walk then reads the graph file
      final LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()[0];
      long hit = 0; long rows = 0;
      for (int qi = 0; qi < NQ; qi++) {
        final Set<Integer> want = new HashSet<>(); for (int x : truth[qi]) want.add(x);
        try (ResultSet rs = db.query("sql", "SELECT expand(vector.neighbors('Doc[embedding]', :q, " + K + ", " + EF + "))", Map.of("q", toList(Q[qi])))) {
          while (rs.hasNext()) { final Result x = rs.next(); rows++; final Object v = x.getProperty("id"); if (v instanceof Number && want.contains(((Number) v).intValue())) hit++; }
        }
      }
      r.recSql = hit / (double) (K * NQ); r.rowsSql = rows; r.afterSql = idx.getStats().get(COUNTER);
      hit = 0; rows = 0;
      for (int qi = 0; qi < NQ; qi++) {
        final Set<Integer> want = new HashSet<>(); for (int x : truth[qi]) want.add(x);
        final List<Pair<com.arcadedb.database.RID, Float>> got = idx.findNeighbors(Q[qi], K, EF, -1, null, WorkGuard.forCommandDeadline(null));   // -1 = the index's own rerankOversample, as SQL
        for (Pair<com.arcadedb.database.RID, Float> p : got) { rows++; if (want.contains(db.lookupByRID(p.getFirst(), true).asVertex().getInteger("id"))) hit++; }
      }
      r.recJava = hit / (double) (K * NQ); r.rowsJava = rows; r.afterJava = idx.getStats().get(COUNTER); r.stats = idx.getStats();
    }
    final StringBuilder sb = new StringBuilder(); final File[] fs = new File(f.getDatabasePath() != null ? f.getDatabasePath() : "").listFiles();
    if (fs != null) for (File x : fs) {
      final String nm = x.getName();
      if (nm.endsWith("vecgraph")) { r.graphBytes += x.length(); sb.append(nm).append('=').append(x.length()).append(' '); }
      else if (nm.endsWith("vecpq")) { r.pqBytes += x.length(); sb.append(nm).append('=').append(x.length()).append(' '); }
    }
    r.files = sb.toString().trim();
    return r;
  }

  static int[] top(final double[] d, final int k) {
    final PriorityQueue<Integer> pq = new PriorityQueue<>((x, y) -> Double.compare(d[y], d[x]));
    for (int i = 0; i < d.length; i++) { pq.add(i); if (pq.size() > k) pq.poll(); }
    return pq.stream().mapToInt(Integer::intValue).toArray();
  }
  static float[][] npy(final java.nio.file.Path p, final int limit0) throws java.io.IOException {   // float32 little-endian C-order 2-D, npy format 1.0: the first `limit0` rows (all if larger)
    try (java.nio.channels.FileChannel ch = java.nio.channels.FileChannel.open(p)) {
      final java.nio.ByteBuffer hd = java.nio.ByteBuffer.allocate(10); ch.read(hd, 0); final byte[] hb = hd.array(); final int hl = (hb[8] & 0xff) | ((hb[9] & 0xff) << 8);
      final java.nio.ByteBuffer hh = java.nio.ByteBuffer.allocate(hl); ch.read(hh, 10); final String h = new String(hh.array(), java.nio.charset.StandardCharsets.ISO_8859_1);
      if (!h.contains("<f4") || h.contains("True")) throw new IllegalArgumentException("not a float32 C-order npy: " + h);
      final java.util.regex.Matcher mm = java.util.regex.Pattern.compile("\\((\\d+), (\\d+)\\)").matcher(h); if (!mm.find()) throw new IllegalArgumentException(h);
      final int rows = Integer.parseInt(mm.group(1)), cols = Integer.parseInt(mm.group(2)), limit = Math.min(limit0, rows);
      if (limit0 != Integer.MAX_VALUE && limit0 > rows) throw new IllegalArgumentException(p + " has " + rows + " rows, " + limit0 + " asked");
      final java.nio.FloatBuffer fb = ch.map(java.nio.channels.FileChannel.MapMode.READ_ONLY, 10 + hl, (long) limit * cols * 4).order(java.nio.ByteOrder.LITTLE_ENDIAN).asFloatBuffer();
      final float[][] out = new float[limit][cols]; for (int i = 0; i < limit; i++) fb.get(out[i]); return out;
    }
  }
  static List<Float> toList(float[] q) { final List<Float> l = new ArrayList<>(q.length); for (float x : q) l.add(x); return l; }
}
