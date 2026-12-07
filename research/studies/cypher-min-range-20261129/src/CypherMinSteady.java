import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import com.sun.management.ThreadMXBean;

import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Random;

/**
 * Warmed openCypher min/max with a range predicate, measured first in its JVM. Data as SqlRangeSteady.java (200,000 vertices
 * V(a LONG, NOTUNIQUE; id LONG, UNIQUE), seed 31). Every query runs 100,000 warm-up calls and 30 timed batches of 1,000
 * calls; the figure is the median time per call over the batches. "alloc-" lines are the median bytes the calling thread
 * allocated per call over the same batches.
 *
 *   java -cp "lib/*" CypherMinSteady.java <dbDir>
 */
public class CypherMinSteady {
  static final int N = 200_000, CALLS = 1_000, WARM = 100, TIMED = 30;

  public static void main(final String[] args) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    final Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.a LONG (mandatory true, notnull true)");
    db.command("sql", "CREATE PROPERTY V.id LONG");
    db.command("sql", "CREATE INDEX ON V (a) NOTUNIQUE");
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    final Random random = new Random(31);
    db.begin();
    for (int i = 0; i < N; i++) {
      db.newVertex("V").set("a", (long) random.nextInt(N), "id", (long) i).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();

    final String[][] queries = {
        { "cypher-min-range", "opencypher", "MATCH (v:V) WHERE v.a > 100000 RETURN min(v.a) AS c" },
        { "cypher-max-range", "opencypher", "MATCH (v:V) WHERE v.a < 100000 RETURN max(v.a) AS c" },
        { "cypher-min", "opencypher", "MATCH (v:V) RETURN min(v.a) AS c" },
        { "sql-min-range", "sql", "SELECT min(a) AS c FROM V WHERE a > 100000" } };
    final ThreadMXBean threads = (ThreadMXBean) ManagementFactory.getThreadMXBean();
    for (final String[] q : queries) {
      try (final ResultSet rs = db.query(q[1], "EXPLAIN " + q[2])) {
        final Object plan = rs.next().getProperty("executionPlanAsString");
        System.out.println("PLAN " + q[0] + ": " + String.valueOf(plan).replace("\n", " | ").replaceAll("\\s+", " "));
      }
      final double[] us = new double[TIMED];
      final double[] bytes = new double[TIMED];
      long answer = 0;
      for (int batch = 0; batch < WARM + TIMED; batch++) {
        final long allocated = threads.getCurrentThreadAllocatedBytes();
        final long start = System.nanoTime();
        for (int i = 0; i < CALLS; i++)
          try (final ResultSet rs = db.query(q[1], q[2])) {
            final Number c = rs.next().getProperty("c");
            answer = c.longValue();
          }
        if (batch >= WARM) {
          us[batch - WARM] = (System.nanoTime() - start) / 1e3 / CALLS;
          bytes[batch - WARM] = (threads.getCurrentThreadAllocatedBytes() - allocated) / (double) CALLS;
        }
      }
      Arrays.sort(us);
      Arrays.sort(bytes);
      System.out.printf("RESULT %s median %.3f us per call (min %.3f max %.3f) answer %d%n", q[0], us[TIMED / 2], us[0], us[TIMED - 1], answer);
      System.out.printf("RESULT alloc-%s median %.1f bytes per call (min %.1f max %.1f)%n", q[0], bytes[TIMED / 2], bytes[0], bytes[TIMED - 1]);
    }
    db.close();
  }
}
