import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;

/**
 * SQL MATCH with while: and maxDepth:, warmed up. 100,000 vertices, 5 random outgoing edges each; 100 fixed start vertices,
 * 4 hops. Every query runs 20 warm-up passes and 9 timed passes over the starts; the figure is the median over all timed
 * calls. The same reachability through the vertex API is the control. Every answer is compared with the API's.
 *
 *   java -cp "lib/*" SqlMatchWhile.java <dbDir>
 */
public class SqlMatchWhile {
  static final int N = 100_000, DEGREE = 5, STARTS = 100, WARM = 20, TIMED = 9;

  interface Body {
    int run(int start);
  }

  public static void main(final String[] args) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    final Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.id LONG");
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE E");
    final RID[] rids = new RID[N];
    db.begin();
    for (int i = 0; i < N; i++) {
      rids[i] = db.newVertex("V").set("id", (long) i).save().getIdentity();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final Random random = new Random(3);
    db.begin();
    int edges = 0;
    for (int i = 0; i < N; i++)
      for (int k = 0; k < DEGREE; k++) {
        rids[i].asVertex().newEdge("E", rids[random.nextInt(N)]);
        if (++edges % 5_000 == 0) {
          db.commit();
          db.begin();
        }
      }
    db.commit();
    final int[] starts = new int[STARTS];
    for (int i = 0; i < STARTS; i++)
      starts[i] = random.nextInt(N);

    final int[] want = new int[STARTS];
    time("api-bfs", want, true, s -> breadthFirst(rids[starts[s]]));

    final String[][] queries = {
        { "match-while-where",
            "SELECT count(*) AS c FROM (MATCH {type: V, where: (id = :id)}.out('E'){while: ($depth < 4), where: ($depth > 0), as: b} RETURN DISTINCT b)" },
        { "match-while",
            "SELECT count(*) AS c FROM (MATCH {type: V, where: (id = :id)}.out('E'){while: ($depth < 4), as: b} RETURN DISTINCT b)" },
        { "match-maxdepth",
            "SELECT count(*) AS c FROM (MATCH {type: V, where: (id = :id)}.out('E'){maxDepth: 4, where: ($depth > 0), as: b} RETURN DISTINCT b)" },
        { "match-one-hop", "SELECT count(*) AS c FROM (MATCH {type: V, where: (id = :id)}.out('E'){as: b} RETURN b)" } };
    for (final String[] q : queries)
      time(q[0], want, false, s -> {
        try (final ResultSet rs = db.query("sql", q[1], Map.of("id", (long) starts[s]))) {
          return ((Number) rs.next().getProperty("c")).intValue();
        }
      });
    db.close();
  }

  static void time(final String name, final int[] want, final boolean reference, final Body body) {
    final double[] ms = new double[STARTS * TIMED];
    long total = 0;
    int differs = 0;
    for (int pass = 0; pass < WARM + TIMED; pass++)
      for (int s = 0; s < STARTS; s++) {
        final long start = System.nanoTime();
        final int got = body.run(s);
        if (pass >= WARM) {
          ms[(pass - WARM) * STARTS + s] = (System.nanoTime() - start) / 1e6;
          total += got;
        }
        if (reference)
          want[s] = got;
        else if (got != want[s])
          differs++;
      }
    Arrays.sort(ms);
    System.out.printf("RESULT %s median %.4f ms, mean answer %.1f, answers differing from the API %d%n", name, ms[ms.length / 2], total / (double) ms.length, differs);
  }

  /** Distinct vertices first reached at depth 1 to 4, the start excluded. */
  static int breadthFirst(final RID from) {
    final Set<RID> seen = new HashSet<>(List.of(from));
    List<RID> frontier = List.of(from);
    int count = 0;
    for (int hop = 1; hop <= 4; hop++) {
      final List<RID> next = new ArrayList<>();
      for (final RID rid : frontier)
        for (final Vertex v : rid.asVertex().getVertices(Vertex.DIRECTION.OUT, "E"))
          if (seen.add(v.getIdentity())) {
            next.add(v.getIdentity());
            count++;
          }
      frontier = next;
    }
    return count;
  }
}
