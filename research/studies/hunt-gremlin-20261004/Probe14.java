import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import org.apache.tinkerpop.gremlin.structure.T;
public class Probe14 {
  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/probe14");
    Database db = (Database) graph.getDatabase();
    db.command("sql", "CREATE VERTEX TYPE P").close(); db.command("sql", "CREATE EDGE TYPE Light LIGHTWEIGHT").close();
    graph.addVertex(T.label, "P", "n", 1); graph.addVertex(T.label, "P", "n", 2); graph.tx().commit();
    db.transaction(() -> db.command("sql", "CREATE EDGE Light FROM (SELECT FROM P WHERE n = 1) TO (SELECT FROM P WHERE n = 2)").close());
    var g = graph.traversal();
    String e = g.V().has("n", 1).out("Light").count().explain().toString();
    for (String l : e.split("\n")) if (l.startsWith("Original Traversal") || l.startsWith("CountStrategy") || l.startsWith("Final Traversal")) System.out.println(l.replaceAll(" +", " "));
    graph.close(); System.exit(0);
  }
}
