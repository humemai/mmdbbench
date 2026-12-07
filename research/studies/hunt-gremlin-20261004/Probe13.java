import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.schema.*;
import org.apache.tinkerpop.gremlin.process.traversal.P;
import org.apache.tinkerpop.gremlin.structure.T;
import java.util.*;
public class Probe13 {
  static String r(java.util.concurrent.Callable<Object> c) { try { return String.valueOf(c.call()); } catch (Throwable e) { Throwable x = e; while (x.getCause() != null) x = x.getCause(); return "EXC " + x; } }
  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/probe13");
    Database db = (Database) graph.getDatabase();
    Schema s = db.getSchema();
    DocumentType t = s.createVertexType("person");
    t.createProperty("age", Type.INTEGER);
    try { t.createTypeIndex(Schema.INDEX_TYPE.HASH, false, "age"); System.out.println("HASH index created via Java API"); } catch (Throwable e) { System.out.println("HASH index: " + e); }
    for (int i : new int[] { 10, 20, 29, 30, 40 }) graph.addVertex(T.label, "person", "age", i);
    graph.tx().commit();
    var g = graph.traversal();
    System.out.println("eq 29 : " + r(() -> g.V().hasLabel("person").has("age", 29).count().next()));
    System.out.println("gt 20 : " + r(() -> g.V().hasLabel("person").has("age", P.gt(20)).count().next()));
    System.out.println("lt 30 : " + r(() -> g.V().hasLabel("person").has("age", P.lt(30)).count().next()));
    System.out.println("gte 30: " + r(() -> g.V().hasLabel("person").has("age", P.gte(30)).count().next()));
    System.out.println("lte 20: " + r(() -> g.V().hasLabel("person").has("age", P.lte(20)).count().next()));
    System.out.println("sql   : " + r(() -> { try (var rs = db.query("sql", "select count(*) as c from person where age > 20")) { return rs.next().getProperty("c"); } }));
    graph.close(); System.exit(0);
  }
}
