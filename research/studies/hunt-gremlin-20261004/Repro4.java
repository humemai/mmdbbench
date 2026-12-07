import com.arcadedb.gremlin.ArcadeGraph;
import org.apache.tinkerpop.gremlin.process.traversal.P;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.__;
import org.apache.tinkerpop.gremlin.structure.T;
import org.apache.tinkerpop.gremlin.structure.Vertex;
import java.util.*;
import java.util.concurrent.Callable;

public class Repro4 {
  static void t(String name, Callable<Object> c) {
    try { System.out.println(String.format("%-82s %s", name, c.call())); }
    catch (Throwable e) { Throwable x = e; while (x.getCause() != null) x = x.getCause(); System.out.println(String.format("%-82s EXC %s", name, x)); }
  }

  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/repro4");
    graph.getDatabase().command("sql", "CREATE VERTEX TYPE Person").close();
    graph.getDatabase().command("sql", "CREATE VERTEX TYPE Employee EXTENDS Person").close();
    graph.getDatabase().command("sql", "CREATE EDGE TYPE Knows").close();
    Vertex p = graph.addVertex(T.label, "Person", "name", "p"), e = graph.addVertex(T.label, "Employee", "name", "e");
    p.addEdge("Knows", e); e.addEdge("Knows", p);
    graph.tx().commit();
    GraphTraversalSource g = graph.traversal();

    System.out.println("Person has 1 vertex of its own and Employee (a sub-type of Person) has 1");
    t("SQL   SELECT count(*) FROM Person", () -> graph.getDatabase().query("sql", "SELECT count(*) AS c FROM Person").next().<Object>getProperty("c"));
    t("g.V().hasLabel('Person').count()", () -> g.V().hasLabel("Person").count().next());
    t("g.V().has(T.label, 'Person').count()", () -> g.V().has(T.label, "Person").count().next());
    t("g.V().hasLabel('Person').label()", () -> g.V().hasLabel("Person").label().toList());
    t("g.V().hasLabel('Person', 'Person').count()", () -> g.V().hasLabel("Person", "Person").count().next());
    t("g.V().hasLabel(P.within('Person')).count()", () -> g.V().hasLabel(P.within("Person")).count().next());
    t("g.V().hasLabel('Person', 'NoSuchType').count()", () -> g.V().hasLabel("Person", "NoSuchType").count().next());
    t("g.V().filter(hasLabel('Person')).count()", () -> g.V().filter(__.hasLabel("Person")).count().next());
    t("g.V().where(hasLabel('Person')).count()", () -> g.V().where(__.hasLabel("Person")).count().next());
    t("g.V().out().hasLabel('Person').count()      (the two Knows edges lead to one Person and one Employee)", () -> g.V().out().hasLabel("Person").count().next());
    t("g.V().out().has(T.label, 'Person').count()", () -> g.V().out().has(T.label, "Person").count().next());
    t("g.V().hasLabel('Person').out().hasLabel('Person').count()", () -> g.V().hasLabel("Person").out().hasLabel("Person").count().next());
    t("g.V().hasLabel('Person').as('a').hasLabel('Person').count()", () -> g.V().hasLabel("Person").as("a").hasLabel("Person").count().next());
    t("g.V().hasLabel('Person').hasLabel('Person').count()", () -> g.V().hasLabel("Person").hasLabel("Person").count().next());
    t("g.V().has('name', P.within('p','e')).hasLabel('Person').count()", () -> g.V().has("name", P.within("p", "e")).hasLabel("Person").count().next());
    t("g.V().label().groupCount()", () -> g.V().label().groupCount().next());
    t("g.V().hasLabel('Person').group().by(label).by(count())", () -> g.V().hasLabel("Person").group().by(T.label).by(__.count()).next());
    t("g.V().union(hasLabel('Person')).count()", () -> g.V().union(__.hasLabel("Person")).count().next());
    t("g.V().local(hasLabel('Person')).count()", () -> g.V().local(__.hasLabel("Person")).count().next());
    t("g.V().hasLabel('Person').in('Knows').count()", () -> g.V().hasLabel("Person").in("Knows").count().next());
    t("g.V().hasLabel('Employee').has('name','e').count()", () -> g.V().hasLabel("Employee").has("name", "e").count().next());
    graph.close(); System.exit(0);
  }
}
