import com.arcadedb.gremlin.ArcadeGraph;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.structure.*;
import java.time.*;
public class Probe1 {
  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph g = ArcadeGraph.open(a[0] + "/p1");
    OffsetDateTime odt = OffsetDateTime.parse("2020-01-01T00:00:00+05:00");
    Vertex v = g.addVertex(T.label, "P", "n", 1, "x", odt);
    g.tx().commit();
    Object back = g.traversal().V().has("n", 1).values("x").next();
    System.out.println("written  : " + odt + " instant=" + odt.toInstant());
    System.out.println("read back: " + back + " (" + back.getClass().getName() + ")");
    g.close(); System.exit(0);
  }
}
