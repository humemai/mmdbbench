import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.*;
import java.lang.management.ManagementFactory;
import java.util.*;

/**
 * The graph lane's five openCypher analytics queries (graph_common.OLAP_QUERIES, verbatim) on a synthetic social graph:
 * N Person vertices (id LONG UNIQUE, city STRING of 100, age LONG), D random outgoing KNOWS edges each. Each query: WARM
 * untimed runs, RUNS timed; p50, process CPU over wall ("cores"), and a checksum of every numeric value returned.
 *
 *   java GraphOlap <dbDir> <n> <d>
 */
public class GraphOlap {
  static final int WARM = Integer.getInteger("warm", 1), RUNS = Integer.getInteger("runs", 3);
  static final String[][] Q = {
      { "top_degree", "MATCH (p:Person)-[:KNOWS]->(:Person) RETURN p.id AS id, count(*) AS d ORDER BY d DESC, id ASC LIMIT 10" },
      { "same_city_edges", "MATCH (a:Person)-[:KNOWS]->(b:Person) WHERE a.city = b.city RETURN a.city AS c, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10" },
      { "friend_age_by_city", "MATCH (p:Person)-[:KNOWS]->(f:Person) RETURN p.city AS c, avg(f.age) AS a, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10" },
      { "degree_dist", "MATCH (p:Person)-[:KNOWS]->(f:Person) WITH p, count(f) AS d RETURN d AS deg, count(*) AS n ORDER BY deg" },
      { "triangles", "MATCH (a:Person)-[:KNOWS]->(b:Person)-[:KNOWS]->(c:Person)-[:KNOWS]->(a) WHERE a.id < b.id AND a.id < c.id RETURN count(*) AS n" } };

  // The same questions in SQL, over the edge type (-Dsql=true): same answers, other planner
  static final String[][] SQLQ = {
      { "top_degree", "SELECT @out.id AS id, count(*) AS d FROM KNOWS GROUP BY @out.id ORDER BY d DESC, id ASC LIMIT 10" },
      { "same_city_edges", "SELECT @out.city AS c, count(*) AS n FROM KNOWS WHERE @out.city = @in.city GROUP BY @out.city ORDER BY n DESC, c ASC LIMIT 10" },
      { "friend_age_by_city", "SELECT @out.city AS c, avg(@in.age) AS a, count(*) AS n FROM KNOWS GROUP BY @out.city ORDER BY n DESC, c ASC LIMIT 10" },
      { "degree_dist", "SELECT d AS deg, count(*) AS n FROM (SELECT @out.id AS p, count(*) AS d FROM KNOWS GROUP BY @out.id) GROUP BY d ORDER BY deg" } };

  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]), d = Integer.parseInt(args[2]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", cpus " + Runtime.getRuntime().availableProcessors() + ", n=" + n + ", out-degree " + d);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    for (String ddl : new String[] { "CREATE VERTEX TYPE Person", "CREATE PROPERTY Person.id LONG", "CREATE PROPERTY Person.city STRING",
        "CREATE PROPERTY Person.age LONG", "CREATE INDEX ON Person (id) UNIQUE", "CREATE EDGE TYPE KNOWS" })
      db.command("sql", ddl);
    final Random r = new Random(79);
    final RID[] rids = new RID[n];
    final long t0 = System.nanoTime();
    db.begin();
    for (int i = 0; i < n; i++) {
      final MutableVertex v = db.newVertex("Person").set("id", (long) i, "city", "c" + r.nextInt(100), "age", (long) (18 + r.nextInt(60)));
      v.save();
      rids[i] = v.getIdentity();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.begin();
    int e = 0;
    for (int i = 0; i < n; i++)
      for (int k = 0; k < d; k++) {
        rids[i].asVertex().newEdge("KNOWS", rids[r.nextInt(n)]);
        if (++e % 10_000 == 0) {
          db.commit();
          db.begin();
        }
      }
    db.commit();
    System.out.printf("%nRESULT loaded in %.1f s%n", (System.nanoTime() - t0) / 1e9);
    if (Boolean.getBoolean("gav")) {
      // the lane's view (l2_graph.py): Person and KNOWS, with the properties the queries read
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (Person) EDGE TYPES (KNOWS) PROPERTIES (id, age, city) UPDATE MODE OFF");
      final long g0 = System.nanoTime();
      String status = "";
      while ((System.nanoTime() - g0) < 600_000_000_000L) {
        try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) {
          status = rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none";
        }
        if (status.equals("READY"))
          break;
        try {
          Thread.sleep(200);
        } catch (InterruptedException ie) {
          break;
        }
      }
      System.out.printf("%nRESULT graph analytical view %s in %.1f s%n", status, (System.nanoTime() - g0) / 1e9);
    }
    final var mx = (com.sun.management.OperatingSystemMXBean) ManagementFactory.getOperatingSystemMXBean();
    final String only = System.getProperty("only");
    final boolean sql = Boolean.getBoolean("sql");
    for (String[] q : sql ? SQLQ : Q) {
      if (only != null && !only.contains(q[0]))
        continue;
      double sum = 0;
      for (int i = 0; i < WARM; i++)
        sum = run(db, q[1]);
      final double[] ms = new double[RUNS];
      final long c0 = mx.getProcessCpuTime(), w0 = System.nanoTime();
      for (int i = 0; i < RUNS; i++) {
        final long s = System.nanoTime();
        sum = run(db, q[1]);
        ms[i] = (System.nanoTime() - s) / 1e6;
      }
      final double cores = (mx.getProcessCpuTime() - c0) / (double) (System.nanoTime() - w0);
      Arrays.sort(ms);
      System.out.printf("%nRESULT %-19s p50 %9.1f ms  %4.1f cores  checksum %.4f%n", q[0], ms[RUNS / 2], cores, sum);
    }
    db.close();
  }

  static double run(Database db, String q) {
    double s = 0;
    try (ResultSet rs = db.query(q.startsWith("SELECT") ? "sql" : "opencypher", q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        for (String p : r.getPropertyNames())
          if (r.getProperty(p) instanceof Number num)
            s += num.doubleValue();
      }
    }
    return s;
  }
}
