import com.arcadedb.gremlin.ArcadeGraph;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversal;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.__;
import org.apache.tinkerpop.gremlin.structure.Graph;
import org.apache.tinkerpop.gremlin.structure.T;
import org.apache.tinkerpop.gremlin.structure.Vertex;
import org.apache.tinkerpop.gremlin.tinkergraph.structure.TinkerGraph;
import java.util.*;
import java.util.function.Function;

public class Repro3 {
  // a -> b, a -> c, b -> d, c -> d (a diamond), a -> b twice (parallel edges), e -> e (self-loop)
  static void build(Graph g) {
    Vertex a = g.addVertex(T.label, "N", "name", "a"), b = g.addVertex(T.label, "N", "name", "b"),
        c = g.addVertex(T.label, "N", "name", "c"), d = g.addVertex(T.label, "N", "name", "d"), e = g.addVertex(T.label, "N", "name", "e");
    a.addEdge("E", b); a.addEdge("E", b); a.addEdge("E", c); b.addEdge("E", d); c.addEdge("E", d); e.addEdge("E", e);
    if (g instanceof ArcadeGraph) g.tx().commit();
  }

  static String names(GraphTraversalSource g) {
    List<String> l = new ArrayList<>(); g.V().<String>values("name").forEachRemaining(l::add); Collections.sort(l);
    return l + " vertices, " + g.E().count().next() + " edges";
  }

  static String run(Graph graph, Function<GraphTraversalSource, GraphTraversal<?, ?>> t) {
    GraphTraversalSource g = graph.traversal();
    String result;
    try {
      result = "ok, drop() returned " + t.apply(g).toList();
    } catch (Exception ex) {
      Throwable c = ex; while (c.getCause() != null) c = c.getCause();
      result = "FAILED " + c.getClass().getSimpleName() + ": " + c.getMessage();
    }
    return result + "; left in the open transaction: " + names(g);
  }

  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    Map<String, Function<GraphTraversalSource, GraphTraversal<?, ?>>> cases = new LinkedHashMap<>();
    cases.put("g.V().hasLabel('N').out().drop()             (d is reached from b and from c)", g -> g.V().hasLabel("N").out().drop());
    cases.put("g.V().has('name','a').out().drop()           (a has two parallel edges to b)", g -> g.V().has("name", "a").out().drop());
    cases.put("g.V().has('name','e').both().drop()          (e has a self-loop)", g -> g.V().has("name", "e").both().drop());
    cases.put("g.V().has('name','e').bothE().drop()         (e has a self-loop)", g -> g.V().has("name", "e").bothE().drop());
    cases.put("g.V().hasLabel('N').bothE().drop()           (every edge is reached from both ends)", g -> g.V().hasLabel("N").bothE().drop());
    cases.put("g.V().has('name','a').out().out().drop()", g -> g.V().has("name", "a").out().out().drop());
    for (Map.Entry<String, Function<GraphTraversalSource, GraphTraversal<?, ?>>> e : cases.entrySet()) {
      System.out.println("== " + e.getKey());
      ArcadeGraph ag = ArcadeGraph.open(a[0] + "/repro3-" + Math.abs(e.getKey().hashCode()));
      TinkerGraph tg = TinkerGraph.open();
      build(ag); build(tg);
      System.out.println("  TinkerGraph: " + run(tg, e.getValue()));
      System.out.println("  ArcadeDB   : " + run(ag, e.getValue()));
      if (ag.tx().isOpen()) ag.tx().rollback();
      ag.close();
    }
    System.exit(0);
  }
}
