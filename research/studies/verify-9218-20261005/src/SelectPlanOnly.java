import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.DatabaseInternal;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.query.sql.parser.Statement;

import java.io.File;
import java.util.*;

/**
 * CONTROL for the DmlPlan verification of #9218 (not a filed repro): DmlPlan's two SELECT arms ALONE, without the UPDATE
 * arms in the same JVM. In DmlPlan the "select-nocache" arm (Statement.execute(db, params, false), planned every time)
 * read 15.2 us before the merge and 20.2 us after it on both JDKs; this asks whether that comes from the uncached SELECT
 * path itself or from sharing the JVM with the UPDATE arms (whose source SELECT the merge stopped planning). Same
 * database, same SELECT text, same parameters, same rounds as DmlPlan (copied from it; only the UPDATE arms removed).
 *   select          SELECT p_retailprice, stock FROM Part WHERE p_partkey = :k (db.query: plan cache)
 *   select-nocache  the same parsed SELECT through Statement.execute(db, params, false): planned every time
 * usage: java SelectPlanOnly DIR ROUNDS WARM N
 */
public class SelectPlanOnly {
  static final int PARTS = 200_000;
  static final String SELECT = "SELECT p_retailprice, stock FROM Part WHERE p_partkey = :k";

  public static void main(String[] a) throws Exception {
    final String dir = a[0];
    final int rounds = Integer.parseInt(a[1]), warm = Integer.parseInt(a[2]), n = Integer.parseInt(a[3]);
    if (new File(dir + "/dmlplan").exists())
      throw new IllegalStateException(dir + "/dmlplan exists: start from an empty directory");
    final Database db = new DatabaseFactory(dir + "/dmlplan").create();
    db.command("sql", "CREATE DOCUMENT TYPE Part");
    db.command("sql", "CREATE PROPERTY Part.p_partkey LONG");
    db.command("sql", "CREATE INDEX ON Part (p_partkey) UNIQUE");
    db.begin();
    for (int k = 0; k < PARTS; k++) {
      db.newDocument("Part").set("p_partkey", (long) k).set("p_retailprice", 900.0 + k % 1000).set("stock", 1_000_000L).save();
      if ((k + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final Statement select = ((DatabaseInternal) db).getStatementCache().get(SELECT);
    System.out.printf("CONF java=%s engine=%s n=%d rounds=%d warm=%d%n", System.getProperty("java.version"),
        com.arcadedb.Constants.getVersion(), n, rounds, warm);
    final String[] arms = { "select", "select-nocache" };
    final double[][] us = new double[arms.length][rounds];
    final Random rnd = new Random(11);
    long sink = 0;
    for (int r = 0; r < warm + rounds; r++)
      for (int j = 0; j < arms.length; j++) {
        final int x = (j + r) % arms.length;
        final long t0 = System.nanoTime();
        for (int i = 0; i < n; i++) {
          final Map<String, Object> p = Map.of("k", (long) rnd.nextInt(PARTS));
          if (x == 0) {
            try (ResultSet rs = db.query("sql", SELECT, p)) {
              while (rs.hasNext())
                sink += rs.next().<Long>getProperty("stock");
            }
          } else {
            try (ResultSet rs = select.execute(db, p, false)) {
              while (rs.hasNext())
                sink += rs.next().<Long>getProperty("stock");
            }
          }
        }
        if (r >= warm)
          us[x][r - warm] = (System.nanoTime() - t0) / 1e3 / n;
      }
    for (int x = 0; x < arms.length; x++)
      System.out.printf("RESULT %-14s %8.2f us per operation (median of %d rounds of %d; min %.2f max %.2f)%n", arms[x],
          med(us[x]), rounds, n, Arrays.stream(us[x]).min().orElse(0), Arrays.stream(us[x]).max().orElse(0));
    final double[] v = new double[rounds];
    for (int r = 0; r < rounds; r++)
      v[r] = us[1][r] / us[0][r];
    System.out.printf("RATIO %s / %s: median %.3f (min %.3f max %.3f)%n", arms[1], arms[0], med(v),
        Arrays.stream(v).min().orElse(0), Arrays.stream(v).max().orElse(0));
    System.out.println("CHECK sink " + (sink != 0));
    db.close();
  }

  static double med(double[] v) {
    final double[] s = v.clone();
    Arrays.sort(s);
    return s.length % 2 == 1 ? s[s.length / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
  }
}
