import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Arrays;
import java.util.Map;
import java.util.Random;

/**
 * The sweep's short index queries (min/max with a range, ORDER BY LIMIT 1, point lookups), this time warmed up: the sweep
 * timed 15 calls after 5 (MinMaxSql) and 270 after 30 (point lookups). 200,000 vertices V(a LONG, NOTUNIQUE; id LONG,
 * UNIQUE). Every query runs 20,000 warm-up calls and 15 timed batches of 1,000 calls; median time per call over the batches.
 * The index API lookup is the control.
 *
 *   java -cp "lib/*" SqlRangeSteady.java <dbDir>
 */
public class SqlRangeSteady {
  static final int N = 200_000, CALLS = 1_000, WARM = 20, TIMED = 15;

  interface Body {
    long run(int i);
  }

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

    final com.arcadedb.index.TypeIndex index = (com.arcadedb.index.TypeIndex) db.getSchema().getType("V").getIndexesByProperties("a").iterator().next();
    time("api-first-key", i -> {
      final com.arcadedb.index.IndexCursor cursor = index.range(true, new Object[] { 100_000L }, false, null, false);
      cursor.next();
      final long key = (Long) cursor.getKeys()[0];
      cursor.close();
      return key;
    });
    query(db, "sql-min-range", "sql", "SELECT min(a) AS c FROM V WHERE a > 100000");
    query(db, "sql-max-range", "sql", "SELECT max(a) AS c FROM V WHERE a < 100000");
    query(db, "sql-orderby-limit", "sql", "SELECT a AS c FROM V WHERE a > 100000 ORDER BY a LIMIT 1");
    query(db, "cypher-min-range", "opencypher", "MATCH (v:V) WHERE v.a > 100000 RETURN min(v.a) AS c");
    query(db, "cypher-min", "opencypher", "MATCH (v:V) RETURN min(v.a) AS c");
    time("sql-lookup-param", i -> one(db.query("sql", "SELECT id AS c FROM V WHERE id = :id", Map.of("id", (long) (i % N)))));
    time("sql-lookup-literal", i -> one(db.query("sql", "SELECT id AS c FROM V WHERE id = " + (i % N))));
    db.close();
  }

  static void query(final Database db, final String name, final String language, final String text) {
    time(name, i -> one(db.query(language, text)));
  }

  static long one(final ResultSet rs) {
    try (rs) {
      final Result row = rs.next();
      final Number c = row.getProperty("c");
      return c.longValue();
    }
  }

  static void time(final String name, final Body body) {
    final double[] us = new double[TIMED];
    long sum = 0;
    int i = 0;
    for (int batch = 0; batch < WARM + TIMED; batch++) {
      final long start = System.nanoTime();
      for (int k = 0; k < CALLS; k++)
        sum += body.run(i++);
      if (batch >= WARM)
        us[batch - WARM] = (System.nanoTime() - start) / 1e3 / CALLS;
    }
    Arrays.sort(us);
    System.out.printf("RESULT %s median %.3f us per call (min %.3f max %.3f) checksum %d%n", name, us[TIMED / 2], us[0], us[TIMED - 1], sum);
  }
}
