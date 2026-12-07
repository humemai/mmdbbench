import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.*;
import java.nio.file.*;
import java.util.*;

/**
 * VecLean DBDIR SIM N NQ GT (diagnostic copy of VecScale, 2026-10-11): the harness does NOT keep the N training vectors on the heap (VecScale holds N*128 floats = 512 MB at 1M, which shrinks the heap the engine's auto-sized caches see); rows are read from the npy file in chunks while loading and one at a time for the distance checks. Everything else is identical.
 * VecScale DBDIR SIM N NQ GT: LSM_VECTOR scaling point (2026-10-11). Dense lane settings (maxConnections 32, beamWidth 100, addHierarchy true,
 * storeVectorsInGraph false, efSearch 100, k 10, fp32), real SIFT1M rows 0..N-1, built through GraphBatch (WAL on, 10,000 per commit, index created after the load).
 * Prints one RESULT line per measured quantity (key=value): load, index build, first query, warm pass of NQ queries (p50/p99 ms), recall@10 against the Oracle file
 * (tie tolerant, as DenseLane), distance error, files on disk after close, reopen time and first query after reopen, memory readings.
 */
public class VecLean {
  static final int K = 10, EF = 100, D = Util.DIM;
  static String SIM; static float[] qs, wq; static int NTRAIN;

  static double dist(float[] v, int off, float[] q, int qoff) {
    if (SIM.equals("EUCLIDEAN")) { double s = 0; for (int i = 0; i < D; i++) { double d = (double) v[off + i] - q[qoff + i]; s += d * d; } return s; }
    double dot = 0, na = 0, nb = 0;
    for (int i = 0; i < D; i++) { double x = v[off + i], y = q[qoff + i]; dot += x * y; na += x * x; nb += y * y; }
    return 1 - dot / Math.sqrt(na * nb);
  }

  static java.io.RandomAccessFile TRAIN;
  static float[] trainRow(int i) throws Exception {
    byte[] b = new byte[D * 4]; TRAIN.seek(128L + (long) i * D * 4); TRAIN.readFully(b);
    java.nio.FloatBuffer fb = java.nio.ByteBuffer.wrap(b).order(java.nio.ByteOrder.LITTLE_ENDIAN).asFloatBuffer(); float[] r = new float[D]; fb.get(r); return r;
  }
  static float[] row(float[] src, int i) { return Arrays.copyOfRange(src, i * D, i * D + D); }

  static List<int[]> search(Database db, float[] q, List<Double> ds) {
    List<int[]> ids = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "SELECT vid, distance FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance", "Article[embedding]", q, K, EF)) {
      while (rs.hasNext()) { Result r = rs.next(); ids.add(new int[] { ((Number) r.getProperty("vid")).intValue() }); if (ds != null) ds.add(((Number) r.getProperty("distance")).doubleValue()); }
    }
    return ids;
  }

  public static void main(String[] a) throws Exception {
    final String dir = a[0]; SIM = a[1]; final int n = Integer.parseInt(a[2]), nq = Integer.parseInt(a[3]); final String gtFile = a[4];
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version")
        + ", sim " + SIM + ", n " + n + ", nq " + nq + ", availableProcessors " + Runtime.getRuntime().availableProcessors() + ", maxHeap_MB " + (Runtime.getRuntime().maxMemory() >> 20));
    TRAIN = new java.io.RandomAccessFile("/data/sift_train.npy", "r"); NTRAIN = n;
    qs = Util.loadRows("/data/sift_test.npy", 0, nq);
    wq = Util.loadRows("/data/sift_test.npy", 5000, 50);   // warm-up queries, not in the measured set
    double[] kth = new double[nq];
    for (String l : Files.readAllLines(Paths.get(gtFile))) { String[] p = l.split("\t"); kth[Integer.parseInt(p[0])] = Double.parseDouble(p[1]); }
    System.out.println(Util.mem("after-data-load"));

    DatabaseFactory f = new DatabaseFactory(dir + "/d");
    Database db = f.create();
    db.getSchema().createVertexType("Article");
    db.getSchema().getType("Article").createProperty("vid", com.arcadedb.schema.Type.INTEGER);
    db.getSchema().getType("Article").createProperty("embedding", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
    long t0 = System.nanoTime();
    try (GraphBatch gb = db.batch().withBatchSize(10000).withCommitEvery(10000).withWAL(true).build()) {
      for (int s = 0; s < n; s += 10000) {
        int e = Math.min(n, s + 10000); Object[][] rows = new Object[e - s][];
        float[] chunk = Util.loadRows("/data/sift_train.npy", s, e - s);
        for (int i = s; i < e; i++) rows[i - s] = new Object[] { "vid", i, "embedding", row(chunk, i - s) };
        gb.createVertices("Article", rows);
      }
    }
    double loadS = (System.nanoTime() - t0) / 1e9;
    System.out.printf(Locale.ROOT, "RESULT load_s=%.3f load_us_per_vec=%.3f%n", loadS, loadS * 1e6 / n);
    long heapBefore = Util.heapUsedAfterGc();
    System.out.println(Util.mem("after-load"));

    long[] gc0 = Util.gc();
    t0 = System.nanoTime();
    db.command("sql", "CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA { \"dimensions\": 128, \"similarity\": \"" + SIM
        + "\", \"maxConnections\": 32, \"beamWidth\": 100, \"storeVectorsInGraph\": false, \"addHierarchy\": true }");
    double idxS = (System.nanoTime() - t0) / 1e9;
    System.out.printf(Locale.ROOT, "RESULT index_build_s=%.3f index_build_us_per_vec=%.3f%n", idxS, idxS * 1e6 / n);
    long[] gc1 = Util.gc();
    System.out.printf(Locale.ROOT, "RESULT index_gc_ms=%d index_gc_count=%d index_gc_share=%.4f%n", gc1[0] - gc0[0], gc1[1] - gc0[1], (gc1[0] - gc0[0]) / (idxS * 1000));
    System.out.println(Util.mem("after-index-build"));
    long heapAfter = Util.heapUsedAfterGc();
    System.out.printf(Locale.ROOT, "RESULT heap_live_before_index_MB=%d heap_live_after_index_MB=%d heap_live_delta_MB=%d%n", heapBefore >> 20, heapAfter >> 20, (heapAfter - heapBefore) >> 20);

    queryPass(db, nq, kth, "fresh");
    System.out.println(Util.mem("after-queries"));
    db.close();
    System.out.println(Util.mem("after-close"));
    long tot = Util.listFiles(new File(dir + "/d"));
    System.out.println("RESULT db_dir_bytes=" + tot);

    t0 = System.nanoTime();
    db = f.open();
    double reopenS = (System.nanoTime() - t0) / 1e9;
    System.out.printf(Locale.ROOT, "RESULT reopen_s=%.3f%n", reopenS);
    queryPass(db, nq, kth, "reopen");
    System.out.println(Util.mem("after-reopen-queries"));
    db.close();
    System.exit(0);
  }

  static void queryPass(Database db, int nq, double[] kth, String tag) {
    long[] gcq0 = Util.gc();
    long t0 = System.nanoTime();
    search(db, row(wq, 0), null);
    double firstMs = (System.nanoTime() - t0) / 1e6;
    System.out.printf(Locale.ROOT, "RESULT %s first_query_ms=%.3f%n", tag, firstMs);
    for (int i = 1; i < 50; i++) search(db, row(wq, i), null);
    long[] lat = new long[nq]; double sumR = 0, minR = 1, maxDErr = 0; int dead = 0, dup = 0, shortA = 0;
    for (int qi = 0; qi < nq; qi++) {
      float[] q = row(qs, qi); List<Double> ds = new ArrayList<>();
      long s = System.nanoTime();
      List<int[]> ids = search(db, q, ds);
      lat[qi] = System.nanoTime() - s;
      int hit = 0; Set<Integer> seen = new HashSet<>();
      for (int i = 0; i < ids.size(); i++) {
        int id = ids.get(i)[0];
        if (!seen.add(id)) dup++;
        if (id < 0 || id >= NTRAIN) { dead++; continue; }
        double t; try { t = dist(trainRow(id), 0, q, 0); } catch (Exception ex) { throw new RuntimeException(ex); }
        if (t <= kth[qi] * (1 + 1e-4) + 1e-6) hit++;
        double d = ds.get(i);
        double e1 = Math.abs(d - t) / Math.max(1e-9, Math.max(1, t)), e2 = Math.abs(d - Math.sqrt(Math.max(0, t))) / Math.max(1, Math.sqrt(Math.max(0, t)));
        maxDErr = Math.max(maxDErr, SIM.equals("EUCLIDEAN") ? Math.min(e1, e2) : e1);
      }
      if (ids.size() < K) shortA++;
      double r = (double) hit / K; sumR += r; minR = Math.min(minR, r);
    }
    long[] gcq1 = Util.gc();
    System.out.printf(Locale.ROOT, "RESULT %s query_pass_gc_ms=%d query_pass_gc_count=%d%n", tag, gcq1[0] - gcq0[0], gcq1[1] - gcq0[1]);
    long[] sorted = lat.clone(); Arrays.sort(sorted);
    double mean = Arrays.stream(lat).average().orElse(0) / 1e6;
    System.out.printf(Locale.ROOT, "RESULT %s q=%d p50_ms=%.4f p90_ms=%.4f p99_ms=%.4f max_ms=%.3f mean_ms=%.4f recall10_mean=%.5f recall10_min=%.2f dead=%d dup=%d short=%d maxDistErr=%.2e%n",
        tag, nq, Util.pct(sorted, 0.5), Util.pct(sorted, 0.9), Util.pct(sorted, 0.99), sorted[nq - 1] / 1e6, mean, sumR / nq, minR, dead, dup, shortA, maxDErr);
  }
}
