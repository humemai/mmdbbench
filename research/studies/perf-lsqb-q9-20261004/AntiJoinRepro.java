import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Identifiable;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * LSQB Q9 (friends of friends who are not friends, times their interests) on a synthetic social graph, asked four ways:
 * with the inequality on the nodes (p1 <> p3, LSQB's own text), with it on a unique property (p1.id <> p3.id), the
 * same chain without the anti-join (Q6, property form), and as a loop over the engine API.
 *
 *   java AntiJoinRepro <dbDir>
 *
 * 1,000 Person (id LONG UNIQUE), 2,000 KNOWS stored one way and matched both ways, 2,000 Tag, 24 HAS_INTEREST per
 * person, and 36 HAS_MEMBER from 2,000 Forum per person (persons in a social graph carry other edges too). Seed 11.
 * Each query: one untimed run, then 3 timed runs; the median and the answer are printed.
 */
public class AntiJoinRepro {
  static Database db;

  public static void main(final String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    for (final String ddl : new String[] { "CREATE VERTEX TYPE Person", "CREATE PROPERTY Person.id LONG", "CREATE INDEX ON Person (id) UNIQUE",
        "CREATE VERTEX TYPE Tag", "CREATE VERTEX TYPE Forum", "CREATE EDGE TYPE KNOWS", "CREATE EDGE TYPE HAS_INTEREST",
        "CREATE EDGE TYPE HAS_MEMBER" })
      db.command("sql", ddl);
    final Random r = new Random(11);
    db.begin();
    final RID[] p = new RID[1000], t = new RID[2000], fo = new RID[2000];
    for (int i = 0; i < p.length; i++)
      p[i] = save(db.newVertex("Person").set("id", (long) i));
    for (int i = 0; i < t.length; i++)
      t[i] = save(db.newVertex("Tag"));
    for (int i = 0; i < fo.length; i++)
      fo[i] = save(db.newVertex("Forum"));
    final Set<Long> knows = new HashSet<>();
    while (knows.size() < 2000) {
      final int a = r.nextInt(p.length), b = r.nextInt(p.length);
      if (a != b && knows.add(Math.min(a, b) * 10_000L + Math.max(a, b)))
        p[Math.min(a, b)].asVertex().newEdge("KNOWS", p[Math.max(a, b)]);
    }
    for (final RID person : p) {
      final Set<Integer> mine = new HashSet<>();
      while (mine.size() < 24)
        mine.add(r.nextInt(t.length));
      for (final int k : mine)
        person.asVertex().newEdge("HAS_INTEREST", t[k]);
      for (int k = 0; k < 36; k++)
        fo[r.nextInt(fo.length)].asVertex().newEdge("HAS_MEMBER", person);
    }
    db.commit();

    final String chain = "MATCH (p1:Person)-[:KNOWS]-(p2:Person)-[:KNOWS]-(p3:Person)-[:HAS_INTEREST]->(t:Tag) ";
    final String[][] qs = { { "Q9, p1 <> p3", chain + "WHERE NOT (p1)-[:KNOWS]-(p3) AND p1 <> p3 RETURN count(*) AS n" },
        { "Q9, p1.id <> p3.id", chain + "WHERE NOT (p1)-[:KNOWS]-(p3) AND p1.id <> p3.id RETURN count(*) AS n" },
        { "Q6, p1.id <> p3.id", chain + "WHERE p1.id <> p3.id RETURN count(*) AS n" } };
    for (final String[] q : qs) {
      try (ResultSet rs = db.query("opencypher", "EXPLAIN " + q[1])) {
        final String plan = rs.getExecutionPlan().map(x -> x.prettyPrint(0, 2)).orElse("");
        System.out.println(q[0] + " plan: " + (plan.contains("Count Push-Down") ? "count push-down" : "row pipeline"));
      }
      time(q[0], () -> {
        try (ResultSet rs = db.query("opencypher", q[1])) {
          return ((Number) rs.next().getProperty("n")).longValue();
        }
      });
    }
    time("Q9, loop over the API", AntiJoinRepro::loop);
    db.close();
  }

  static RID save(final MutableVertex v) {
    v.save();
    return v.getIdentity();
  }

  interface Counter {
    long count();
  }

  static void time(final String name, final Counter c) {
    long answer = c.count();
    final double[] ms = new double[3];
    for (int i = 0; i < ms.length; i++) {
      final long s = System.nanoTime();
      answer = c.count();
      ms[i] = (System.nanoTime() - s) / 1e6;
    }
    Arrays.sort(ms);
    System.out.printf("%-24s %10.1f ms  answer %d%n", name, ms[1], answer);
  }

  /** Each person1's KNOWS neighbours once as the anti-join set; each person3's interests counted once and kept. */
  static long loop() {
    final Map<RID, Integer> interests = new HashMap<>();
    long count = 0;
    for (final Iterator<? extends Identifiable> it = db.iterateType("Person", true); it.hasNext(); ) {
      final Vertex p1 = it.next().asVertex();
      final Set<RID> friends = new HashSet<>();
      for (final RID x : p1.getConnectedVertexRIDs(Vertex.DIRECTION.BOTH, "KNOWS"))
        friends.add(x);
      for (final RID p2 : friends)
        for (final RID p3 : p2.asVertex().getConnectedVertexRIDs(Vertex.DIRECTION.BOTH, "KNOWS"))
          if (!p3.equals(p1.getIdentity()) && !friends.contains(p3))
            count += interests.computeIfAbsent(p3, x -> (int) x.asVertex().countEdges(Vertex.DIRECTION.OUT, "HAS_INTEREST"));
    }
    return count;
  }
}
