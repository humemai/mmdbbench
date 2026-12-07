// REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. WatchProbe's vector mode (same data, same SQL) with a long search warm-up.
//   java WarmVectorProbe <dbDir> <n> <warm searches> <measured searches> [flat]
// "flat" adds "addHierarchy": false to the index metadata (26.11.1's default; main's default is true since #12616).
// early = p50 of 300 searches after 50 (the sweep's window); warm = p50 of the measured searches after <warm> more.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.Arrays;
import java.util.Random;

public class WarmVectorProbe {
  static double p50(final double[] v) { final double[] s = v.clone(); Arrays.sort(s); return s[s.length / 2]; }

  public static void main(final String[] a) {
    final int n = Integer.parseInt(a[1]), warm = Integer.parseInt(a[2]), measured = Integer.parseInt(a[3]);
    final boolean flat = a.length > 4 && a[4].equals("flat");
    System.out.println("# engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", warm " + warm + ", measured " + measured + ", flat " + flat);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    final Random rng = new Random(42);
    final int DIM = 64;
    db.command("sql", "CREATE DOCUMENT TYPE VV"); db.command("sql", "CREATE PROPERTY VV.id INTEGER"); db.command("sql", "CREATE PROPERTY VV.vec ARRAY_OF_FLOATS");
    for (int s = 0; s < n; s += 5000) {
      db.begin();
      for (int j = s; j < Math.min(n, s + 5000); j++) { final float[] v = new float[DIM]; for (int d = 0; d < DIM; d++) v[d] = rng.nextFloat(); db.newDocument("VV").set("id", j, "vec", v).save(); }
      db.commit();
    }
    final long t0 = System.nanoTime();
    db.command("sql", "CREATE INDEX ON VV (vec) LSM_VECTOR METADATA {\"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\"" + (flat ? ", \"addHierarchy\": false" : "") + "}");
    System.out.printf("RESULT vector index build %.3f ms%n", (System.nanoTime() - t0) / 1e6);
    final int NQ = 300; final float[][] qs = new float[NQ][DIM]; for (final float[] q : qs) for (int d = 0; d < DIM; d++) q[d] = rng.nextFloat();
    final String sql = "SELECT vector.neighbors('VV[vec]', ?, 10) AS r";
    boolean ok = true;
    for (int w = 0; w < 50; w++) ok &= search(db, sql, qs[w]);
    final double[] early = new double[NQ];
    for (int i = 0; i < NQ; i++) { final long s0 = System.nanoTime(); ok &= search(db, sql, qs[i]); early[i] = (System.nanoTime() - s0) / 1e6; }
    System.out.printf("RESULT vector search early p50 %.3f ms%n", p50(early));
    for (int w = 0; w < warm; w++) ok &= search(db, sql, qs[w % NQ]);
    final double[] t = new double[measured];
    for (int i = 0; i < measured; i++) { final long s0 = System.nanoTime(); ok &= search(db, sql, qs[i % NQ]); t[i] = (System.nanoTime() - s0) / 1e6; }
    System.out.printf("RESULT vector search warm p50 %.4f ms%n", p50(t));
    System.out.println(ok ? "CHECK ok vector search returns a result" : "CHECK BAD vector search returns a result");
    db.close();
    System.exit(0);
  }

  static boolean search(final Database db, final String sql, final float[] q) {
    final ResultSet rs = db.query("sql", sql, (Object) q);
    final boolean ok = rs.hasNext() && rs.next().getProperty("r") != null;
    rs.close();
    return ok;
  }
}
