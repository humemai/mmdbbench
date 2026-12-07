import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.index.Index;
import com.arcadedb.index.sparsevector.LSMSparseVectorIndex;
import com.arcadedb.index.sparsevector.RidScore;

import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;

/**
 * Answers check for #9200 (companion of SparseScorerCost, which prints timings and recall but not the ids). Loads the same
 * 100k BigANN sparse vectors the same way (dimensions 30109, default quantization, 500-document commits, then compact()),
 * then answers the same first 1,000 queries of queries.dev.csr with LSMSparseVectorIndex.topK(q, w, 10, null):
 *
 *   default   sparseVectorScoringMaxPartitions 0 (adaptive split)
 *   serial    sparseVectorScoringMaxPartitions 1
 *   classic   serial with arcadedb.sparseVectorScoringWindow 0 (the document-at-a-time traversal), only on a build
 *             that has that setting (PR #9219); "absent" otherwise
 *
 * Prints recall@10 against the track's ground truth per way, and one line per query and way:
 *   IDS <way> <query> <id>:<score as raw float bits hex>,... (in rank order; id is the document's own "id" property)
 * so that two builds' answers can be compared id by id and a reordering checked for an exact score tie.
 *
 *   java SparseTopKIds <base_small.csr> <queries.dev.csr> <base_small.dev.gt> <dbPath>
 */
public class SparseTopKIds {
  static final int K = 10, NQ = 1000, N = 100_000;

  static Object[] csr(String path, int limit) throws IOException {
    try (FileChannel ch = FileChannel.open(Path.of(path))) {
      final ByteBuffer h = ByteBuffer.allocate(24).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(h, 0);
      h.flip();
      final long nrow = h.getLong(), ncol = h.getLong(), nnz = h.getLong();
      final int n = (int) Math.min(limit, nrow);
      final ByteBuffer ip = ByteBuffer.allocate((int) (8 * (nrow + 1))).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(ip, 24);
      final long[] p = new long[n + 1];
      for (int i = 0; i <= n; i++) p[i] = ip.getLong(8 * i);
      final int used = (int) p[n];
      final ByteBuffer ib = ByteBuffer.allocate(4 * used).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(ib, 24 + 8 * (nrow + 1));
      ib.flip();
      final ByteBuffer vb = ByteBuffer.allocate(4 * used).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(vb, 24 + 8 * (nrow + 1) + 4 * nnz);
      vb.flip();
      final int[][] idx = new int[n][];
      final float[][] val = new float[n][];
      for (int r = 0; r < n; r++) {
        final int len = (int) (p[r + 1] - p[r]);
        idx[r] = new int[len];
        val[r] = new float[len];
        ib.asIntBuffer().position((int) p[r]).get(idx[r]);
        vb.asFloatBuffer().position((int) p[r]).get(val[r]);
      }
      return new Object[] { idx, val, (int) ncol };
    }
  }

  static GlobalConfiguration windowSetting() {
    try {
      return GlobalConfiguration.valueOf("SPARSE_VECTOR_SCORING_WINDOW");
    } catch (IllegalArgumentException e) {
      return null;
    }
  }

  public static void main(String[] a) throws Exception {
    final Object[] b = csr(a[0], N), qs = csr(a[1], NQ);
    final int[][] bi = (int[][]) b[0], qi = (int[][]) qs[0];
    final float[][] bv = (float[][]) b[1], qv = (float[][]) qs[1];
    final ByteBuffer g = ByteBuffer.wrap(Files.readAllBytes(Path.of(a[2]))).order(ByteOrder.LITTLE_ENDIAN);
    final int gq = g.getInt(), gk = g.getInt();
    final int[][] truth = new int[gq][gk];
    for (int q = 0; q < gq; q++) for (int j = 0; j < gk; j++) truth[q][j] = g.getInt();
    final GlobalConfiguration win = windowSetting();
    try (DatabaseFactory f = new DatabaseFactory(a[3])) {
      if (f.exists()) f.open().drop();
      final Database db = f.create();
      System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
          + System.getProperty("java.version") + ", " + Runtime.getRuntime().availableProcessors() + " cpus, sparseVectorScoringWindow "
          + (win == null ? "absent" : win.getValueAsInteger()));
      db.command("sql", "CREATE DOCUMENT TYPE Doc");
      db.command("sql", "CREATE PROPERTY Doc.id LONG");
      db.command("sql", "CREATE PROPERTY Doc.tokens ARRAY_OF_INTEGERS");
      db.command("sql", "CREATE PROPERTY Doc.weights ARRAY_OF_FLOATS");
      db.command("sql", "CREATE INDEX ON Doc (tokens, weights) LSM_SPARSE_VECTOR METADATA {\"dimensions\": 30109}");
      db.begin();
      for (int i = 0; i < N; i++) {
        db.newDocument("Doc").set("id", (long) i, "tokens", bi[i], "weights", bv[i]).save();
        if (i % 500 == 499) { db.commit(); db.begin(); }
      }
      db.commit();
      LSMSparseVectorIndex idx = null;
      for (Index i : db.getSchema().getIndexes()) if (i instanceof LSMSparseVectorIndex s) { s.compact(); idx = s; }
      final LSMSparseVectorIndex sparse = idx;
      System.out.println("index stats " + sparse.getStats());
      final Object winDefault = win == null ? null : win.getValue();
      final String[] ways = win == null ? new String[] { "default", "serial" } : new String[] { "default", "serial", "classic" };
      final Map<String, Double> recall = new LinkedHashMap<>();
      final List<String> lines = new ArrayList<>();
      for (String way : ways) {
        GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue(way.equals("default") ? 0 : 1);
        if (win != null) win.setValue(way.equals("classic") ? 0 : winDefault);
        double r = 0;
        for (int q = 0; q < NQ; q++) {
          final Set<Integer> want = new HashSet<>();
          for (int v : truth[q]) want.add(v);
          final StringBuilder sb = new StringBuilder("IDS " + way + " " + q + " ");
          int j = 0;
          for (RidScore rs : sparse.topK(qi[q], qv[q], K, null)) {
            final int id = ((Number) rs.rid().asDocument().get("id")).intValue();
            if (want.contains(id)) r += 1.0 / K;
            sb.append(j++ == 0 ? "" : ",").append(id).append(':').append(Integer.toHexString(Float.floatToIntBits(rs.score())));
          }
          lines.add(sb.toString());
        }
        recall.put(way, r / NQ);
      }
      GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue(0);
      if (win != null) win.setValue(winDefault);
      recall.forEach((w, r) -> System.out.printf("recall@10 %s %.4f%n", w, r));
      lines.forEach(System.out::println);
      db.drop();
    }
  }
}
