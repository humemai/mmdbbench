import java.io.*;
import java.util.*;
import java.util.stream.*;

/** Oracle SIM N NQ OUT: exact brute-force top-10 of the first NQ SIFT test queries over the first N SIFT train vectors (EUCLIDEAN squared L2, COSINE 1-cos). */
public class Oracle {
  public static void main(String[] a) throws Exception {
    final String sim = a[0]; final int n = Integer.parseInt(a[1]), nq = Integer.parseInt(a[2]); final String out = a[3];
    final int D = Util.DIM;
    final float[] data = Util.loadRows("/data/sift_train.npy", 0, n), qs = Util.loadRows("/data/sift_test.npy", 0, nq);
    final boolean cos = sim.equals("COSINE");
    final float[] norm = new float[n];
    for (int i = 0; i < n; i++) { double s = 0; for (int j = 0; j < D; j++) s += (double) data[i * D + j] * data[i * D + j]; norm[i] = (float) Math.sqrt(s); }
    final String[] lines = new String[nq];
    IntStream.range(0, nq).parallel().forEach(qi -> {
      final int SH = 60;
      float qn = 0; for (int j = 0; j < D; j++) qn += qs[qi * D + j] * qs[qi * D + j]; qn = (float) Math.sqrt(qn);
      // keep a shortlist of SH by float distance, then recompute exactly in double
      final float[] bd = new float[SH]; final int[] bi = new int[SH]; Arrays.fill(bd, Float.MAX_VALUE); Arrays.fill(bi, -1);
      float worst = Float.MAX_VALUE; int worstAt = 0;
      for (int i = 0; i < n; i++) {
        float dot = 0, sq = 0;
        final int o = i * D, qo = qi * D;
        if (cos) { for (int j = 0; j < D; j++) dot += data[o + j] * qs[qo + j]; }
        else { for (int j = 0; j < D; j++) { float d = data[o + j] - qs[qo + j]; sq += d * d; } }
        final float dist = cos ? 1f - dot / (norm[i] * qn) : sq;
        if (dist < worst) {
          bd[worstAt] = dist; bi[worstAt] = i;
          worst = bd[0]; worstAt = 0;
          for (int k = 1; k < SH; k++) if (bd[k] > worst) { worst = bd[k]; worstAt = k; }
        }
      }
      double[][] ex = new double[SH][];
      for (int k = 0; k < SH; k++) {
        int i = bi[k]; double dist;
        if (cos) { double dot = 0, na = 0, nb = 0; for (int j = 0; j < D; j++) { double x = data[i * D + j], y = qs[qi * D + j]; dot += x * y; na += x * x; nb += y * y; } dist = 1 - dot / Math.sqrt(na * nb); }
        else { double s = 0; for (int j = 0; j < D; j++) { double d = (double) data[i * D + j] - qs[qi * D + j]; s += d * d; } dist = s; }
        ex[k] = new double[] { i, dist };
      }
      Arrays.sort(ex, (x, y) -> Double.compare(x[1], y[1]));
      StringBuilder sb = new StringBuilder().append(qi).append('\t').append(String.format(Locale.ROOT, "%.10g", ex[9][1]));
      for (int k = 0; k < 10; k++) sb.append('\t').append((int) ex[k][0]);
      lines[qi] = sb.toString();
    });
    try (PrintWriter w = new PrintWriter(out)) { for (String l : lines) w.println(l); }
    System.out.println("oracle " + sim + " n=" + n + " nq=" + nq + " written " + out);
  }
}
