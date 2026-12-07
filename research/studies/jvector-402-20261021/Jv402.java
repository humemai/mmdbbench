// REMOVE WHEN: the jvector 4.0.2 bump to ArcadeDB is decided (PR opened or dropped).
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.util.*;
import java.util.stream.IntStream;

/**
 * Jv402 DBDIR QUANT(NONE|INT8) N: LSM_VECTOR build, recall@10 at efSearch 50/100/200, indicative p50 latency (500 queries after a
 * warm-up pass), reopen after close, a small sparse-index check, which jvector provider and float-vector class are live. SIFT
 * train (first N of the 1M) with exact ground truth computed here over those N for 500 queries. Latency is indicative only.
 */
public class Jv402 {
  static final int DIM = 128, K = 10, NQ = 500;

  static float[][] load(final String p, final int n) throws Exception {
    try (RandomAccessFile f = new RandomAccessFile(p, "r"); FileChannel c = f.getChannel()) {
      final ByteBuffer b = ByteBuffer.allocate(n * DIM * 4).order(ByteOrder.LITTLE_ENDIAN);
      c.position(128);
      while (b.hasRemaining() && c.read(b) > 0) { }
      b.flip();
      final float[][] r = new float[n][DIM];
      for (int i = 0; i < n; i++)
        for (int j = 0; j < DIM; j++)
          r[i][j] = b.getFloat();
      return r;
    }
  }

  static int[][] truth(final float[][] base, final float[][] qs) {
    final int[][] gt = new int[qs.length][];
    IntStream.range(0, qs.length).parallel().forEach(qi -> {
      final PriorityQueue<double[]> pq = new PriorityQueue<>((x, y) -> Double.compare(y[0], x[0]));
      for (int i = 0; i < base.length; i++) {
        double s = 0;
        for (int d = 0; d < DIM; d++) {
          final double x = (double) qs[qi][d] - base[i][d];
          s += x * x;
        }
        if (pq.size() < K)
          pq.add(new double[] { s, i });
        else if (s < pq.peek()[0]) {
          pq.poll();
          pq.add(new double[] { s, i });
        }
      }
      final int[] r = new int[K];
      int k = 0;
      for (final double[] x : pq)
        r[k++] = (int) x[1];
      gt[qi] = r;
    });
    return gt;
  }

  static List<Integer> search(final Database db, final float[] q, final int ef) {
    final List<Integer> ids = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?)))", "Article[embedding]", q, K, ef)) {
      while (rs.hasNext())
        ids.add(((Number) rs.next().getProperty("vid")).intValue());
    }
    return ids;
  }

  static void probe(final Database db, final String state, final float[][] qs, final int[][] gt, final int[] efs) {
    for (final int ef : efs) {
      for (final float[] q : qs)
        search(db, q, ef); // warm-up pass
      final double[] t = new double[qs.length];
      double rec = 0;
      int shortRes = 0;
      for (int i = 0; i < qs.length; i++) {
        final long s = System.nanoTime();
        final List<Integer> r = search(db, qs[i], ef);
        t[i] = (System.nanoTime() - s) / 1e6;
        final Set<Integer> want = new HashSet<>();
        for (final int g : gt[i])
          want.add(g);
        int hit = 0;
        for (final int id : r)
          if (want.contains(id))
            hit++;
        rec += hit / (double) K;
        if (r.size() < K)
          shortRes++;
      }
      Arrays.sort(t);
      System.out.printf("RESULT search state=%s ef=%d recall10=%.4f p50_ms=%.3f p95_ms=%.3f short=%d%n", state, ef, rec / qs.length, t[t.length / 2],
          t[(int) (t.length * 0.95)], shortRes);
    }
  }

  static void sparse(final String dir) {
    final Random rnd = new Random(11);
    final int docs = 2000, nnz = 30, dims = 1000;
    final int[][] idx = new int[docs][];
    final float[][] val = new float[docs][];
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      final Database db = f.create();
      db.command("sql", "CREATE DOCUMENT TYPE Doc");
      db.command("sql", "CREATE PROPERTY Doc.id LONG");
      db.command("sql", "CREATE PROPERTY Doc.tokens ARRAY_OF_INTEGERS");
      db.command("sql", "CREATE PROPERTY Doc.weights ARRAY_OF_FLOATS");
      db.command("sql", "CREATE INDEX ON Doc (tokens, weights) LSM_SPARSE_VECTOR METADATA {\"dimensions\": " + dims + "}");
      db.begin();
      for (int i = 0; i < docs; i++) {
        final TreeSet<Integer> ts = new TreeSet<>();
        while (ts.size() < nnz)
          ts.add(rnd.nextInt(dims));
        idx[i] = ts.stream().mapToInt(Integer::intValue).toArray();
        val[i] = new float[nnz];
        for (int j = 0; j < nnz; j++)
          val[i][j] = 0.1f + rnd.nextFloat();
        db.newDocument("Doc").set("id", (long) i, "tokens", idx[i], "weights", val[i]).save();
      }
      db.commit();
      double rec = 0;
      final int nq = 50;
      for (int q = 0; q < nq; q++) {
        final int[] qi = idx[q];
        final float[] qv = val[q];
        final double[] sc = new double[docs];
        for (int i = 0; i < docs; i++) {
          int a = 0, b = 0;
          while (a < qi.length && b < idx[i].length) {
            if (qi[a] == idx[i][b])
              sc[i] += (double) qv[a++] * val[i][b++];
            else if (qi[a] < idx[i][b])
              a++;
            else
              b++;
          }
        }
        final Integer[] order = new Integer[docs];
        for (int i = 0; i < docs; i++)
          order[i] = i;
        Arrays.sort(order, (x, y) -> Double.compare(sc[y], sc[x]));
        final Set<Long> want = new HashSet<>();
        for (int i = 0; i < K; i++)
          want.add((long) order[i]);
        int hit = 0;
        try (ResultSet rs = db.query("sql", "SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?))", "Doc[tokens,weights]", qi, qv, K)) {
          while (rs.hasNext()) {
            final var r = rs.next();
            final Object id = r.hasProperty("id") ? r.getProperty("id") : r.getElement().get().get("id");
            if (want.contains(((Number) id).longValue()))
              hit++;
          }
        }
        rec += hit / (double) K;
      }
      System.out.printf("RESULT sparse recall10=%.4f docs=%d queries=%d%n", rec / nq, docs, nq);
      db.close();
    }
  }

  public static void main(final String[] a) throws Exception {
    final String dir = a[0] + "/d";
    final boolean int8 = a[1].equals("INT8");
    final int n = Integer.parseInt(a[2]);
    final var vp = com.arcadedb.utility.VectorApiSupport.jvectorProvider();
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version")
        + " cpus " + Runtime.getRuntime().availableProcessors());
    System.out.println("RESULT provider " + vp.getClass().getName() + " floatvec " + vp.getVectorTypeSupport().createFloatVector(DIM).getClass().getName());
    System.out.println("RESULT props " + System.getProperty("jvector.enable_native_vectorization") + " " + System.getProperty("jvector.vectorization_provider"));
    final float[][] train = load("/data/dense1m/sift_train.npy", n);
    final float[][] qs = load("/data/dense1m/sift_test.npy", NQ);
    final long g0 = System.nanoTime();
    final int[][] gt = truth(train, qs);
    System.out.printf("RESULT groundtruth %.1f s%n", (System.nanoTime() - g0) / 1e9);
    final DatabaseFactory f = new DatabaseFactory(dir);
    Database db = f.create();
    db.getSchema().createVertexType("Article");
    db.getSchema().getType("Article").createProperty("vid", com.arcadedb.schema.Type.INTEGER);
    db.getSchema().getType("Article").createProperty("embedding", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
    final long b0 = System.nanoTime();
    try (GraphBatch gb = db.batch().withBatchSize(10000).withCommitEvery(10000).withWAL(true).build()) {
      for (int s = 0; s < n; s += 10000) {
        final int e = Math.min(n, s + 10000);
        final Object[][] rows = new Object[e - s][];
        for (int i = s; i < e; i++)
          rows[i - s] = new Object[] { "vid", i, "embedding", train[i] };
        gb.createVertices("Article", rows);
      }
    }
    final long b1 = System.nanoTime();
    db.command("sql", "CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA { \"dimensions\": 128, \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 32, \"beamWidth\": 100, "
        + (int8 ? "\"quantization\": \"INT8\", " : "") + "\"storeVectorsInGraph\": false, \"addHierarchy\": true }");
    System.out.printf("RESULT build load_s=%.2f index_s=%.2f%n", (b1 - b0) / 1e9, (System.nanoTime() - b1) / 1e9);
    probe(db, "fresh", qs, gt, new int[] { 50, 100, 200 });
    db.close();
    final long o0 = System.nanoTime();
    db = f.open();
    System.out.printf("RESULT reopen open_ms=%.1f%n", (System.nanoTime() - o0) / 1e6);
    probe(db, "reopened", qs, gt, new int[] { 100 });
    db.close();
    if (!int8)
      sparse(a[0] + "/sparse");
    System.out.println("RESULT done");
    System.exit(0);
  }
}
