import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.query.sql.executor.ResultSet;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.__;
import org.apache.tinkerpop.gremlin.structure.*;
import java.util.concurrent.Callable;

public class Repro10 {
  static void t(String name, Callable<Object> c) {
    try { System.out.println(String.format("%-52s %s", name, c.call())); }
    catch (Throwable e) { Throwable x = e; while (x.getCause() != null) x = x.getCause(); System.out.println(String.format("%-52s EXC %s", name, x.toString().split("\n")[0])); }
  }
  static Object scalar(Database db, String q) { try (ResultSet rs = db.query("sql", q)) { return rs.next().getProperty("c"); } }
  static Object cypher(Database db, String q) { try (ResultSet rs = db.query("opencypher", q)) { return rs.next().getProperty("c"); } }

  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/repro10");
    Database db = (Database) graph.getDatabase();
    db.command("sql", "CREATE VERTEX TYPE P").close();
    db.command("sql", "CREATE EDGE TYPE Light LIGHTWEIGHT").close();
    db.command("sql", "CREATE EDGE TYPE Reg").close();
    for (int n = 1; n <= 3; n++) graph.addVertex(T.label, "P", "n", n);
    graph.tx().commit();
    db.transaction(() -> {
      for (String type : new String[] { "Light", "Reg" })
        for (int[] e : new int[][] { { 1, 2 }, { 1, 3 }, { 2, 3 } })
          db.command("sql", "CREATE EDGE " + type + " FROM (SELECT FROM P WHERE n = " + e[0] + ") TO (SELECT FROM P WHERE n = " + e[1] + ")").close();
    });
    GraphTraversalSource g = graph.traversal();
    System.out.println("Edges 1->2, 1->3 and 2->3 of type Light (LIGHTWEIGHT) and of type Reg (regular). Counting edges of each type:");
    System.out.println(String.format("%-52s %s", "", "Light | Reg"));
    t("SQL      SELECT count(*) FROM <type>", () -> scalar(db, "SELECT count(*) AS c FROM Light") + " | " + scalar(db, "SELECT count(*) AS c FROM Reg"));
    t("Cypher   MATCH ()-[r:<type>]->() RETURN count(r)", () -> cypher(db, "MATCH ()-[r:Light]->() RETURN count(r) AS c") + " | " + cypher(db, "MATCH ()-[r:Reg]->() RETURN count(r) AS c"));
    t("Gremlin  g.E().hasLabel('<type>').count()", () -> g.E().hasLabel("Light").count().next() + " | " + g.E().hasLabel("Reg").count().next());
    t("Gremlin  g.E().hasLabel('<type>').toList().size()", () -> g.E().hasLabel("Light").toList().size() + " | " + g.E().hasLabel("Reg").toList().size());
    t("Gremlin  g.V().outE('<type>').count()", () -> g.V().outE("Light").count().next() + " | " + g.V().outE("Reg").count().next());
    t("Gremlin  g.V().inE('<type>').count()", () -> g.V().inE("Light").count().next() + " | " + g.V().inE("Reg").count().next());
    t("Gremlin  g.V().bothE('<type>').count()", () -> g.V().bothE("Light").count().next() + " | " + g.V().bothE("Reg").count().next());
    t("Gremlin  g.V().has('n',1).outE('<type>').count()", () -> g.V().has("n", 1).outE("Light").count().next() + " | " + g.V().has("n", 1).outE("Reg").count().next());
    t("Gremlin  g.V().has('n',1).out('<type>').count()", () -> g.V().has("n", 1).out("Light").count().next() + " | " + g.V().has("n", 1).out("Reg").count().next());
    t("Gremlin  g.V().has('n',1).outE().count()   [2 + 2 edges]", () -> g.V().has("n", 1).outE().count().next());
    t("Gremlin  g.E().count()                     [6 edges]", () -> g.E().count().next());
    t("Gremlin  g.V().has('n',1).outE('<type>').inV().values('n')", () -> g.V().has("n", 1).outE("Light").inV().values("n").toList() + " | " + g.V().has("n", 1).outE("Reg").inV().values("n").toList());
    t("Gremlin  g.V().has('n',1).outE('<type>').as('e').inV().select('e').count()", () -> g.V().has("n", 1).outE("Light").as("e").inV().select("e").count().next() + " | " + g.V().has("n", 1).outE("Reg").as("e").inV().select("e").count().next());
    t("Gremlin  g.V().has('n',1).out('<type>').values('n')", () -> g.V().has("n", 1).out("Light").values("n").toList() + " | " + g.V().has("n", 1).out("Reg").values("n").toList());
    t("Gremlin  g.V().has('n',1).out('<type>').toList().size()", () -> g.V().has("n", 1).out("Light").toList().size() + " | " + g.V().has("n", 1).out("Reg").toList().size());
    t("Gremlin  g.V().has('n',1).out('<type>').count()", () -> g.V().has("n", 1).out("Light").count().next() + " | " + g.V().has("n", 1).out("Reg").count().next());
    t("Gremlin  g.V().out('<type>').count()", () -> g.V().out("Light").count().next() + " | " + g.V().out("Reg").count().next());
    System.out.println("The engine API on vertex n=1, outgoing edges of type Light (what ArcadeVertex.edges() starts from):");
    for (com.arcadedb.graph.Edge e : ((com.arcadedb.gremlin.ArcadeVertex) g.V().has("n", 1).next()).getBaseElement().getEdges(com.arcadedb.graph.Vertex.DIRECTION.OUT, "Light"))
      System.out.println("  edge " + e.getIdentity() + " existsRecord(" + e.getIdentity() + ") = " + db.existsRecord(e.getIdentity()));
    System.out.println("Deleting every edge of the type through Gremlin, then counting with SQL:");
    t("Gremlin  g.E().hasLabel('Light').drop()", () -> { g.E().hasLabel("Light").drop().iterate(); graph.tx().commit(); return "SQL count(*) FROM Light = " + scalar(db, "SELECT count(*) AS c FROM Light"); });
    t("Gremlin  g.V().outE('Light').drop()", () -> { g.V().outE("Light").drop().iterate(); graph.tx().commit(); return "SQL count(*) FROM Light = " + scalar(db, "SELECT count(*) AS c FROM Light"); });
    t("Gremlin  g.E().hasLabel('Reg').drop()", () -> { g.E().hasLabel("Reg").drop().iterate(); graph.tx().commit(); return "SQL count(*) FROM Reg = " + scalar(db, "SELECT count(*) AS c FROM Reg"); });
    System.out.println("Creating a Light edge through Gremlin:");
    t("Gremlin  g.V().has('n',3).addE('Light').to(V().has('n',1))", () -> { g.V().has("n", 3).addE("Light").to(__.V().has("n", 1)).iterate(); graph.tx().commit();
      return "SQL count(*) FROM Light = " + scalar(db, "SELECT count(*) AS c FROM Light") + ", g.V().has('n',3).outE('Light').count() = " + g.V().has("n", 3).outE("Light").count().next(); });
    graph.close(); System.exit(0);
  }
}
