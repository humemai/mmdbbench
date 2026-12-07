import com.arcadedb.database.*;
import com.arcadedb.index.Index;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.sparsevector.LSMSparseVectorIndex;
import com.arcadedb.index.sparsevector.RidScore;
import com.arcadedb.query.sql.executor.*;
import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;

/**
 * Sparse top-10 on the BigANN sparse track's SPLADE corpus, the way our benchmark's lane builds it (LSM_SPARSE_VECTOR,
 * dimensions 30109, engine default quantization, 500-document commits, a blocking compact()), timed at three layers:
 *   index   LSMSparseVectorIndex.topK(...)                               the scorer alone
 *   sql     SELECT vector.sparseNeighbors(?, ?, ?, ?) AS n               + the SQL function (record load per hit)
 *   lane    SELECT expand(vector.sparseNeighbors(...)) + toJSON per row  the benchmark's exact form
 * Recall@10 against the track's exact ground truth.
 *
 *   java SparseLayers <base.csr> <queries.csr> <base.gt> <nDocs> <dbPath> <rounds> [jfrSeconds]
 */
public class SparseLayers {
  static final int K = 10, NQ = 1000;

  record Csr(long[] indptr, int[] idx, float[] val) {
    int[] rowIdx(int r) { return Arrays.copyOfRange(idx, (int) indptr[r], (int) indptr[r + 1]); }
    float[] rowVal(int r) { return Arrays.copyOfRange(val, (int) indptr[r], (int) indptr[r + 1]); }
  }

  static Csr read(String path, int limit) throws IOException {
    try (FileChannel ch = FileChannel.open(Path.of(path))) {
      ByteBuffer h = ByteBuffer.allocate(24).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(h, 0); h.flip();
      long nrow = h.getLong(), ncol = h.getLong(), nnz = h.getLong();
      int n = (int) Math.min(limit, nrow);
      ByteBuffer ip = ByteBuffer.allocate((int) (8 * (nrow + 1))).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(ip, 24); ip.flip();
      long[] indptr = new long[n + 1];
      for (int i = 0; i <= n; i++) indptr[i] = ip.getLong(8 * i);
      long idxBase = 24 + 8 * (nrow + 1), datBase = idxBase + 4 * nnz, used = indptr[n];
      ByteBuffer ib = ByteBuffer.allocate((int) (4 * used)).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(ib, idxBase); ib.flip();
      ByteBuffer db = ByteBuffer.allocate((int) (4 * used)).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(db, datBase); db.flip();
      int[] idx = new int[(int) used]; float[] val = new float[(int) used];
      ib.asIntBuffer().get(idx); db.asFloatBuffer().get(val);
      return new Csr(indptr, idx, val);
    }
  }

  static int[][] gt(String path) throws IOException {
    ByteBuffer b = ByteBuffer.wrap(Files.readAllBytes(Path.of(path))).order(ByteOrder.LITTLE_ENDIAN);
    int nq = b.getInt(), k = b.getInt();
    int[][] out = new int[nq][k];
    for (int q = 0; q < nq; q++) for (int j = 0; j < k; j++) out[q][j] = b.getInt();
    return out;
  }

  interface Op { Object run(int q); }

  public static void main(String[] a) throws Exception {
    int nDocs = Integer.parseInt(a[3]), rounds = Integer.parseInt(a[5]);
    int jfrSeconds = a.length > 6 ? Integer.parseInt(a[6]) : 0;
    Csr base = read(a[0], nDocs), qs = read(a[1], NQ);
    int[][] truth = gt(a[2]);
    try (DatabaseFactory f = new DatabaseFactory(a[4])) {
      if (f.exists()) f.open().drop();
      Database db = f.create();
      System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
      db.command("sql", "CREATE DOCUMENT TYPE Doc");
      db.command("sql", "CREATE PROPERTY Doc.id LONG");
      db.command("sql", "CREATE PROPERTY Doc.tokens ARRAY_OF_INTEGERS");
      db.command("sql", "CREATE PROPERTY Doc.weights ARRAY_OF_FLOATS");
      // SPARSE_META appends keys to the index metadata, e.g. ', "rescoreOversample": 0' (#8582) to time the scorer
      // without rescoring; empty by default, so earlier runs are unchanged.
      String meta = "{\"dimensions\": 30109" + System.getenv().getOrDefault("SPARSE_META", "") + "}";
      System.out.println("RESULT index metadata " + meta);
      db.command("sql", "CREATE INDEX ON Doc (tokens, weights) LSM_SPARSE_VECTOR METADATA " + meta);
      long t0 = System.nanoTime();
      db.begin();
      for (int i = 0; i < nDocs; i++) {
        db.newDocument("Doc").set("id", (long) i, "tokens", base.rowIdx(i), "weights", base.rowVal(i)).save();
        if (i % 500 == 499) { db.commit(); db.begin(); }
      }
      db.commit();
      long t1 = System.nanoTime();
      List<LSMSparseVectorIndex> sparse = new ArrayList<>();
      for (Index idx : db.getSchema().getIndexes())
        if (idx instanceof LSMSparseVectorIndex s) sparse.add(s);
      for (LSMSparseVectorIndex s : sparse) s.compact();
      long t2 = System.nanoTime();
      System.out.printf("RESULT loaded %,d docs in %.1f s, compacted %d sub-index(es) in %.1f s%n", nDocs, (t1 - t0) / 1e9, sparse.size(), (t2 - t1) / 1e9);
      final String name = "Doc[tokens,weights]";
      final LSMSparseVectorIndex idx0 = sparse.get(0);

      LinkedHashMap<String, Op> ops = new LinkedHashMap<>();
      ops.put("index  topK() on the sub-index", q -> idx0.topK(qs.rowIdx(q), qs.rowVal(q), K, null));
      ops.put("sql    vector.sparseNeighbors(...) AS n", q -> {
        try (ResultSet rs = db.query("sql", "SELECT `vector.sparseNeighbors`(?, ?, ?, ?) AS n", name, qs.rowIdx(q), qs.rowVal(q), K)) {
          return rs.next().getProperty("n");
        }
      });
      ops.put("lane   expand(...) + toJSON per row", q -> {
        int n = 0;
        try (ResultSet rs = db.query("sql", "SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?))", name, qs.rowIdx(q), qs.rowVal(q), K)) {
          while (rs.hasNext()) n += rs.next().toJSON().length();
        }
        return n;
      });

      // recall from the index layer, untimed
      double rec = 0;
      for (int q = 0; q < NQ; q++) {
        Set<Integer> want = new HashSet<>(); for (int v : truth[q]) want.add(v);
        int hit = 0;
        for (RidScore rs : idx0.topK(qs.rowIdx(q), qs.rowVal(q), K, null)) {
          long id = ((Number) rs.rid().asDocument().get("id")).longValue();
          if (want.contains((int) id)) hit++;
        }
        rec += hit / (double) K;
      }
      System.out.printf("RESULT recall@10 %.4f over %d queries%n", rec / NQ, NQ);

      Map<String, List<double[]>> per = new LinkedHashMap<>();
      for (int r = 0; r < rounds; r++)
        for (Map.Entry<String, Op> e : ops.entrySet()) {
          double[] t = new double[NQ];
          for (int q = 0; q < NQ; q++) { long b = System.nanoTime(); e.getValue().run(q); t[q] = (System.nanoTime() - b) / 1e6; }
          Arrays.sort(t);
          per.computeIfAbsent(e.getKey(), x -> new ArrayList<>()).add(new double[] { t[NQ / 2], t[(int) (NQ * 0.99)] });
        }
      for (Map.Entry<String, List<double[]>> e : per.entrySet()) {
        List<double[]> l = e.getValue().subList(1, e.getValue().size());
        double[] p50 = l.stream().mapToDouble(x -> x[0]).sorted().toArray(), p99 = l.stream().mapToDouble(x -> x[1]).sorted().toArray();
        System.out.printf("RESULT %-40s p50 %8.3f ms  p99 %8.3f ms  (median of %d rounds after a warm-up round)%n", e.getKey(), p50[p50.length / 2], p99[p99.length / 2], l.size());
      }
      if (jfrSeconds > 0) {
        jdk.jfr.Recording rj = new jdk.jfr.Recording(jdk.jfr.Configuration.getConfiguration("profile"));
        rj.start();
        long end = System.nanoTime() + jfrSeconds * 1_000_000_000L; int q = 0;
        while (System.nanoTime() < end) { idx0.topK(qs.rowIdx(q), qs.rowVal(q), K, null); q = (q + 1) % NQ; }
        rj.stop(); rj.dump(Path.of("/w/sparse-" + nDocs + ".jfr")); rj.close();
        System.out.println("JFR /w/sparse-" + nDocs + ".jfr");
      }
      db.drop();
    }
  }
}
