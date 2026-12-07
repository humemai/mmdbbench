import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.QueryStats;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Arrays;
import java.util.Map;
import java.util.SplittableRandom;

/**
 * Every SQL query served by an index records index statistics through QueryStats, and QueryStats.get(db) returns a new,
 * empty instance on every call. This prints that directly (two calls, the same instance or not; how many entries the
 * statistics hold after the measured queries), then times a SQL point lookup by a UNIQUE key and a SQL lookup of a 100-key
 * range, three rounds after a warm-up round.
 * <p>
 * args: dbPath [records=200000] [queries=200000]
 * -Djfr=file.jfr records the measured rounds with the JDK's "profile" settings, CPU sampled every millisecond.
 */
public class SqlIndexStats {
  public static void main(String[] args) throws Exception {
    final int records = args.length > 1 ? Integer.parseInt(args[1]) : 200_000;
    final int queries = args.length > 2 ? Integer.parseInt(args[2]) : 200_000;
    System.out.printf("engine %s, java %s, %d cores%n", com.arcadedb.Constants.getVersion(), System.getProperty("java.version"),
        Runtime.getRuntime().availableProcessors());

    try (DatabaseFactory factory = new DatabaseFactory(args[0])) {
      if (factory.exists())
        factory.open().drop();
      final Database db = factory.create();
      db.command("sql", "CREATE DOCUMENT TYPE Item");
      db.command("sql", "CREATE PROPERTY Item.k LONG");
      db.command("sql", "CREATE INDEX ON Item (k) UNIQUE");
      db.begin();
      for (int i = 0; i < records; i++) {
        db.newDocument("Item").set("k", (long) i).set("qty", 1).set("price", 9.99).save();
        if ((i + 1) % 10_000 == 0) {
          db.commit();
          db.begin();
        }
      }
      db.commit();

      System.out.printf("QueryStats.get(db) == QueryStats.get(db): %s%n", QueryStats.get(db) == QueryStats.get(db));

      final String point = "SELECT k, qty, price FROM Item WHERE k = :k";
      final String range = "SELECT k, qty FROM Item WHERE k >= :a AND k < :b";
      final int rounds = 4; // round 0 is the warm-up
      final double[][] us = new double[2][rounds];
      jdk.jfr.Recording recording = null;
      for (int round = 0; round < rounds; round++) {
        if (round == 1 && System.getProperty("jfr") != null) {
          recording = new jdk.jfr.Recording(jdk.jfr.Configuration.getConfiguration("profile"));
          recording.enable("jdk.ExecutionSample").withPeriod(java.time.Duration.ofMillis(1));
          recording.start();
        }
        final SplittableRandom random = new SplittableRandom(round);
        long start = System.nanoTime();
        long rows = 0;
        for (int q = 0; q < queries; q++)
          rows += drain(db.query("sql", point, Map.of("k", random.nextLong(records))));
        us[0][round] = (System.nanoTime() - start) / 1e3 / queries;
        if (rows != queries)
          throw new IllegalStateException("point lookups returned " + rows + " rows for " + queries + " queries");

        start = System.nanoTime();
        rows = 0;
        final int rangeQueries = queries / 20;
        for (int q = 0; q < rangeQueries; q++) {
          final long a = random.nextLong(records - 100);
          rows += drain(db.query("sql", range, Map.of("a", a, "b", a + 100)));
        }
        us[1][round] = (System.nanoTime() - start) / 1e3 / rangeQueries;
        if (rows != 100L * rangeQueries)
          throw new IllegalStateException("range lookups returned " + rows + " rows");
      }
      if (recording != null) {
        recording.stop();
        recording.dump(java.nio.file.Path.of(System.getProperty("jfr")));
      }
      System.out.printf("entries in QueryStats.get(db).stats after %d indexed queries: %d%n", rounds * (queries + queries / 20),
          QueryStats.get(db).stats.size());
      final String[] names = { "point lookup by key", "100-key range" };
      for (int i = 0; i < 2; i++) {
        final double[] measured = Arrays.copyOfRange(us[i], 1, rounds);
        Arrays.sort(measured);
        System.out.printf("%-20s median %.2f us per query (rounds %s)%n", names[i], measured[1],
            Arrays.toString(Arrays.stream(us[i]).map(v -> Math.round(v * 100) / 100.0).toArray()));
      }
      db.drop();
    }
  }

  static long drain(final ResultSet rs) {
    long n = 0;
    while (rs.hasNext()) {
      rs.next().toMap();
      n++;
    }
    rs.close();
    return n;
  }
}
