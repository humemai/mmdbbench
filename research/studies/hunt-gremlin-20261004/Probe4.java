import com.arcadedb.gremlin.ArcadeGraph;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.structure.*;
public class Probe4 {
  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/probe4");
    GraphTraversalSource g = graph.traversal();
    Vertex v1 = graph.addVertex(T.label, "t", "n", 1); graph.addVertex(T.label, "t", "n", 2); graph.addVertex(T.label, "t", "n", 3);
    graph.tx().commit();
    System.out.println("committed: count=" + g.V().hasLabel("t").count().next() + " list=" + g.V().hasLabel("t").toList().size());
    graph.addVertex(T.label, "t", "n", 4);
    System.out.println("after an uncommitted addVertex: count=" + g.V().hasLabel("t").count().next() + " list=" + g.V().hasLabel("t").toList().size() + " V().count=" + g.V().count().next());
    v1.remove();
    System.out.println("after an uncommitted remove  : count=" + g.V().hasLabel("t").count().next() + " list=" + g.V().hasLabel("t").toList().size() + " V().count=" + g.V().count().next());
    graph.tx().rollback();
    System.out.println("after rollback               : count=" + g.V().hasLabel("t").count().next() + " list=" + g.V().hasLabel("t").toList().size());
    // an edge type
    Vertex x = g.V().has("n", 2).next(), y = g.V().has("n", 3).next();
    x.addEdge("e", y);
    System.out.println("uncommitted edge: g.E().hasLabel('e').count=" + g.E().hasLabel("e").count().next() + " list=" + g.E().hasLabel("e").toList().size() + " g.E().count=" + g.E().count().next());
    graph.tx().rollback();
    graph.close(); System.exit(0);
  }
}
