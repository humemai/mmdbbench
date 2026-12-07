// REMOVE WHEN: the PQ diagnosis (pq-diagnosis-20261021) is written up upstream or dropped. The probe pasted into issue-pq.md; keep identical.
import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.utility.FileUtils;
import com.arcadedb.utility.Pair;
import java.io.File;
import java.nio.*;
import java.nio.file.*;
import java.util.*;

/** args: siftsmallDir workDir. Reads siftsmall_{base,query}.fvecs and siftsmall_groundtruth.ivecs (corpus-texmex, 10,000 x 128). */
public class PqProbe {
  static float[][] fvecs(Path p) throws Exception {
    ByteBuffer b = ByteBuffer.wrap(Files.readAllBytes(p)).order(ByteOrder.LITTLE_ENDIAN);
    List<float[]> r = new ArrayList<>();
    while (b.hasRemaining()) { float[] v = new float[b.getInt()]; for (int i = 0; i < v.length; i++) v[i] = b.getFloat(); r.add(v); }
    return r.toArray(new float[0][]);
  }
  static int[][] ivecs(Path p) throws Exception {
    ByteBuffer b = ByteBuffer.wrap(Files.readAllBytes(p)).order(ByteOrder.LITTLE_ENDIAN);
    List<int[]> r = new ArrayList<>();
    while (b.hasRemaining()) { int[] v = new int[b.getInt()]; for (int i = 0; i < v.length; i++) v[i] = b.getInt(); r.add(v); }
    return r.toArray(new int[0][]);
  }
  static double l2(float[] a, float[] b) { double s = 0; for (int i = 0; i < a.length; i++) { double d = a[i] - b[i]; s += d * d; } return s; }
  static double recall(int[] got, int[] truth) { int h = 0; for (int g : got) for (int i = 0; i < 10; i++) if (g == truth[i]) { h++; break; } return h / 10.0; }

  public static void main(String[] a) throws Exception {
    float[][] base = fvecs(Path.of(a[0], "siftsmall_base.fvecs")), qs = fvecs(Path.of(a[0], "siftsmall_query.fvecs"));
    int[][] gt = ivecs(Path.of(a[0], "siftsmall_groundtruth.ivecs"));
    for (String[] v : new String[][] { {"none", ""}, {"int8", "\"quantization\": \"INT8\", "}, {"pq32", "\"quantization\": \"PRODUCT\", "} }) {
      String path = a[1] + "/" + v[0];
      FileUtils.deleteRecursively(new File(path));
      try (Database db = new DatabaseFactory(path).create()) {
        db.command("sql", "CREATE VERTEX TYPE Vec");
        db.command("sql", "CREATE PROPERTY Vec.vid INTEGER");
        db.command("sql", "CREATE PROPERTY Vec.embedding ARRAY_OF_FLOATS");
        db.transaction(() -> { for (int i = 0; i < base.length; i++) { MutableVertex x = db.newVertex("Vec"); x.set("vid", i); x.set("embedding", base[i]); x.save(); } });
        Set<String> before = new HashSet<>(List.of(new File(path).list()));
        db.command("sql", "CREATE INDEX ON Vec (embedding) LSM_VECTOR METADATA { \"dimensions\": 128, \"similarity\": \"EUCLIDEAN\", "
            + "\"maxConnections\": 32, \"beamWidth\": 100, " + v[1] + "\"storeVectorsInGraph\": false, \"addHierarchy\": false }");
        // SQL path, efSearch 100
        double sql = 0;
        for (int i = 0; i < qs.length; i++) {
          ResultSet rs = db.query("sql", "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance", "Vec[embedding]", qs[i], 10, 100);
          int[] ids = new int[10]; int n = 0; while (rs.hasNext() && n < 10) ids[n++] = ((Number) rs.next().getProperty("vid")).intValue();
          sql += recall(Arrays.copyOf(ids, n), gt[i]);
        }
        System.out.printf("%nRESULT %s | sql efSearch 100 | recall %.4f%n", v[0], sql / qs.length);
        if (v[0].equals("pq32")) {
          LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Vec[embedding]")).getIndexesOnBuckets()[0];
          for (int kk : new int[] { 10, 50, 100, 400 }) {
            double raw = 0, rr = 0;
            for (int i = 0; i < qs.length; i++) {
              List<Pair<RID, Float>> all = new ArrayList<>(idx.findNeighborsFromVectorApproximate(qs[i], kk));
              all.sort(Comparator.comparing(Pair::getSecond));
              int[] ids = new int[all.size()];
              for (int j = 0; j < ids.length; j++) ids[j] = ((Number) db.lookupByRID(all.get(j).getFirst(), true).asVertex().get("vid")).intValue();
              raw += recall(Arrays.copyOf(ids, Math.min(10, ids.length)), gt[i]);
              Integer[] o = new Integer[ids.length]; double[] d = new double[ids.length];
              for (int j = 0; j < ids.length; j++) { o[j] = j; d[j] = l2(qs[i], base[ids[j]]); }
              Arrays.sort(o, Comparator.comparingDouble(j -> d[j]));
              int[] top = new int[Math.min(10, ids.length)]; for (int j = 0; j < top.length; j++) top[j] = ids[o[j]];
              rr += recall(top, gt[i]);
            }
            System.out.printf("%nRESULT %s | findNeighborsFromVectorApproximate k=%d | pq_only %.4f | exact_rerank_of_same_candidates %.4f%n", v[0], kk, raw / qs.length, rr / qs.length);
          }
        }
        db.close();
        long bytes = 0; StringBuilder fl = new StringBuilder();
        for (File f : new File(path).listFiles()) if (!before.contains(f.getName()) && f.isFile()) { bytes += f.length(); fl.append(f.getName().replaceAll("^.*\\.(\\d+\\.\\d+\\.v\\d+\\.)?", "")).append('=').append(f.length()).append(' '); }
        System.out.printf("%nRESULT %s | new index files bytes %d | %s%n", v[0], bytes, fl.toString().trim());
      }
    }
  }
}
