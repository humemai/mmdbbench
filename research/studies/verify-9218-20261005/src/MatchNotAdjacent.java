import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;
import java.util.function.BiPredicate;

/**
 * Adjacent cases of #9201 that PR #9218 claims (two-hop NOT pattern, filtered NOT branch, while traversal, both(), and
 * two NOT patterns in one MATCH), each on the filed repro's graph 2 (200 vertices, 800 distinct random edges, seed 7)
 * and checked against a loop over the engine API (the oracle). Prints per case the SQL MATCH count, the oracle count,
 * and whether the two row sets are equal.
 *
 *   java MatchNotAdjacent <dbDir>
 */
public class MatchNotAdjacent {
  static Database db;
  static final Map<Long, Vertex> byId = new HashMap<>();

  public static void main(final String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE P");
    db.command("sql", "CREATE PROPERTY P.id LONG");
    db.command("sql", "CREATE EDGE TYPE K");
    final Random r = new Random(7);
    final Set<Long> seen = new HashSet<>();
    final int[][] e = new int[800][];
    for (int i = 0; i < e.length; ) {
      final int a = r.nextInt(200), b = r.nextInt(200);
      if (a != b && seen.add(a * 1000L + b))
        e[i++] = new int[] { a, b };
    }
    db.begin();
    final RID[] v = new RID[200];
    for (int i = 0; i < 200; i++) {
      final MutableVertex mv = db.newVertex("P").set("id", (long) i);
      mv.save();
      v[i] = mv.getIdentity();
    }
    for (final int[] x : e)
      v[x[0]].asVertex().newEdge("K", v[x[1]]);
    db.commit();
    db.iterateType("P", true).forEachRemaining(rec -> byId.put(((Number) rec.asVertex().get("id")).longValue(), rec.asVertex()));

    final String head = "MATCH {type: P, as: x}.out('K'){as: y}, ";
    check("a two-hop NOT (no path y->z->x)", head + "NOT {as: y}.out('K'){as: z}.out('K'){as: x} RETURN x.id AS x, y.id AS y",
        (x, y) -> outIds(y).stream().noneMatch(z -> outIds(byId.get(z)).contains(id(x))));
    check("b filtered NOT branch (no y->x with x.id < 100)",
        head + "NOT {as: y}.out('K'){as: x, where: (id < 100)} RETURN x.id AS x, y.id AS y",
        (x, y) -> !(outIds(y).contains(id(x)) && id(x) < 100));
    check("c while NOT, maxDepth 2 (x not within 2 out-hops of y)",
        head + "NOT {as: y}.out('K'){as: x, while: (true), maxDepth: 2} RETURN x.id AS x, y.id AS y",
        (x, y) -> !within2(y, id(x)));
    check("d both() NOT (always excluded)", head + "NOT {as: y}.both('K'){as: x} RETURN x.id AS x, y.id AS y", (x, y) -> false);
    check("e two NOT patterns (no y->x, and no y->vertex 0)",
        head + "NOT {as: y}.out('K'){as: x}, NOT {as: y}.out('K'){as: z, where: (id = 0)} RETURN x.id AS x, y.id AS y",
        (x, y) -> !outIds(y).contains(id(x)) && !outIds(y).contains(0L));
    System.out.println("openCypher, case a: " + rows("opencypher",
        "MATCH (x:P)-[:K]->(y) WHERE NOT (y)-[:K]->()-[:K]->(x) RETURN x.id AS x, y.id AS y").size());
    db.close();
  }

  static long id(final Vertex v) {
    return ((Number) v.get("id")).longValue();
  }

  static Set<Long> outIds(final Vertex v) {
    final Set<Long> s = new HashSet<>();
    for (final Vertex w : v.getVertices(Vertex.DIRECTION.OUT, "K"))
      s.add(id(w));
    return s;
  }

  static boolean within2(final Vertex y, final long target) {
    for (final long a : outIds(y)) {
      if (a == target)
        return true;
      if (outIds(byId.get(a)).contains(target))
        return true;
    }
    return false;
  }

  static void check(final String name, final String sql, final BiPredicate<Vertex, Vertex> keep) {
    final List<String> want = new ArrayList<>();
    for (final Vertex x : byId.values())
      for (final Vertex y : x.getVertices(Vertex.DIRECTION.OUT, "K"))
        if (keep.test(x, y))
          want.add("(" + id(x) + "," + id(y) + ")");
    Collections.sort(want);
    List<String> got;
    try {
      got = rows("sql", sql);
    } catch (final Exception ex) {
      System.out.printf("CASE %-55s EXC %s%n", name, String.valueOf(ex.getMessage()).split("\n")[0]);
      return;
    }
    System.out.printf("CASE %-55s SQL %4d  oracle %4d  equal %s%n", name, got.size(), want.size(), got.equals(want));
  }

  static List<String> rows(final String lang, final String q) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query(lang, q)) {
      while (rs.hasNext()) {
        final Result row = rs.next();
        out.add("(" + row.getProperty("x") + "," + row.getProperty("y") + ")");
      }
    }
    Collections.sort(out);
    return out;
  }
}
