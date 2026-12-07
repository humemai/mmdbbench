// REMOVE WHEN: the gremlin-writes candidates are filed or dropped.
// CorruptProbe DIR: what is left in the database after a committed addE from/to a vertex that the same traversal dropped.
import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.query.sql.executor.ResultSet;
import org.apache.tinkerpop.gremlin.jsr223.GremlinLangScriptEngine;
import org.apache.tinkerpop.gremlin.process.traversal.Traversal;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.structure.T;
import javax.script.SimpleBindings;
import java.util.concurrent.Callable;

public class CorruptProbe {
  static String root(Throwable t) { while (t.getCause() != null && t.getCause() != t) t = t.getCause(); return t.getClass().getSimpleName() + ": " + t.getMessage(); }
  static void p(String what, Callable<Object> c) { String r; try { r = String.valueOf(c.call()); } catch (Throwable t) { r = "RAISED " + root(t); } System.out.println("PROBE " + what + " -> " + (r.length() > 300 ? r.substring(0, 300) : r)); }
  static String sql(Database db, String q) { StringBuilder sb = new StringBuilder(); try (ResultSet rs = db.query("sql", q)) { while (rs.hasNext()) sb.append(rs.next().toJSON()).append(' '); } return sb.toString().trim(); }
  public static void main(String[] a) throws Exception {
    java.nio.file.Path d = java.nio.file.Paths.get(a[0]);
    if (java.nio.file.Files.exists(d)) try (var w = java.nio.file.Files.walk(d)) { w.sorted(java.util.Comparator.reverseOrder()).forEach(x -> x.toFile().delete()); }
    ArcadeGraph ag = ArcadeGraph.open(a[0]); GraphTraversalSource g = ag.traversal(); Database db = (Database) ag.getDatabase();
    ag.addVertex(T.label, "person", "uid", 1, "name", "ann"); ag.addVertex(T.label, "person", "uid", 2, "name", "bob"); ag.tx().commit();
    String q = a.length > 1 ? a[1] : "g.V().has(\"uid\",1).sideEffect(__.drop()).addE(\"r\").to(__.V().has(\"uid\",2))";
    p("traversal then commit: " + q, () -> { SimpleBindings b = new SimpleBindings(); b.put("g", g); Object n = ((Traversal<?, ?>) new GremlinLangScriptEngine().eval(q, b)).toList().size(); ag.tx().commit(); return "ok, " + n + " result(s), commit ok"; });
    p("g.V().count()", () -> g.V().count().next());
    p("g.E().count()", () -> g.E().count().next());
    p("g.E().toList()", () -> g.E().toList().size() + " edges");
    p("g.E().outV().count()", () -> g.E().outV().count().next());
    p("g.E().inV().count()", () -> g.E().inV().count().next());
    p("g.E().bothV().toList()", () -> g.E().bothV().toList().size() + " vertices");
    p("g.V().has(uid,2).in().count()", () -> g.V().has("uid", 2).in().count().next());
    p("sql select from the dropped out-vertex #1:0", () -> sql(db, "select from #1:0"));
    p("g.V().has(uid,2).bothE().count()", () -> g.V().has("uid", 2).bothE().count().next());
    p("g.V().has(uid,2).valueMap()", () -> g.V().has("uid", 2).valueMap().toList());
    p("sql count of type r", () -> sql(db, "select count(*) as c from r"));
    p("sql select from r", () -> sql(db, "select from r"));
    p("sql check database", () -> sql(db, "check database"));
    p("g.E().drop() then commit", () -> { g.E().drop().iterate(); ag.tx().commit(); return "ok"; });
    p("g.E().count() after drop", () -> g.E().count().next());
    p("g.V().drop() then commit", () -> { g.V().drop().iterate(); ag.tx().commit(); return "ok"; });
    p("g.V().count() after drop", () -> g.V().count().next());
    p("g.E().count() after V drop", () -> g.E().count().next());
    p("sql count of type r after drops", () -> sql(db, "select count(*) as c from r"));
    System.exit(0);
  }
}
