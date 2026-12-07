import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import org.apache.tinkerpop.gremlin.structure.T;
import org.apache.tinkerpop.gremlin.tinkergraph.structure.TinkerGraph;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.structure.Graph;
import java.math.BigDecimal;
import java.util.*;

public class Repro7 {
  static void build(Graph g) {
    g.addVertex(T.label, "person", "name", "a", "id", "user-42", "label", "VIP", "val", 1);
    g.addVertex(T.label, "person", "name", "b", "val", 1L);
    g.addVertex(T.label, "person", "name", "c", "val", 1.0d);
    g.addVertex(T.label, "person", "name", "d", "val", "1");
    g.addVertex(T.label, "person", "name", "e", "val", true);
    g.addVertex(T.label, "person", "name", "f", "val", new BigDecimal("1.0"));
    if (g instanceof ArcadeGraph) g.tx().commit();
  }

  static String show(ResultSet rs) {
    StringBuilder sb = new StringBuilder();
    while (rs.hasNext()) {
      Result r = rs.next();
      Map<String, Object> m = r.toMap();
      sb.append(new TreeMap<>(m)).append(' ');
    }
    return sb.toString().trim();
  }

  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph ag = ArcadeGraph.open(a[0] + "/repro7");
    TinkerGraph tg = TinkerGraph.open();
    build(ag); build(tg);
    String[] queries = {
        "g.V().has('name','a').elementMap('name','id','label')",
        "g.V().has('name','a').elementMap()",
        "g.V().has('name','a').valueMap(true)",
        "g.V().hasLabel('person').groupCount().by('val')",
        "g.V().hasLabel('person').group().by('val').by(values('name'))",
        "g.V().hasLabel('person').group().by('val').by(count())",
    };
    for (String q : queries) {
      System.out.println("== " + q);
      GraphTraversalSource g = tg.traversal();
      Object t;
      switch (q) {
        case "g.V().has('name','a').elementMap('name','id','label')" -> t = g.V().has("name", "a").elementMap("name", "id", "label").toList();
        case "g.V().has('name','a').elementMap()" -> t = g.V().has("name", "a").elementMap().toList();
        case "g.V().has('name','a').valueMap(true)" -> t = g.V().has("name", "a").valueMap(true).toList();
        case "g.V().hasLabel('person').groupCount().by('val')" -> t = g.V().hasLabel("person").groupCount().by("val").toList();
        case "g.V().hasLabel('person').group().by('val').by(values('name'))" -> t = g.V().hasLabel("person").group().by("val").by(org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.__.values("name")).toList();
        default -> t = g.V().hasLabel("person").group().by("val").by(org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.__.count()).toList();
      }
      System.out.println("  TinkerGraph traversal result    : " + t);
      try (ResultSet rs = ag.gremlin(q).execute()) {
        System.out.println("  ArcadeDB graph.gremlin(...)     : " + show(rs));
      } catch (Exception e) { System.out.println("  ArcadeDB graph.gremlin(...)     : EXC " + e); }
    }
    // the same traversal through ArcadeDB's own fluent API returns all the entries
    System.out.println("== ArcadeDB fluent API g.V().hasLabel('person').groupCount().by('val'):");
    System.out.println("  " + ag.traversal().V().hasLabel("person").groupCount().by("val").next());
    // a null key
    System.out.println("== a null group key");
    try { System.out.println("  TinkerGraph: " + tg.traversal().V().hasLabel("person").group().by(org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.__.constant(null)).by(org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.__.count()).toList()); } catch (Exception e) { System.out.println("  TinkerGraph: EXC " + e); }
    try { System.out.println("  ArcadeDB fluent: " + ag.traversal().V().hasLabel("person").group().by(org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.__.constant(null)).by(org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.__.count()).toList()); } catch (Exception e) { System.out.println("  ArcadeDB fluent: EXC " + e); }
    try (ResultSet rs = ag.gremlin("g.V().hasLabel('person').group().by(constant(null)).by(count())").execute()) { System.out.println("  ArcadeDB graph.gremlin(...): " + show(rs)); } catch (Exception e) { System.out.println("  ArcadeDB graph.gremlin(...): EXC " + e); }
    ag.close(); System.exit(0);
  }
}
