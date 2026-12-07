import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Arrays;
import java.util.Map;
import java.util.Random;
import java.util.function.IntToLongFunction;

/**
 * Splits the two differences between SqlRangeSteady.java and CypherMinSteady.java: what ran before in the JVM, and how long the
 * query was warmed. Mode "alone": cypher-min-range is the first query. Mode "after-sql": first the queries SqlRangeSteady runs
 * before it (index API lookup, SQL min, max, ORDER BY LIMIT 1; 35 batches of 1,000 calls each). Then cypher-min-range runs 300
 * batches of 1,000 calls, and the median time per call is printed for three windows of batches: 20-34 (the one SqlRangeSteady
 * times), 100-129, and 270-299. Data as SqlRangeSteady.java.
 *
 *   java -cp "lib/*" CypherMinWindows.java <dbDir> alone|after-sql
 */
public class CypherMinWindows {
  static final int N = 200_000, CALLS = 1_000, BATCHES = 300;

  public static void main(final String[] args) {
    final String mode = args[1];
    if (!mode.equals("alone") && !mode.equals("after-sql"))
      throw new IllegalArgumentException("mode " + mode);
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", mode " + mode);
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

    if (mode.equals("after-sql")) {
      final com.arcadedb.index.TypeIndex index = (com.arcadedb.index.TypeIndex) db.getSchema().getType("V").getIndexesByProperties("a").iterator().next();
      before(i -> {
        final com.arcadedb.index.IndexCursor cursor = index.range(true, new Object[] { 100_000L }, false, null, false);
        cursor.next();
        final long key = (Long) cursor.getKeys()[0];
        cursor.close();
        return key;
      });
      for (final String text : new String[] { "SELECT min(a) AS c FROM V WHERE a > 100000", "SELECT max(a) AS c FROM V WHERE a < 100000",
          "SELECT a AS c FROM V WHERE a > 100000 ORDER BY a LIMIT 1" })
        before(i -> one(db.query("sql", text)));
    }

    final double[] us = new double[BATCHES];
    long sum = 0;
    for (int batch = 0; batch < BATCHES; batch++) {
      final long start = System.nanoTime();
      for (int i = 0; i < CALLS; i++)
        sum += one(db.query("opencypher", "MATCH (v:V) WHERE v.a > 100000 RETURN min(v.a) AS c"));
      us[batch] = (System.nanoTime() - start) / 1e3 / CALLS;
    }
    window(us, 20, 35);
    window(us, 100, 130);
    window(us, 270, 300);
    System.out.println("CHECKSUM " + sum);
    db.close();
  }

  static void window(final double[] us, final int from, final int to) {
    final double[] part = Arrays.copyOfRange(us, from, to);
    Arrays.sort(part);
    System.out.printf("RESULT window-%03d median %.3f us per call (min %.3f max %.3f)%n", from, part[part.length / 2], part[0], part[part.length - 1]);
  }

  static void before(final IntToLongFunction body) {
    long sum = 0;
    for (int i = 0; i < 35 * CALLS; i++)
      sum += body.applyAsLong(i);
    if (sum == 42)
      System.out.println("unlikely");
  }

  static long one(final ResultSet rs) {
    try (rs) {
      final Number c = rs.next().getProperty("c");
      return c.longValue();
    }
  }
}
