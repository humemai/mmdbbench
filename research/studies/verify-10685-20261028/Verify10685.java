// ArcadeData/arcadedb#10685 (PR #10808): Cypher db.index.vector.queryNodes filtered only after its top k; the merge adds a fourth argument {where: map | SQL condition,
// filter: list} that pre-filters the index search. N SIFT vectors (first N rows of sift_train.npy, EUCLIDEAN); M rows chosen uniformly (seed 7) get tenant = 1 and tag = 'small',
// every other row tenant = 0 and tag = 'big'. Queries = the first NQ rows of sift_test.npy, truth = exact top-10 over the matching rows. Shapes: the old post-filter form
// (INFO only: it is expected to come up short on every engine), the map pre-filter, the SQL-condition pre-filter, and a broad control. CHECKs (pre-filter shapes and the
// control): 10 rows per query, all matching, recall@10 >= 0.9. On the parent the four-argument form is an engine error (control).
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import java.util.*;

public class Verify10685 {
  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final int n = Integer.parseInt(a[1]), m = Integer.parseInt(a[2]), nq = Integer.parseInt(a[3]), cap = 100000;
    final float[][] vec = npy(java.nio.file.Paths.get(a[4]), n), Q = npy(java.nio.file.Paths.get(a[5]), nq); final int dim = vec[0].length;
    final boolean[] small = new boolean[n]; final Random r = new Random(7); for (int c = 0; c < m; ) { final int i = r.nextInt(n); if (!small[i]) { small[i] = true; c++; } }
    int fails = 0;
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS 1");
        for (String p : new String[]{"id INTEGER", "tenant INTEGER", "tag STRING", "embedding ARRAY_OF_FLOATS"}) db.command("sql", "CREATE PROPERTY Doc." + p);
        for (int b = 0; b < n; b += 5000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 5000); i++)
          db.newVertex("Doc").set("id", i).set("tenant", small[i] ? 1 : 0).set("tag", small[i] ? "small" : "big").set("embedding", vec[i]).save(); }); }
        db.command("sql", "CREATE INDEX ON Doc (tenant) NOTUNIQUE");
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"EUCLIDEAN\"}");
        for (IndexInternal i : ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()) ((LSMVectorIndex) i).buildVectorGraphIfPending(null);   // CREATE INDEX over loaded rows already built it
        System.out.println("INFO built n " + n + " dim " + dim + " matching " + m + " queries " + nq);
        final int[][] tSmall = new int[nq][], tBig = new int[nq][]; long inCap = 0; int inCapUnder = 0;
        for (int qi = 0; qi < nq; qi++) {
          final double[] d = new double[n]; for (int i = 0; i < n; i++) { double s = 0; for (int j = 0; j < dim; j++) { final double x = Q[qi][j] - vec[i][j]; s += x * x; } d[i] = s; }
          final double[] sorted = d.clone(); Arrays.sort(sorted); final double cut = sorted[Math.min(cap, n) - 1];
          int c = 0; for (int i = 0; i < n; i++) if (small[i] && d[i] <= cut) c++; inCap += c; if (c < 10) inCapUnder++;
          tSmall[qi] = top10(d, small, true); tBig[qi] = top10(d, small, false);
        }
        System.out.printf(Locale.ROOT, "INFO in_cap mean %.2f matching rows among the exact %d nearest; queries with fewer than 10 there: %d/%d%n", inCap / (double) nq, cap, inCapUnder, nq);
        final String TPL = "CALL db.index.vector.queryNodes('Doc[embedding]', 10, $q%s) YIELD node, score %s RETURN node.id AS id";
        final String[][] shapes = {{"querynodes-post-filter", String.format(TPL, "", "WHERE node.tenant = 1"), "small", "info"},
            {"querynodes-where-map", String.format(TPL, ", {where: {tenant: 1}}", ""), "small", "check"},
            {"querynodes-where-sql", String.format(TPL, ", {where: \"tag = 'small'\"}", ""), "small", "check"},
            {"querynodes-broad-control", String.format(TPL, ", {where: {tenant: 0}}", ""), "big", "check"}};
        for (String[] sh : shapes) {
          final boolean wantSmall = sh[2].equals("small"); final int[][] truth = wantSmall ? tSmall : tBig;
          long rows = 0, under = 0, hit = 0, wrong = 0; final List<Double> lat = new ArrayList<>(); String err = null;
          for (int qi = 0; qi < nq; qi++) {
            final long t0 = System.nanoTime(); final List<Integer> got;
            try { got = ids(db, sh[1], Map.of("q", toList(Q[qi]))); } catch (Exception ex) { err = ex.getClass().getSimpleName() + ": " + String.valueOf(ex.getMessage()).split("\n")[0]; break; }
            lat.add((System.nanoTime() - t0) / 1e6); rows += got.size(); if (got.size() < 10) under++;
            final Set<Integer> want = new HashSet<>(); for (int x : truth[qi]) want.add(x);
            for (int g : got) { if (want.contains(g)) hit++; if (small[g] != wantSmall) wrong++; }
          }
          if (err != null) { System.out.println((sh[3].equals("info") ? "INFO " : "CHECK FAIL ") + sh[0] + ": engine error " + err); if (sh[3].equals("check")) fails++; continue; }
          Collections.sort(lat); final double rec = hit / (10.0 * nq); final boolean ok = under == 0 && wrong == 0 && rec >= 0.9; if (!ok && sh[3].equals("check")) fails++;
          System.out.printf(Locale.ROOT, "RESULT shape %s query [%s] rows_mean %.2f under10 %d/%d wrong_rows %d recall10 %.4f p50_ms %.2f%n", sh[0], sh[1], rows / (double) nq, under, nq, wrong, rec, lat.get(lat.size() / 2));
          System.out.printf(Locale.ROOT, "%s %s: every query answers 10 rows (%d under), all matching (%d wrong), recall@10 %.4f >= 0.9%n", sh[3].equals("info") ? "INFO" : (ok ? "CHECK ok  " : "CHECK FAIL"), sh[0], under, wrong, rec);
        }
      }
    }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
  }
  static int[] top10(final double[] d, final boolean[] small, final boolean wantSmall) {
    final PriorityQueue<Integer> pq = new PriorityQueue<>((x, y) -> Double.compare(d[y], d[x]));
    for (int i = 0; i < d.length; i++) if (small[i] == wantSmall) { pq.add(i); if (pq.size() > 10) pq.poll(); }
    return pq.stream().mapToInt(Integer::intValue).toArray();
  }
  static float[][] npy(final java.nio.file.Path p, final int limit) throws java.io.IOException {   // float32 little-endian C-order 2-D, npy format 1.0: the first `limit` rows
    try (java.nio.channels.FileChannel ch = java.nio.channels.FileChannel.open(p)) {
      final java.nio.ByteBuffer hd = java.nio.ByteBuffer.allocate(10); ch.read(hd, 0); final byte[] hb = hd.array(); final int hl = (hb[8] & 0xff) | ((hb[9] & 0xff) << 8);
      final java.nio.ByteBuffer hh = java.nio.ByteBuffer.allocate(hl); ch.read(hh, 10); final String h = new String(hh.array(), java.nio.charset.StandardCharsets.ISO_8859_1);
      if (!h.contains("<f4") || h.contains("True")) throw new IllegalArgumentException("not a float32 C-order npy: " + h);
      final java.util.regex.Matcher mm = java.util.regex.Pattern.compile("\\((\\d+), (\\d+)\\)").matcher(h); if (!mm.find()) throw new IllegalArgumentException(h);
      final int rows = Integer.parseInt(mm.group(1)), cols = Integer.parseInt(mm.group(2));
      if (limit > rows) throw new IllegalArgumentException(p + " has " + rows + " rows, " + limit + " asked");
      final java.nio.FloatBuffer fb = ch.map(java.nio.channels.FileChannel.MapMode.READ_ONLY, 10 + hl, (long) limit * cols * 4).order(java.nio.ByteOrder.LITTLE_ENDIAN).asFloatBuffer();
      final float[][] out = new float[limit][cols]; for (int i = 0; i < limit; i++) fb.get(out[i]); return out;
    }
  }
  static List<Float> toList(float[] q) { final List<Float> l = new ArrayList<>(q.length); for (float x : q) l.add(x); return l; }
  static List<Integer> ids(Database db, String cypher, Map<String, Object> p) {
    final List<Integer> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", cypher, p)) {
      while (rs.hasNext()) { final Result x = rs.next(); final Object v = x.getProperty("id"); if (v instanceof Number) out.add(((Number) v).intValue()); } }
    return out;
  }
}
