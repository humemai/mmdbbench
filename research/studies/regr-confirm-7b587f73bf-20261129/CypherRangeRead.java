import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Arrays;
import java.util.Random;

public class CypherRangeRead {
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

    // about 1,000 of the 200,000 vertices match a < 1000
    final String[][] queries = {
        { "cypher-count", "opencypher", "MATCH (v:V) WHERE v.a < 1000 RETURN count(*) AS c" },
        { "cypher-sum", "opencypher", "MATCH (v:V) WHERE v.a < 1000 RETURN sum(v.b) AS c" },
        { "cypher-rows", "opencypher", "MATCH (v:V) WHERE v.a < 1000 RETURN v.a AS c" },
        { "sql-count", "sql", "SELECT count(*) AS c FROM V WHERE a < 1000" } };
    for (final String[] q : queries) {
      final double[] us = new double[TIMED];
      long rows = 0, last = 0;
      for (int batch = 0; batch < WARM + TIMED; batch++) {
        final long start = System.nanoTime();
        for (int i = 0; i < CALLS; i++) {
          rows = 0;
          try (final ResultSet rs = db.query(q[1], q[2])) {
            while (rs.hasNext()) {
              final Number c = rs.next().getProperty("c");
              last = c.longValue();
              rows++;
            }
          }
        }
        if (batch >= WARM)
          us[batch - WARM] = (System.nanoTime() - start) / 1e3 / CALLS;
      }
      Arrays.sort(us);
      System.out.printf("RESULT %s median %.2f us per query, rows %d, last value %d%n", q[0], us[TIMED / 2], rows, last);
    }
    db.close();
  }
}
