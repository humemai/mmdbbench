import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** Minimal repro for the MinMaxSql "Cypher count WHERE a = 777" A/B signal: per-query cost of an index-answered count, Cypher vs SQL, many calls.
 *  V(a LONG, NOTUNIQUE index), N vertices; each query runs in batches of B calls, 5 warm-up batches then R timed batches; prints the median
 *  microseconds per call over the batches and the plan. Args: DB [N=1000000] [B=2000] [R=15]. */
public class CypherIndexedCount {
  public static void main(String[] args) {
    final int n = args.length > 1 ? Integer.parseInt(args[1]) : 1_000_000, b = args.length > 2 ? Integer.parseInt(args[2]) : 2000,
        r = args.length > 3 ? Integer.parseInt(args[3]) : 15;
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", n=" + n);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.a LONG");
    db.command("sql", "CREATE INDEX ON V (a) NOTUNIQUE");
    final Random rnd = new Random(31);
    db.begin();
    for (int i = 0; i < n; i++) {
      db.newVertex("V").set("a", (long) rnd.nextInt(1_000_000)).save();
      if ((i + 1) % 10_000 == 0) { db.commit(); db.begin(); }
    }
    db.commit();
    final String[][] qs = {
        { "cypher count a = 777", "opencypher", "MATCH (v:V) WHERE v.a = 777 RETURN count(*) AS c" },
        { "cypher count a = $p", "opencypher", "MATCH (v:V) WHERE v.a = $p RETURN count(*) AS c" },
        { "cypher rows a = 777", "opencypher", "MATCH (v:V) WHERE v.a = 777 RETURN v.a AS c" },
        { "cypher count a < 1000", "opencypher", "MATCH (v:V) WHERE v.a < 1000 RETURN count(*) AS c" },
        { "sql count a = 777", "sql", "SELECT count(*) AS c FROM V WHERE a = 777" } };
    for (String[] q : qs) {
      try (ResultSet rs = db.query(q[1], "EXPLAIN " + q[2])) {
        final Result x = rs.next();
        final Object p = x.getProperty("executionPlanAsString");
        System.out.println("plan " + q[0] + ": " + String.valueOf(p).replace("\n", " | ").replaceAll("\\s+", " "));
      }
      final double[] us = new double[r];
      Object v = null;
      for (int k = 0; k < 5 + r; k++) {
        final long t0 = System.nanoTime();
        for (int i = 0; i < b; i++)
          try (ResultSet rs = db.query(q[1], q[2], Map.of("p", 777L))) { v = rs.next().getProperty("c"); }
        if (k >= 5) us[k - 5] = (System.nanoTime() - t0) / 1e3 / b;
      }
      Arrays.sort(us);
      System.out.printf("RESULT %-24s median %8.2f us per call (min %.2f max %.2f) answer %s%n", q[0], us[r / 2], us[0], us[r - 1], v);
    }
    db.close();
  }
}
