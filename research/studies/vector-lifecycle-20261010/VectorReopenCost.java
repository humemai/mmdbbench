import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.util.*;

/**
 * VectorReopenCost DBDIR SIM QUANT (2026-10-10): does a dense LSM_VECTOR index stay as fast and as accurate through close, reopen,
 * writes and reopen again? Index settings are the dense lane's (maxConnections 32, beamWidth 100, addHierarchy, storeVectorsInGraph
 * false, efSearch 100, k 10). SIFT train vectors (19,000 built, the last 1,000 inserted later), 200 test queries, exact top 10 by
 * brute force over the live set as the oracle. Per state: open time, recall@10 (mean, min), the first query, the median and the
 * 95th percentile of 3 passes over the 200 queries, and the largest files on disk.
 */
public class VectorReopenCost {
  static final int DIM = 128, K = 10, EF = 100, N = 19000, NQ = 200;
  static String SIM;
  static final Map<Integer, float[]> live = new TreeMap<>();

  static float[][] load(final String p) throws Exception {
    try (RandomAccessFile f = new RandomAccessFile(p, "r"); FileChannel c = f.getChannel()) {
      final ByteBuffer b = ByteBuffer.allocate((int) c.size()).order(ByteOrder.LITTLE_ENDIAN);
      c.read(b);
      b.flip();
      final int n = (int) ((c.size() - 128) / 4 / DIM);
      b.position(128);
      final float[][] r = new float[n][DIM];
      for (int i = 0; i < n; i++)
        for (int j = 0; j < DIM; j++)
          r[i][j] = b.getFloat();
      return r;
    }
  }

  static double dist(final float[] a, final float[] b) {
    if (SIM.equals("EUCLIDEAN")) {
      double s = 0;
      for (int i = 0; i < DIM; i++) {
        final double d = (double) a[i] - b[i];
        s += d * d;
      }
      return s;
    }
    double dot = 0, na = 0, nb = 0;
    for (int i = 0; i < DIM; i++) {
      dot += (double) a[i] * b[i];
      na += (double) a[i] * a[i];
      nb += (double) b[i] * b[i];
    }
    return 1 - dot / Math.sqrt(na * nb);
  }

  static Set<Integer> exact(final float[] q) {
    final PriorityQueue<double[]> pq = new PriorityQueue<>((x, y) -> Double.compare(y[0], x[0]));
    for (final Map.Entry<Integer, float[]> e : live.entrySet()) {
      final double d = dist(q, e.getValue());
      if (pq.size() < K)
        pq.add(new double[] { d, e.getKey() });
      else if (d < pq.peek()[0]) {
        pq.poll();
        pq.add(new double[] { d, e.getKey() });
      }
    }
    final Set<Integer> s = new HashSet<>();
    for (final double[] x : pq)
      s.add((int) x[1]);
    return s;
  }

  static List<Integer> search(final Database db, final float[] q) {
    final List<Integer> ids = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "SELECT vid, distance FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance", "Article[embedding]", q, K, EF)) {
      while (rs.hasNext())
        ids.add(((Number) rs.next().getProperty("vid")).intValue());
    }
    return ids;
  }

  static String files(final String dir) {
    final List<File> fs = new ArrayList<>(Arrays.asList(Objects.requireNonNull(new File(dir).listFiles())));
    fs.removeIf(x -> !x.isFile() || x.length() == 0);
    fs.sort((x, y) -> Long.compare(y.length(), x.length()));
    final StringBuilder sb = new StringBuilder();
    for (int i = 0; i < Math.min(6, fs.size()); i++)
      sb.append(fs.get(i).getName()).append('(').append(fs.get(i).length() / 1024).append("K) ");
    return sb.toString().trim();
  }

  static void probe(final Database db, final String state, final double openMs, final float[][] qs, final String dir) {
    final long t0 = System.nanoTime();
    final List<Integer> first = search(db, qs[0]);
    final double firstMs = (System.nanoTime() - t0) / 1e6;
    final List<Double> times = new ArrayList<>();
    double recallSum = 0, recallMin = 1;
    int short_ = 0;
    for (int pass = 0; pass < 3; pass++)
      for (final float[] q : qs) {
        final long s = System.nanoTime();
        final List<Integer> r = search(db, q);
        times.add((System.nanoTime() - s) / 1e6);
        if (pass == 0) {
          final Set<Integer> ex = exact(q);
          int hit = 0;
          for (final int id : r)
            if (ex.contains(id))
              hit++;
          final double rc = hit / (double) K;
          recallSum += rc;
          recallMin = Math.min(recallMin, rc);
          if (r.size() < K)
            short_++;
        }
      }
    Collections.sort(times);
    System.out.printf("RESULT %-34s open %7.1f ms | first query %8.1f ms | median %6.2f ms, p95 %6.2f ms | recall@10 mean %.4f min %.2f short %d | disk: %s%n", state, openMs,
        firstMs, times.get(times.size() / 2), times.get((int) (times.size() * 0.95)), recallSum / qs.length, recallMin, short_, files(dir));
  }

  public static void main(final String[] a) throws Exception {
    final String dir = a[0] + "/d";
    SIM = a[1];
    final boolean int8 = a[2].equals("INT8");
    final float[][] train = load("/data/dense/sift_train.npy"), test = load("/data/dense/sift_test.npy");
    final float[][] qs = Arrays.copyOf(test, NQ);
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version")
        + ", sim " + SIM + ", quant " + a[2] + ", vectors " + N + " (+1,000 later)");
    final DatabaseFactory f = new DatabaseFactory(dir);
    Database db = f.create();
    db.getSchema().createVertexType("Article");
    db.getSchema().getType("Article").createProperty("vid", com.arcadedb.schema.Type.INTEGER);
    db.getSchema().getType("Article").createProperty("embedding", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
    final long b0 = System.nanoTime();
    try (GraphBatch gb = db.batch().withBatchSize(10000).withCommitEvery(10000).withWAL(true).build()) {
      for (int s = 0; s < N; s += 10000) {
        final int e = Math.min(N, s + 10000);
        final Object[][] rows = new Object[e - s][];
        for (int i = s; i < e; i++) {
          rows[i - s] = new Object[] { "vid", i, "embedding", train[i] };
          live.put(i, train[i]);
        }
        gb.createVertices("Article", rows);
      }
    }
    db.command("sql", "CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA { \"dimensions\": 128, \"similarity\": \"" + SIM + "\", \"maxConnections\": 32, \"beamWidth\": 100, "
        + (int8 ? "\"quantization\": \"INT8\", " : "") + "\"storeVectorsInGraph\": false, \"addHierarchy\": true }");
    System.out.printf("RESULT build %.1f s%n", (System.nanoTime() - b0) / 1e9);
    probe(db, "fresh build", 0, qs, dir);
    db.close();
    long o0 = System.nanoTime();
    db = f.open();
    probe(db, "reopened (clean close)", (System.nanoTime() - o0) / 1e6, qs, dir);
    db.begin();
    for (int i = N; i < N + 1000; i++) {
      db.command("sql", "INSERT INTO Article SET vid = :v, embedding = :e", Map.of("v", i, "e", train[i]));
      live.put(i, train[i]);
    }
    db.commit();
    for (int lo = 0; lo < 1000; lo += 200) {
      final List<Integer> ids = new ArrayList<>();
      for (int i = lo; i < lo + 200; i++)
        ids.add(i * 19);
      db.begin();
      db.command("sql", "DELETE FROM Article WHERE vid IN :ids", Map.of("ids", ids));
      db.commit();
      for (final int id : ids)
        live.remove(id);
    }
    probe(db, "after 1,000 inserts, 1,000 deletes", 0, qs, dir);
    db.close();
    o0 = System.nanoTime();
    db = f.open();
    probe(db, "reopened after writes", (System.nanoTime() - o0) / 1e6, qs, dir);
    db.close();
    o0 = System.nanoTime();
    db = f.open();
    probe(db, "reopened again", (System.nanoTime() - o0) / 1e6, qs, dir);
    db.close();
    System.exit(0);
  }
}
