// Timed A/B probe for the broad case of ArcadeData/arcadedb#10921 after PR #10957 (2026-10-30): the untimed verification sweep showed the broad control
// queryNodes(..., {where: {tenant: 0}}) slower on the merge 9b171025bb than on its parent f107a15d8e in 8 of 8 rows (2% to 33%, median 11%). Same data as
// Verify10685: N SIFT vectors (sift_train.npy, EUCLIDEAN), M rows tenant = 1 (seed 7), the rest tenant = 0, NONUNIQUE index on tenant, LSM_VECTOR on embedding.
// One warm-up pass over the NQ queries per shape, then PASSES timed passes; prints per shape the median over all timed queries and the mean per pass as `<x> ms` figures.
// Args (run1.sh prepends the db dir): DB N M NQ PASSES TRAIN.npy TEST.npy
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import java.util.*;

public class BroadPrefilterProbe {
  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final int n = Integer.parseInt(a[1]), m = Integer.parseInt(a[2]), nq = Integer.parseInt(a[3]), passes = Integer.parseInt(a[4]);
    final float[][] vec = npy(java.nio.file.Paths.get(a[5]), n), Q = npy(java.nio.file.Paths.get(a[6]), nq); final int dim = vec[0].length;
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
        for (IndexInternal i : ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()) ((LSMVectorIndex) i).buildVectorGraphIfPending(null);
        System.out.println("INFO built n " + n + " dim " + dim + " matching " + m + " queries " + nq + " passes " + passes);
        final String TPL = "CALL db.index.vector.queryNodes('Doc[embedding]', 10, $q%s) YIELD node, score RETURN node.id AS id";
        final String[][] shapes = {{"broad", String.format(TPL, ", {where: {tenant: 0}}"), "big"}, {"selective", String.format(TPL, ", {where: {tenant: 1}}"), "small"},
            {"unfiltered", String.format(TPL, ""), "any"}};
        for (String[] sh : shapes) {
          long under = 0, wrong = 0; final List<Double> lat = new ArrayList<>(); final double[] passMean = new double[passes];
          for (int p = -1; p < passes; p++) {
            double sum = 0;
            for (int qi = 0; qi < nq; qi++) {
              final long t0 = System.nanoTime(); final List<Integer> got = ids(db, sh[1], Map.of("q", toList(Q[qi]))); final double ms = (System.nanoTime() - t0) / 1e6;
              if (p < 0) { if (got.size() < 10) under++; for (int g : got) if (!sh[2].equals("any") && small[g] != sh[2].equals("small")) wrong++; continue; }
              lat.add(ms); sum += ms;
            }
            if (p >= 0) passMean[p] = sum / nq;
          }
          Collections.sort(lat); Arrays.sort(passMean);
          if (under > 0 || wrong > 0) { fails++; System.out.println("CHECK FAIL " + sh[0] + ": under10 " + under + " wrong " + wrong); }
          System.out.printf(Locale.ROOT, "RESULT %s where p50 %.3f ms%n", sh[0], lat.get(lat.size() / 2));
          System.out.printf(Locale.ROOT, "RESULT %s where pass-mean median %.3f ms%n", sh[0], passMean[passes / 2]);
        }
      }
    }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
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
