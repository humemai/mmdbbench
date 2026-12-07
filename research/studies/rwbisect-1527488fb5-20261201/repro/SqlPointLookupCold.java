import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Arrays;
import java.util.Map;
import java.util.Random;

/**
 * DRAFT, not posted. An indexed point lookup by a UNIQUE key, time per call by call window from the first call of the JVM: the
 * regression-watch figures were cold (270 timed calls after 30), while a warmed lookup (100,000-call passes) was flat.
 * Person(id INTEGER, UNIQUE index; name, age), N vertices. Each query runs alone in its JVM (ONLY), CALLS lookups of Random(7) ids, median
 * microseconds per call in the windows 1-30, 31-300, 301-3000 and 3001-CALLS; every lookup must return the row's name ("p" + id).
 *
 *   java -cp "lib/*" SqlPointLookupCold.java <dbDir on a real filesystem> [N=20000] [CALLS=50000] [ONLY=0..3]
 *   0 SQL :id parameter, 1 SQL embedded literal, 2 openCypher $id parameter (control), 3 openCypher embedded literal
 */
public class SqlPointLookupCold {
  static final String[] LABELS = { "sql :id parameter", "sql embedded literal", "cypher $id parameter", "cypher embedded literal" };
  static final int[] WINDOW_END = { 30, 300, 3000, Integer.MAX_VALUE };

  public static void main(final String[] args) {
    final int n = args.length > 1 ? Integer.parseInt(args[1]) : 20_000;
    final int calls = args.length > 2 ? Integer.parseInt(args[2]) : 50_000;
    final int only = args.length > 3 ? Integer.parseInt(args[3]) : 0;
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", calls=" + calls + ", query=" + LABELS[only]);
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    final Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE PROPERTY Person.id INTEGER");
    db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
    db.begin();
    for (int i = 0; i < n; i++) {
      db.newVertex("Person").set("id", i, "name", "p" + i, "age", i % 90).save();
      if ((i + 1) % 5_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final Random rnd = new Random(7);
    final double[] us = new double[calls];
    int wrong = 0;
    for (int i = 0; i < calls; i++) {
      final int id = rnd.nextInt(n);
      final long t0 = System.nanoTime();
      final Object name;
      try (final ResultSet rs = switch (only) {
        case 0 -> db.query("sql", "SELECT name, age FROM Person WHERE id = :id", Map.of("id", id));
        case 1 -> db.query("sql", "SELECT name, age FROM Person WHERE id = " + id);
        case 2 -> db.query("opencypher", "MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age", Map.of("id", id));
        default -> db.query("opencypher", "MATCH (p:Person) WHERE p.id = " + id + " RETURN p.name AS name, p.age AS age");
      }) {
        final Result r = rs.next();
        name = r.getProperty("name");
      }
      us[i] = (System.nanoTime() - t0) / 1e3;
      if (!("p" + id).equals(name))
        wrong++;
    }
    final StringBuilder sb = new StringBuilder();
    int from = 0;
    for (final int end : WINDOW_END) {
      final int to = Math.min(end, calls);
      if (to <= from)
        break;
      final double[] w = Arrays.copyOfRange(us, from, to);
      Arrays.sort(w);
      sb.append(String.format(" | calls %d-%d median %.2f us", from + 1, to, w[w.length / 2]));
      from = to;
    }
    System.out.printf("RESULT %-26s %s%s%n", LABELS[only], wrong == 0 ? "answers ok" : wrong + " WRONG", sb);
    db.close();
  }
}
