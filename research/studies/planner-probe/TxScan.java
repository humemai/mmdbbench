import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Does a filtered scan run in parallel inside a transaction? The same count over an unindexed property, in SQL and
 * in openCypher: outside any transaction; inside db.begin() with nothing written; inside db.begin() after writing one
 * matching record (the count must include it); inside begin(REPEATABLE_READ) with nothing written. Each transaction
 * is rolled back. N vertices, grp uniform in [0, 100).
 *
 *   java TxScan <dbDir> <n>
 */
public class TxScan {
  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n + ", cpus " + Runtime.getRuntime().availableProcessors());
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE E");
    db.command("sql", "CREATE PROPERTY E.grp INTEGER");
    final Random rnd = new Random(7);
    long want = 0;
    db.begin();
    for (int i = 0; i < n; i++) {
      final int g = rnd.nextInt(100);
      if (g == 5)
        want++;
      db.newVertex("E").set("grp", g).save();
      if ((i + 1) % 20_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final String[][] qs = { { "sql", "SELECT count(*) AS n FROM E WHERE grp = 5" },
        { "opencypher", "MATCH (e:E) WHERE e.grp = 5 RETURN count(*) AS n" } };
    // modes: 0 no transaction; 1 inside begin(), nothing written; 2 inside begin() after writing one matching record
    // (the count must include it); 3 inside begin(REPEATABLE_READ), nothing written
    final String[] modeName = { "no transaction", "begin(), idle", "begin(), wrote 1", "REPEATABLE_READ, idle" };
    for (String[] q : qs)
      for (int mode = 0; mode < 4; mode++) {
        final double[] ms = new double[7];
        long got = -1;
        final long expect = mode == 2 ? want + 1 : want;
        for (int it = -2; it < 7; it++) {
          if (mode == 1 || mode == 2)
            db.begin();
          else if (mode == 3)
            db.begin(Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ);
          if (mode == 2)
            db.newVertex("E").set("grp", 5).save();
          final long t0 = System.nanoTime();
          try (ResultSet rs = db.query(q[0], q[1])) {
            got = ((Number) rs.next().getProperty("n")).longValue();
          }
          if (it >= 0)
            ms[it] = (System.nanoTime() - t0) / 1e6;
          if (mode != 0)
            db.rollback();
        }
        Arrays.sort(ms);
        System.out.printf("%nRESULT %-10s %-22s p50 %8.2f ms  %s%n", q[0], modeName[mode], ms[3],
            got == expect ? "answer ok" : "WRONG " + got + " expected " + expect);
      }
    db.close();
  }
}
