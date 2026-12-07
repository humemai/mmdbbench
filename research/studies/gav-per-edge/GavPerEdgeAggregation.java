import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.database.RID;
import com.arcadedb.graph.Vertex;
import com.arcadedb.graph.olap.GraphAnalyticalView;
import com.arcadedb.graph.olap.GraphAnalyticalViewRegistry;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * How much of a Graph Analytical View's speed reaches a Cypher aggregation that needs one row per edge?
 *
 * Persons with a city and an age, KNOWS edges between them. Each Cypher query is timed before the view exists and
 * again once it is READY, same database, answers compared. Next to them, the same friend_age_by_city answer computed by a
 * plain loop over the view's public per-node API (getNeighborIds + getProperty): no columnar tricks, one call per
 * edge, so it is a floor for what the view already offers, not a proposal.
 *
 *   java -cp 'lib/*:cls' GavPerEdgeAggregation <dbPath> <persons> <reps>
 */
public class GavPerEdgeAggregation {
  static final String[][] Q = {
      { "top_degree", "MATCH (p:Person)-[:KNOWS]->(:Person) RETURN p.id AS id, count(*) AS d ORDER BY d DESC, id ASC LIMIT 10" },
      { "src_city_count", "MATCH (p:Person)-[:KNOWS]->(f:Person) RETURN p.city AS c, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10" },
      { "far_age_avg", "MATCH (p:Person)-[:KNOWS]->(f:Person) RETURN avg(f.age) AS a, count(*) AS n" },
      { "same_city_edges", "MATCH (a:Person)-[:KNOWS]->(b:Person) WHERE a.city = b.city RETURN a.city AS c, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10" },
      { "friend_age_by_city", "MATCH (p:Person)-[:KNOWS]->(f:Person) RETURN p.city AS c, avg(f.age) AS a, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10" } };

  public static void main(final String[] a) throws Exception {
    final int persons = Integer.parseInt(a[1]), reps = Integer.parseInt(a[2]);
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists())
        f.open().drop();
      try (Database db = f.create()) {
        load(db, persons);
        final Map<String, double[]> noView = new LinkedHashMap<>(), view = new LinkedHashMap<>();
        final Map<String, String> ansNo = new HashMap<>(), ansView = new HashMap<>();
        for (final String[] q : Q)
          noView.put(q[0], time(db, q[1], reps, ansNo, q[0]));

        final long t0 = System.nanoTime();
        db.command("sql", "CREATE GRAPH ANALYTICAL VIEW probe_gav VERTEX TYPES (Person) EDGE TYPES (KNOWS) "
            + "PROPERTIES (id, name, age, city) EDGE PROPERTIES (since) UPDATE MODE OFF");
        final GraphAnalyticalView gav = GraphAnalyticalViewRegistry.get(db, "probe_gav");
        while (!gav.isReady())
          Thread.sleep(20);
        System.out.printf("view READY in %.2f s%n", (System.nanoTime() - t0) / 1e9);
        for (final String[] q : Q)
          view.put(q[0], time(db, q[1], reps, ansView, q[0]));

        for (final String[] q : Q)
          System.out.printf("RESULT %-19s no view %8.1f ms   view %8.1f ms   gain %5.2fx   answers identical %s%n", q[0],
              noView.get(q[0])[0], view.get(q[0])[0], noView.get(q[0])[0] / view.get(q[0])[0], ansNo.get(q[0]).equals(ansView.get(q[0])));

        // The same friend_age_by_city answer from the view's own API, one getProperty call per edge.
        String loopAns = null;
        final double[] t = new double[reps + 1];
        for (int r = 0; r <= reps; r++) {
          final long s = System.nanoTime();
          loopAns = viaViewApi(db, gav);
          t[r] = (System.nanoTime() - s) / 1e6;
        }
        final double[] timed = Arrays.copyOfRange(t, 1, t.length);   // first run is the warm-up
        Arrays.sort(timed);
        System.out.printf("RESULT friend_age_by_city via the view's per-node API: %.1f ms (%.0fx under Cypher with the view)   answers identical %s%n",
            timed[reps / 2], view.get("friend_age_by_city")[0] / timed[reps / 2], loopAns.equals(ansView.get("friend_age_by_city")));
        System.out.println("PROFILE friend_age_by_city with the view:");
        try (ResultSet rs = db.query("opencypher", "PROFILE " + Q[4][1])) {
          while (rs.hasNext())
            rs.next();
          System.out.println(rs.getExecutionPlan().get().prettyPrint(0, 2));
        }
      }
      f.open().drop();
    }
  }

  static String viaViewApi(final Database db, final GraphAnalyticalView gav) {
    final Map<String, long[]> count = new HashMap<>();
    final Map<String, double[]> sum = new HashMap<>();
    final int upper = gav.getNodeIdUpperBound();
    for (int id = 0; id < upper; id++) {
      final RID rid = gav.getRID(id);
      if (rid == null || !db.getSchema().getTypeByBucketId(rid.getBucketId()).getName().equals("Person"))
        continue;
      final String city = (String) gav.getProperty(id, "city");
      for (final int nb : gav.getNeighborIds(id, Vertex.DIRECTION.OUT, "KNOWS")) {
        final Object age = gav.getProperty(nb, "age");
        count.computeIfAbsent(city, k -> new long[1])[0]++;
        if (age != null)
          sum.computeIfAbsent(city, k -> new double[2])[0] += ((Number) age).doubleValue();
        if (age != null)
          sum.get(city)[1]++;
      }
    }
    final List<String> cities = new ArrayList<>(count.keySet());
    cities.sort(Comparator.comparingLong((String c) -> -count.get(c)[0]).thenComparing(c -> c));
    final StringBuilder sb = new StringBuilder();
    for (final String c : cities.subList(0, Math.min(10, cities.size())))
      sb.append("c=").append(c).append(";a=").append(String.format("%.6f", sum.get(c)[0] / sum.get(c)[1]))
          .append(";n=").append(count.get(c)[0]).append(";|");
    return sb.toString();
  }

  static void load(final Database db, final int persons) {
    for (final String ddl : new String[] { "CREATE VERTEX TYPE Person", "CREATE PROPERTY Person.id LONG",
        "CREATE PROPERTY Person.name STRING", "CREATE PROPERTY Person.age INTEGER", "CREATE PROPERTY Person.city STRING",
        "CREATE INDEX ON Person (id) UNIQUE", "CREATE EDGE TYPE KNOWS", "CREATE PROPERTY KNOWS.since INTEGER" })
      db.command("sql", ddl);
    final Random rnd = new Random(20260708);
    final RID[] rids = new RID[persons];
    final long t0 = System.nanoTime();
    db.transaction(() -> {
      for (int i = 0; i < persons; i++) {
        final MutableVertex v = db.newVertex("Person").set("id", (long) i, "name", "person_" + i, "age", 18 + rnd.nextInt(73),
            "city", "city_" + rnd.nextInt(100));
        v.save();
        rids[i] = v.getIdentity();
      }
    });
    long edges = 0;
    for (int b = 0; b < persons; b += 2000) {
      final int from = b, to = Math.min(persons, b + 2000);
      final long[] n = { 0 };
      db.transaction(() -> {
        for (int s = from; s < to; s++) {
          final Vertex src = rids[s].asVertex();
          final int deg = 1 + rnd.nextInt(41);                // ~21 out-edges on average
          final Set<Integer> seen = new HashSet<>();
          for (int k = 0; k < deg; k++) {
            final int d = rnd.nextInt(persons);
            if (d != s && seen.add(d)) {
              src.newEdge("KNOWS", rids[d], "since", 1990 + rnd.nextInt(37));
              n[0]++;
            }
          }
        }
      });
      edges += n[0];
    }
    System.out.printf("%s, %,d persons, %,d KNOWS edges loaded in %.1f s%n",
        db.query("sql", "SELECT version() AS v").next().getProperty("v"), persons, edges, (System.nanoTime() - t0) / 1e9);
  }

  static double[] time(final Database db, final String q, final int reps, final Map<String, String> answers, final String name) {
    answer(db, q);                                                // warm-up run, not timed
    final double[] t = new double[reps];
    for (int r = 0; r < reps; r++) {
      final long s = System.nanoTime();
      answers.put(name, answer(db, q));
      t[r] = (System.nanoTime() - s) / 1e6;
    }
    Arrays.sort(t);
    return new double[] { t[reps / 2] };
  }

  static String answer(final Database db, final String q) {
    final StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.query("opencypher", q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        for (final String p : r.getPropertyNames()) {
          final Object v = r.getProperty(p);
          sb.append(p).append('=').append(v instanceof Double d ? String.format("%.6f", d) : v).append(';');
        }
        sb.append('|');
      }
    }
    return sb.toString();
  }
}
