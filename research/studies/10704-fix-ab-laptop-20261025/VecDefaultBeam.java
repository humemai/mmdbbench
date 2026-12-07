// VecDefaultBeam DB [N=100000] [QUERIES=300]: LSM_VECTOR at defaults over the first N rows of SIFT (128-d, EUCLIDEAN; /data = ~/bench-data/dense1m), 300 sift_test queries, exact L2 top-10 as the truth.
// Prints, for a plain vectorNeighbors(idx, q, 10) and for the same query with a beam of 100, the p50 per query and recall@10. The first pass of each kind is a warm-up (the first default query builds the graph).
// Study 10704-fix-ab-laptop-20261025 (README.md). Timed figures: the "p50 X ms" of the two RESULT lines; recall is information (A and B differ by design).
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

public class VecDefaultBeam {
  static final int D = 128, K = 10;

  static float[][] npy(final String path, final int rows) throws IOException {
    try (RandomAccessFile f = new RandomAccessFile(path, "r")) {
      final byte[] head = new byte[10];
      f.readFully(head);
      final int hlen = (head[8] & 0xff) | ((head[9] & 0xff) << 8); // version 1.x: 2-byte little-endian header length, '<f4' C-order (checked on the file)
      f.seek(10 + hlen);
      final float[][] out = new float[rows][D];
      final byte[] buf = new byte[D * 4 * 1000];
      for (int r = 0; r < rows; ) {
        final int c = Math.min(1000, rows - r);
        f.readFully(buf, 0, c * D * 4);
        final ByteBuffer bb = ByteBuffer.wrap(buf, 0, c * D * 4).order(ByteOrder.LITTLE_ENDIAN);
        for (int i = 0; i < c; i++, r++)
          for (int d = 0; d < D; d++)
            out[r][d] = bb.getFloat();
      }
      return out;
    }
  }

  static int[][] truth(final float[][] base, final float[][] qs) {
    final int[][] t = new int[qs.length][];
    for (int q = 0; q < qs.length; q++) {
      final float[] best = new float[K];
      final int[] id = new int[K];
      Arrays.fill(best, Float.MAX_VALUE);
      for (int i = 0; i < base.length; i++) {
        float s = 0;
        final float[] b = base[i], x = qs[q];
        for (int d = 0; d < D; d++) { final float e = b[d] - x[d]; s += e * e; }
        if (s < best[K - 1]) {
          int p = K - 1;
          while (p > 0 && best[p - 1] > s) { best[p] = best[p - 1]; id[p] = id[p - 1]; p--; }
          best[p] = s; id[p] = i;
        }
      }
      t[q] = id;
    }
    return t;
  }

  static double[] pass(final Database db, final float[][] qs, final int[][] truth, final String sql) {
    final long[] ns = new long[qs.length];
    double hit = 0;
    for (int q = 0; q < qs.length; q++) {
      final long t0 = System.nanoTime();
      int found = 0;
      try (ResultSet rs = db.query("sql", sql, qs[q])) {
        while (rs.hasNext()) {
          final Result r = rs.next();
          final int id = ((Number) r.getProperty("id")).intValue();
          for (final int t : truth[q]) if (t == id) { found++; break; }
        }
      }
      ns[q] = System.nanoTime() - t0;
      hit += found / (double) K;
    }
    Arrays.sort(ns);
    return new double[] { ns[ns.length / 2] / 1e6, hit / qs.length };
  }

  public static void main(final String[] a) throws Exception {
    final int n = a.length > 1 ? Integer.parseInt(a[1]) : 100000, nq = a.length > 2 ? Integer.parseInt(a[2]) : 300;
    final float[][] base = npy("/data/sift_train.npy", n), qs = npy("/data/sift_test.npy", nq);
    final int[][] truth = truth(base, qs);
    final Database db = new DatabaseFactory(a[0]).create();
    try {
      db.command("sql", "CREATE VERTEX TYPE Doc");
      db.command("sql", "CREATE PROPERTY Doc.id INTEGER");
      db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
      db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {dimensions: " + D + ", similarity: 'EUCLIDEAN'}");
      for (int from = 0; from < n; from += 1000) {
        final int f = from;
        db.transaction(() -> { for (int i = f; i < Math.min(f + 1000, n); i++) db.newVertex("Doc").set("id", i).set("embedding", base[i]).save(); });
      }
      final String plain = "SELECT record.id AS id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10)))";
      final String beam = "SELECT record.id AS id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, 100)))";
      pass(db, qs, truth, plain);                                   // warm-up, builds the graph
      final double[] d = pass(db, qs, truth, plain);
      pass(db, qs, truth, beam);                                    // warm-up of the beam-100 path
      final double[] b = pass(db, qs, truth, beam);
      System.out.printf("RESULT engine %s, java %s, N=%d, queries=%d%n", com.arcadedb.Constants.getVersion(), System.getProperty("java.version"), n, nq);
      System.out.printf("RESULT default beam (no efSearch)     p50 %.3f ms  recall@10 %.4f%n", d[0], d[1]);
      System.out.printf("RESULT beam of 100 (efSearch 100)     p50 %.3f ms  recall@10 %.4f%n", b[0], b[1]);
    } finally {
      db.close();
    }
  }
}
