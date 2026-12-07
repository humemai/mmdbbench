import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Random;

/**
 * Is a MATCH ... WHERE predicate evaluated once per row? A predicate that draws rand() keeps a row with probability 0.5
 * when it is evaluated once and 0.25 when it is evaluated twice.
 *
 *   java WhereTwice <dbDir>
 *
 * 1,000 vertices, 10,000 random edges (seed 3). Each query runs 20 times; the kept fraction is reported with the plan.
 */
public class WhereTwice {
  public static void main(final String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE P");
    db.command("sql", "CREATE EDGE TYPE K");
    db.begin();
    final RID[] v = new RID[1000];
    for (int i = 0; i < v.length; i++) {
      final MutableVertex mv = db.newVertex("P").set("id", (long) i);
      mv.save();
      v[i] = mv.getIdentity();
    }
    final Random r = new Random(3);
    for (int i = 0; i < 10_000; i++)
      v[r.nextInt(1000)].asVertex().newEdge("K", v[r.nextInt(1000)]);
    db.commit();

    final String all = "MATCH (a:P)-[:K]->(b:P) RETURN count(*) AS n";
    final String[] qs = { "MATCH (a:P)-[:K]->(b:P) WHERE rand() < 0.5 RETURN count(*) AS n",
        "MATCH (a:P)-[:K]->(b:P) WHERE b.id >= 0 AND rand() < 0.5 RETURN count(*) AS n",
        "MATCH (a:P)-[:K]->(b:P) WITH a, b WHERE rand() < 0.5 RETURN count(*) AS n" };
    final long total = count(db, all);
    System.out.println("rows without the predicate: " + total);
    for (final String q : qs) {
      double sum = 0;
      for (int i = 0; i < 20; i++)
        sum += count(db, q) / (double) total;
      System.out.printf("kept fraction %.4f (mean of 20)  %s%n", sum / 20, q);
      try (ResultSet rs = db.query("opencypher", "EXPLAIN " + q)) {
        System.out.println(rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("(no plan)"));
      }
    }
    db.close();
  }

  static long count(final Database db, final String q) {
    try (ResultSet rs = db.query("opencypher", q)) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }
}
