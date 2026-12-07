import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Arrays;
import java.util.Random;

/**
 * An indexed openCypher range count, warmed up. 200,000 vertices V(a LONG, b LONG) with a NOTUNIQUE index on a; a is uniform
 * in [0, 200000), so "a < 1000" matches about 1,000 vertices. Every query runs 10 warm-up batches and 15 timed batches of 300
 * calls; the figure is the median time per call over the timed batches. count(*) and the top-10 by b aggregate or sort the
 * range; the plain row query, the equality count and the SQL range count are controls.
 *
 *   java -cp "lib/*" CypherRangeCount.java <dbDir>
 */
public class CypherRangeCount {
  static final int N = 200_000, CALLS = 300, WARM = 10, TIMED = 15;

  public static void main(final String[] args) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    final Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.a LONG");
    db.command("sql", "CREATE PROPERTY V.b LONG");
    db.command("sql", "CREATE INDEX ON V (a) NOTUNIQUE");
    final Random random = new Random(31);
    db.begin();
    for (int i = 0; i < N; i++) {
      db.newVertex("V").set("a", (long) random.nextInt(N), "b", (long) random.nextInt(1_000_000)).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();

    final String[][] queries = {
        { "cypher-range-count", "opencypher", "MATCH (v:V) WHERE v.a < 1000 RETURN count(*) AS c" },
        { "cypher-range-top10", "opencypher", "MATCH (v:V) WHERE v.a < 1000 RETURN v.b AS c ORDER BY c LIMIT 10" },
        { "cypher-range-rows", "opencypher", "MATCH (v:V) WHERE v.a < 1000 RETURN v.a AS c" },
        { "cypher-equality-count", "opencypher", "MATCH (v:V) WHERE v.a = 777 RETURN count(*) AS c" },
        { "sql-range-count", "sql", "SELECT count(*) AS c FROM V WHERE a < 1000" } };
    for (final String[] q : queries) {
      try (final ResultSet rs = db.query(q[1], "EXPLAIN " + q[2])) {
        final Object plan = rs.next().getProperty("executionPlanAsString");
        System.out.println("PLAN " + q[0] + ": " + String.valueOf(plan).replace("\n", " | ").replaceAll("\\s+", " "));
      }
      final double[] us = new double[TIMED];
      long rows = 0, last = 0;
      for (int batch = 0; batch < WARM + TIMED; batch++) {
        final long start = System.nanoTime();
        for (int i = 0; i < CALLS; i++) {
          rows = 0;
          try (final ResultSet rs = db.query(q[1], q[2])) {
            while (rs.hasNext()) {
              final Result row = rs.next();
              final Number c = row.getProperty("c");
              last = c.longValue();
              rows++;
            }
          }
        }
        if (batch >= WARM)
          us[batch - WARM] = (System.nanoTime() - start) / 1e3 / CALLS;
      }
      Arrays.sort(us);
      System.out.printf("RESULT %s median %.2f us per call (min %.2f max %.2f) rows %d last %d%n", q[0], us[TIMED / 2], us[0], us[TIMED - 1], rows, last);
    }
    db.close();
  }
}
