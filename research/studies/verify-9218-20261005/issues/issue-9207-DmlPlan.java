import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.DatabaseInternal;
import com.arcadedb.query.sql.executor.BasicCommandContext;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.query.sql.parser.Statement;
import com.arcadedb.query.sql.parser.UpdateStatement;

import java.io.File;
import java.util.*;

/**
 * An UPDATE by key builds its execution plan on every execution; a SELECT with the same WHERE takes its plan from
 * the plan cache. One database (Part: 200,000 documents, UNIQUE index on p_partkey, loaded in 10,000-document
 * transactions); per round, interleaved in a rotating order, N operations of each arm:
 *   update          begin(); UPDATE Part SET stock = stock - 1 WHERE p_partkey = :k; commit()
 *   update-plan     the same UPDATE's planning alone: UpdateStatement.createExecutionPlan(context), nothing executed
 *   select          SELECT p_retailprice, stock FROM Part WHERE p_partkey = :k (db.query: plan cache)
 *   select-nocache  the same parsed SELECT through Statement.execute(db, params, false): planned every time
 * Prints us per operation (median over rounds) and the paired per-round ratios.
 * usage: java DmlPlan DIR ROUNDS WARM N
 */
public class DmlPlan {
  static final int PARTS = 200_000;
  static final String UPDATE = "UPDATE Part SET stock = stock - 1 WHERE p_partkey = :k";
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
    final UpdateStatement update = (UpdateStatement) ((DatabaseInternal) db).getStatementCache().get(UPDATE);
    final Statement select = ((DatabaseInternal) db).getStatementCache().get(SELECT);
    System.out.printf("CONF java=%s engine=%s n=%d rounds=%d warm=%d%n", System.getProperty("java.version"),
        com.arcadedb.Constants.getVersion(), n, rounds, warm);
    final String[] arms = { "update", "update-plan", "select", "select-nocache" };
    final double[][] us = new double[arms.length][rounds];
    final Random rnd = new Random(11);
    long sink = 0;
    for (int r = 0; r < warm + rounds; r++)
      for (int j = 0; j < arms.length; j++) {
        final int x = (j + r) % arms.length;
        final long t0 = System.nanoTime();
        for (int i = 0; i < n; i++) {
          final Map<String, Object> p = Map.of("k", (long) rnd.nextInt(PARTS));
          switch (x) {
          case 0 -> {
            db.begin();
            db.command("sql", UPDATE, p).close();
            db.commit();
          }
          case 1 -> {
            final BasicCommandContext ctx = new BasicCommandContext();
            ctx.setDatabase(db);
            ctx.setInputParameters(p);
            sink += update.createExecutionPlan(ctx).hashCode();
          }
          case 2 -> {
            try (ResultSet rs = db.query("sql", SELECT, p)) {
              while (rs.hasNext())
                sink += rs.next().<Long>getProperty("stock");
            }
          }
          default -> {
            try (ResultSet rs = select.execute(db, p, false)) {
              while (rs.hasNext())
                sink += rs.next().<Long>getProperty("stock");
            }
          }
          }
        }
        if (r >= warm)
          us[x][r - warm] = (System.nanoTime() - t0) / 1e3 / n;
      }
    for (int x = 0; x < arms.length; x++)
      System.out.printf("RESULT %-14s %8.2f us per operation (median of %d rounds of %d; min %.2f max %.2f)%n", arms[x],
          med(us[x]), rounds, n, Arrays.stream(us[x]).min().orElse(0), Arrays.stream(us[x]).max().orElse(0));
    final int[][] pairs = { { 1, 0 }, { 3, 2 } };
    for (int[] q : pairs) {
      final double[] v = new double[rounds];
      for (int r = 0; r < rounds; r++)
        v[r] = us[q[0]][r] / us[q[1]][r];
      System.out.printf("RATIO %s / %s: median %.3f (min %.3f max %.3f)%n", arms[q[0]], arms[q[1]], med(v),
          Arrays.stream(v).min().orElse(0), Arrays.stream(v).max().orElse(0));
    }
    for (int x = 0; x < arms.length; x++) {
      StringBuilder sb = new StringBuilder("ROUNDS " + arms[x] + ":");
      for (int r = 0; r < rounds; r++)
        sb.append(String.format(" %.2f", us[x][r]));
      System.out.println(sb);
    }
    System.out.println("CHECK sink " + (sink != 0));
    db.close();
  }

  static double med(double[] v) {
    final double[] s = v.clone();
    Arrays.sort(s);
    return s.length % 2 == 1 ? s[s.length / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
  }
}
