import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;
import java.util.*;

/**
 * algo.modularityScore, algo.conductance and the modularity column of algo.louvain on a small undirected graph, next to the
 * documented formulas computed here from the same edge list. Usage: java AlgoCommunityQuality DB_ROOT.
 */
public class AlgoCommunityQuality {
  // two K4 cliques {0..3} and {4..7}, a triangle {8,9,10}, and the bridges 3-4 and 7-8; community = 0, 1, 2
  static final int N = 11;
  static final int[] COMM = {0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2};
  static final List<int[]> EDGES = new ArrayList<>();
  static {
    for (int[] g : new int[][] {{0, 1, 2, 3}, {4, 5, 6, 7}, {8, 9, 10}})
      for (int i = 0; i < g.length; i++)
        for (int j = i + 1; j < g.length; j++)
          EDGES.add(new int[] {g[i], g[j]});
    EDGES.add(new int[] {3, 4});
    EDGES.add(new int[] {7, 8});
  }

  /** Q = sum_c [ L_c/m - (d_c/(2m))^2 ] with d_c the sum of the degrees (both ends of every edge) of the vertices of c. */
  static double modularity(int[] comm) {
    int m = EDGES.size();
    Map<Integer, double[]> c = new HashMap<>();
    for (int[] e : EDGES) {
      for (int v : e)
        c.computeIfAbsent(comm[v], k -> new double[2])[1]++;
      if (comm[e[0]] == comm[e[1]])
        c.get(comm[e[0]])[0]++;
    }
    double q = 0;
    for (double[] x : c.values())
      q += x[0] / m - Math.pow(x[1] / (2.0 * m), 2);
    return q;
  }

  static Database build(DatabaseFactory f, boolean reversed) {
    if (f.exists())
      f.open().drop();
    Database db = f.create();
    db.getSchema().createVertexType("Person");
    db.getSchema().createEdgeType("KNOWS");
    db.transaction(() -> {
      List<MutableVertex> vs = new ArrayList<>();
      for (int i = 0; i < N; i++)
        vs.add(db.newVertex("Person").set("id", i, "community", COMM[i]).save());
      for (int[] e : EDGES) {
        if (reversed)
          vs.get(e[1]).newEdge("KNOWS", vs.get(e[0])).save();
        else
          vs.get(e[0]).newEdge("KNOWS", vs.get(e[1])).save();
      }
    });
    return db;
  }

  public static void main(String[] args) {
    System.out.println("java " + System.getProperty("java.version") + ", " + Constants.getRawVersion());
    System.out.printf("documented formulas on this graph: m = %d edges, modularity of the 3 communities = %.6f%n", EDGES.size(), modularity(COMM));
    for (int c = 0; c < 3; c++) {
      int cut = 0, volC = 0, volAll = 2 * EDGES.size();
      for (int[] e : EDGES) {
        if ((COMM[e[0]] == c) != (COMM[e[1]] == c))
          cut++;
        for (int v : e)
          if (COMM[v] == c)
            volC++;
      }
      System.out.printf("documented conductance of community %d: cut = %d, vol = %d, vol of the rest = %d, conductance = %.6f%n", c, cut, volC, volAll - volC, (double) cut / Math.min(volC, volAll - volC));
    }
    for (boolean reversed : new boolean[] {false, true}) {
      System.out.println("== every edge stored from the " + (reversed ? "higher" : "lower") + " id to the " + (reversed ? "lower" : "higher") + " id");
      DatabaseFactory f = new DatabaseFactory(new File(args[0], "quality" + reversed).getPath());
      Database db = build(f, reversed);
      try (ResultSet rs = db.query("opencypher", "CALL algo.modularityScore('community', 'KNOWS') YIELD modularity, communities, edgeCount RETURN modularity, communities, edgeCount")) {
        System.out.println("  algo.modularityScore -> " + rs.next().toJSON());
      }
      try (ResultSet rs = db.query("opencypher", "CALL algo.conductance('community', 'KNOWS') YIELD community, conductance, internalEdges, boundaryEdges, nodeCount RETURN community, conductance, internalEdges, boundaryEdges, nodeCount ORDER BY community")) {
        while (rs.hasNext())
          System.out.println("  algo.conductance     -> " + rs.next().toJSON());
      }
      int[] part = new int[N];
      double reported = Double.NaN;
      try (ResultSet rs = db.query("opencypher", "CALL algo.louvain({maxIterations: 50}) YIELD node, communityId, modularity MATCH (p:Person) WHERE id(p) = id(node) RETURN p.id AS id, communityId, modularity")) {
        while (rs.hasNext()) {
          Result r = rs.next();
          part[((Number) r.getProperty("id")).intValue()] = ((Number) r.getProperty("communityId")).intValue();
          reported = ((Number) r.getProperty("modularity")).doubleValue();
        }
      }
      System.out.printf("  algo.louvain         -> communities %s, modularity column %.6f, documented formula on that partition %.6f%n", Arrays.toString(part), reported, modularity(part));
      db.close();
      f.open().drop();
    }
    System.exit(0);
  }
}
