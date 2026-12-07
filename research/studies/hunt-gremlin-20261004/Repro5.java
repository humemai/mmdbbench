import com.arcadedb.gremlin.ArcadeGraph;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversal;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.__;
import org.apache.tinkerpop.gremlin.structure.Graph;
import org.apache.tinkerpop.gremlin.structure.T;
import org.apache.tinkerpop.gremlin.tinkergraph.structure.TinkerGraph;
import java.util.*;
import java.util.function.Function;

public class Repro5 {
  static void build(Graph g) {
    g.addVertex(T.label, "person", "name", "a"); g.addVertex(T.label, "person", "name", "b"); g.addVertex(T.label, "person", "name", "c");
    g.addVertex(T.label, "software", "name", "x"); g.addVertex(T.label, "software", "name", "y");
    if (g instanceof ArcadeGraph) g.tx().commit();
  }

  static String run(Graph graph, Function<GraphTraversalSource, GraphTraversal<?, ?>> t) {
    try {
      String r = String.valueOf(t.apply(graph.traversal()).toList());
      if (graph instanceof ArcadeGraph) graph.tx().commit();
      return r;
    } catch (Exception e) { return "EXC " + e; }
  }

  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    Map<String, Function<GraphTraversalSource, GraphTraversal<?, ?>>> q = new LinkedHashMap<>();
    q.put("g.V().hasLabel('person').count()                                   [3 persons, the control]", g -> g.V().hasLabel("person").count());
    q.put("g.inject(1, 2, 3).V().hasLabel('person').count()", g -> g.inject(1, 2, 3).V().hasLabel("person").count());
    q.put("g.V().hasLabel('person').V().hasLabel('software').count()         [control: first V() is rewritten to a filter]", g -> g.V().hasLabel("person").V().hasLabel("software").count());
    q.put("g.V().has('name', P.neq('zz')).V().hasLabel('software').count()", g -> g.V().has("name", org.apache.tinkerpop.gremlin.process.traversal.P.neq("zz")).V().hasLabel("software").count());
    q.put("g.V().has('name', P.neq('zz')).limit(2).V().hasLabel('software').count()", g -> g.V().has("name", org.apache.tinkerpop.gremlin.process.traversal.P.neq("zz")).limit(2).V().hasLabel("software").count());
    q.put("g.addV('person').property('name', 'd').V().hasLabel('person').count()   [adds a fourth person]", g -> g.addV("person").property("name", "d").V().hasLabel("person").count());
    for (Map.Entry<String, Function<GraphTraversalSource, GraphTraversal<?, ?>>> e : q.entrySet()) {
      ArcadeGraph ag = ArcadeGraph.open(a[0] + "/repro5-" + Math.abs(e.getKey().hashCode()));
      TinkerGraph tg = TinkerGraph.open();
      build(ag); build(tg);
      String ra = run(ag, e.getValue()), rt = run(tg, e.getValue());
      long personsAfterArcade = ag.traversal().V().hasLabel("person").count().next(), personsAfterTinker = tg.traversal().V().hasLabel("person").count().next();
      System.out.println(e.getKey());
      System.out.println("    TinkerGraph: " + rt + "   persons afterwards: " + personsAfterTinker);
      System.out.println("    ArcadeDB   : " + ra + "   persons afterwards: " + personsAfterArcade + (rt.equals(ra) && personsAfterArcade == personsAfterTinker ? "" : "   <== DIFFERENT"));
      if (ag.tx().isOpen()) ag.tx().rollback();
      ag.close();
    }
    System.exit(0);
  }
}
