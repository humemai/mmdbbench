import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.database.RID;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.structure.*;
import java.util.*;
import java.util.concurrent.Callable;

public class Probe2 {
  static void t(String name, Callable<Object> c) {
    try { System.out.println(name + " -> " + c.call()); }
    catch (Throwable e) { Throwable x = e; while (x.getCause() != null) x = x.getCause(); System.out.println(name + " -> EXC " + x.getClass().getSimpleName() + ": " + String.valueOf(x.getMessage()).split("\n")[0]); }
  }
  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/probe2");
    Vertex v1 = graph.addVertex(T.label, "P", "n", 1), v2 = graph.addVertex(T.label, "P", "n", 2);
    Edge e = v1.addEdge("K", v2);
    graph.tx().commit();
    GraphTraversalSource g = graph.traversal();
    Object vid = v1.id(); Object eid = e.id();
    System.out.println("v1.id()=" + vid + " (" + vid.getClass().getSimpleName() + ") e.id()=" + eid);
    t("g.V(vid).count()", () -> g.V(vid).count().next());
    t("g.V(RID obj)", () -> g.V(new RID("#1:0")).count().next());
    t("g.V('1:0')", () -> g.V("1:0").count().next());
    t("g.V('#1:99')", () -> g.V("#1:99").count().next());
    t("g.V('#999:0')", () -> g.V("#999:0").count().next());
    t("g.V('#1:-1')", () -> g.V("#1:-1").count().next());
    t("g.V('#-1:0')", () -> g.V("#-1:0").count().next());
    t("g.V('#1:0:0')", () -> g.V("#1:0:0").count().next());
    t("g.V(' #1:0 ')", () -> g.V(" #1:0 ").count().next());
    t("g.V(eid) (an edge id given to V)", () -> g.V(eid).count().next());
    t("g.E(vid) (a vertex id given to E)", () -> g.E(vid).count().next());
    t("g.E(eid)", () -> g.E(eid).count().next());
    t("g.V(v1)", () -> g.V(v1).count().next());
    t("g.V(v1, v2)", () -> g.V(v1, v2).count().next());
    t("g.V(v1, v1)", () -> g.V(v1, v1).count().next());
    t("g.V(List.of(vid))", () -> g.V(List.of(vid)).count().next());
    t("g.V(1L)", () -> g.V(1L).count().next());
    t("g.V(new Object())", () -> g.V(new Object()).count().next());
    t("g.V('abc')", () -> g.V("abc").count().next());
    t("g.V('#abc:def')", () -> g.V("#abc:def").count().next());
    t("g.V((Object) null)", () -> g.V((Object) null).count().next());
    t("g.V(vid).V(vid2)", () -> g.V(vid).V(v2.id()).count().next());
    t("g.V().hasId(vid)", () -> g.V().hasId(vid).count().next());
    t("g.V().hasId('abc')", () -> g.V().hasId("abc").count().next());
    t("g.V().hasId(1)", () -> g.V().hasId(1).count().next());
    t("g.V().hasId(v1)", () -> g.V().hasId(v1).count().next());
    t("g.V().hasId(new RID('#1:0'))", () -> g.V().hasId(new RID("#1:0")).count().next());
    t("g.V().hasId(within(vid, '#1:1'))", () -> g.V().hasId(org.apache.tinkerpop.gremlin.process.traversal.P.within(vid, "#1:1")).count().next());
    t("g.V().has(T.id, vid)", () -> g.V().has(T.id, vid).count().next());
    t("g.V().has(T.id, eid)", () -> g.V().has(T.id, eid).count().next());
    t("g.E().hasId(eid)", () -> g.E().hasId(eid).count().next());
    t("g.E().hasId(vid)", () -> g.E().hasId(vid).count().next());
    t("g.V().id().toList()", () -> g.V().id().toList());
    t("g.E().id().toList()", () -> g.E().id().toList());
    t("g.V().label().toList()", () -> g.V().label().toList());
    t("g.V(vid).property('x',1).values('x')", () -> { Object r = g.V(vid).property("x", 1).values("x").toList(); graph.tx().commit(); return r; });
    t("g.V(vid).id() after property", () -> g.V(vid).id().toList());
    t("g.V(vid).outE().id()", () -> g.V(vid).outE().id().toList());
    t("g.V(vid).outE().inV().id()", () -> g.V(vid).outE().inV().id().toList());
    t("g.V(vid).outE().outV().id()", () -> g.V(vid).outE().outV().id().toList());
    t("g.E(eid).bothV().id()", () -> g.E(eid).bothV().id().toList());
    t("g.E(eid).properties()", () -> g.E(eid).properties().toList());
    t("g.E(eid).label()", () -> g.E(eid).label().toList());
    t("v1.equals(g.V(vid).next())", () -> v1.equals(g.V(vid).next()));
    t("e.equals(g.E(eid).next())", () -> e.equals(g.E(eid).next()));
    t("v1.hashCode()==g.V(vid).next().hashCode()", () -> v1.hashCode() == g.V(vid).next().hashCode());
    t("g.V(vid).next().equals(v1) via set", () -> new HashSet<>(Arrays.asList(v1, g.V(vid).next())).size());
    t("g.V(vid).outE().toSet size", () -> g.V(vid).outE().toSet().size());
    t("g.V(vid).drop() then g.V(vid)", () -> { g.V(vid).drop().iterate(); graph.tx().commit(); return g.V(vid).count().next(); });
    t("after: g.E(eid).count()", () -> g.E(eid).count().next());
    t("after: g.V().count()", () -> g.V().count().next());
    t("after: g.V(v2.id()).inE().count()", () -> g.V(v2.id()).inE().count().next());
    t("after: g.V(v2.id()).in().count()", () -> g.V(v2.id()).in().count().next());
    t("after: v1.property('n')", () -> v1.property("n"));
    t("after: v1.value('n')", () -> v1.value("n"));
    t("after: v1.edges(OUT)", () -> { List<Object> l = new ArrayList<>(); v1.edges(Direction.OUT).forEachRemaining(l::add); return l; });
    t("after: e.outVertex()", () -> e.outVertex());
    t("after: e.value('x')", () -> e.keys());
    t("after: v1.remove() again", () -> { v1.remove(); return "ok"; });
    graph.close(); System.exit(0);
  }
}
