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
 * Sparse top-10 on the l3s tiny tier (BigANN base_small, SPLADE, first 1,000 dev queries), engine call as the lane's SQL
 * reaches it: LSMSparseVectorIndex.topK(q, w, 10, null). One JVM per measurement.
 *   java SparseDecodeAB build <dbPath> <dataDir> <nDocs>        build like the lane (500-doc commits, blocking compact())
 *   java SparseDecodeAB run   <dbPath> <dataDir> <warmPasses> <timedPasses> <maxPartitions|-> [jfr]
 * Output: RESULT lines with p50/p99/mean ms per query over the timed passes, and an id hash of the last pass.
 */
public class SparseDecodeAB {
  static final int K = 10, NQ = 1000;
  record Csr(long[] indptr, int[] idx, float[] val, int ncol) {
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
      return new Csr(indptr, idx, val, (int) ncol);
    }
  }
  static double pct(double[] s, double p) { return s[Math.min(s.length - 1, (int) (s.length * p))]; }

  public static void main(String[] a) throws Exception {
    final String mode = a[0], dbPath = a[1], data = a[2];
    if (mode.equals("build")) {
      final int nDocs = Integer.parseInt(a[3]);
      final Csr base = read(data + "/base_small.csr", nDocs);
      try (DatabaseFactory f = new DatabaseFactory(dbPath)) {
        if (f.exists()) f.open().drop();
        final Database db = f.create();
        db.command("sql", "CREATE DOCUMENT TYPE Doc");
        db.command("sql", "CREATE PROPERTY Doc.id LONG");
        db.command("sql", "CREATE PROPERTY Doc.tokens ARRAY_OF_INTEGERS");
        db.command("sql", "CREATE PROPERTY Doc.weights ARRAY_OF_FLOATS");
        db.command("sql", "CREATE INDEX ON Doc (tokens, weights) LSM_SPARSE_VECTOR METADATA {\"dimensions\": 30109" + System.getenv().getOrDefault("SPARSE_META", "") + "}");
        db.begin();
        for (int i = 0; i < nDocs; i++) {
          db.newDocument("Doc").set("id", (long) i, "tokens", base.rowIdx(i), "weights", base.rowVal(i)).save();
          if (i % 500 == 499) { db.commit(); db.begin(); }
        }
        db.commit();
        for (Index idx : db.getSchema().getIndexes()) if (idx instanceof LSMSparseVectorIndex s) s.compact();
        db.close();
      }
      System.out.println("RESULT built " + nDocs);
      return;
    }
    final int warm = Integer.parseInt(a[3]), timed = Integer.parseInt(a[4]);
    final Csr qs = read(data + "/queries.dev.csr", NQ);
    if (!a[5].equals("-")) GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue(Integer.parseInt(a[5]));
    try (DatabaseFactory f = new DatabaseFactory(dbPath)) {
      final Database db = f.open();
      LSMSparseVectorIndex idx0 = null;
      for (Index idx : db.getSchema().getIndexes()) if (idx instanceof LSMSparseVectorIndex s) { idx0 = s; break; }
      System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
          + " java " + System.getProperty("java.version") + " cpus " + Runtime.getRuntime().availableProcessors()
          + " maxPartitions " + GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.getValueAsInteger()
          + " minPostings " + GlobalConfiguration.SPARSE_VECTOR_SCORING_MIN_POSTINGS_FOR_PARTITIONING.getValueAsLong()
          + " decoderClassSource " + Class.forName("com.arcadedb.index.sparsevector.PaginatedSegmentDimCursor").getProtectionDomain().getCodeSource().getLocation());
      final int[][] qd = new int[NQ][]; final float[][] qw = new float[NQ][];
      for (int q = 0; q < NQ; q++) { qd[q] = qs.rowIdx(q); qw[q] = qs.rowVal(q); }
      final double[] lat = new double[NQ * timed];
      long hash = 1;
      for (int p = 0; p < warm + timed; p++) {
        long h = 1;
        for (int q = 0; q < NQ; q++) {
          final long t0 = System.nanoTime();
          final List<RidScore> r = idx0.topK(qd[q], qw[q], K, null);
          final long t1 = System.nanoTime();
          if (p >= warm) lat[(p - warm) * NQ + q] = (t1 - t0) / 1e6;
          for (RidScore s : r) h = h * 31 + s.rid().hashCode() * 17L + Float.floatToIntBits(s.score());
        }
        hash = h;
        if (p >= warm) {
          final double[] one = Arrays.copyOfRange(lat, (p - warm) * NQ, (p - warm + 1) * NQ);
          Arrays.sort(one);
          System.out.printf("PASS %d p50 %.4f p99 %.4f%n", p, pct(one, .5), pct(one, .99));
        }
      }
      final double[] all = lat.clone(); Arrays.sort(all);
      double sum = 0; for (double v : lat) sum += v;
      System.out.printf("RESULT p50_ms %.4f p99_ms %.4f mean_ms %.4f idhash %d%n", pct(all, .5), pct(all, .99), sum / lat.length, hash);
      db.close();
    }
  }
}
