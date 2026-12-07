// REMOVE WHEN: the Gremlin drop-then-use candidate of 2026-10-17 is filed or dropped.
import com.arcadedb.gremlin.ArcadeGraph;
import org.apache.tinkerpop.gremlin.jsr223.GremlinLangScriptEngine;
import org.apache.tinkerpop.gremlin.process.traversal.Traversal;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.structure.*;
import org.apache.tinkerpop.gremlin.tinkergraph.structure.TinkerGraph;
import javax.script.SimpleBindings;
import java.io.File;
import java.util.*;

/**
 * GremlinDropThenUse DIR: each traversal drops an element in sideEffect() and then keeps using it. Run on ArcadeDB
 * (ArcadeGraph, committed through graph.tx()) and on TinkerGraph, starting from vertices uid 1 and 2 and an edge
 * uid 101 from 1 to 2; prints the answer and the whole graph afterwards.
 */
public class GremlinDropThenUse {
  static void close(Graph graph) { try { if (graph.features().graph().supportsTransactions() && graph.tx().isOpen()) graph.tx().rollback(); } catch (Throwable ignored) { } }
  static void commit(Graph graph) { if (graph.features().graph().supportsTransactions()) graph.tx().commit(); }
  static String err(Throwable t) { return t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0].replaceAll("#\\d+:\\d+", "#R"); }

  static String state(Graph graph) {
    final GraphTraversalSource g = graph.traversal();
    try {
      final List<Object> vs = g.V().values("uid").order().toList();
      final List<String> es = new ArrayList<>();
      for (final Edge e : g.E().toList()) {
        String o, i;
        try { o = String.valueOf((Object) e.outVertex().value("uid")); } catch (Throwable t) { o = "<" + t.getClass().getSimpleName() + ">"; }
        try { i = String.valueOf((Object) e.inVertex().value("uid")); } catch (Throwable t) { i = "<" + t.getClass().getSimpleName() + ">"; }
        es.add(e.label() + " " + o + "->" + i);
      }
      Collections.sort(es);
      return "vertices " + vs + ", edges " + es;
    } catch (Throwable t) { return "reading the graph fails: " + err(t); }
    finally { close(graph); }
  }

  static void seed(Graph graph, boolean withEdge) {
    final GraphTraversalSource g = graph.traversal();
    g.E().drop().iterate(); g.V().drop().iterate(); commit(graph);
    final Vertex v1 = g.addV("n").property("uid", 1).next(), v2 = g.addV("n").property("uid", 2).next();
    if (withEdge) v1.addEdge("e", v2, "uid", 101);
    commit(graph);
  }

  static String run(Graph graph, String q, boolean withEdge) {
    seed(graph, withEdge);
    String out;
    try {
      final SimpleBindings b = new SimpleBindings(); b.put("g", graph.traversal());
      final List<?> res = ((Traversal<?, ?>) new GremlinLangScriptEngine().eval(q, b)).toList();
      commit(graph);
      out = "ok " + res;
    } catch (Throwable t) { close(graph); out = "error " + err(t); }
    return out + " | afterwards " + state(graph);
  }

  public static void main(String[] a) throws Exception {
    final Graph arc = ArcadeGraph.open(new File(a[0], "arc").getPath());
    final Graph tink = TinkerGraph.open();
    final String addE = "g.V().has('uid', 1).sideEffect(__.drop()).addE('r').to(__.V().has('uid', 2))";
    final String[][] qs = {
        { addE, "two vertices" }, { addE, "two vertices and edge 101" },
        { "g.V().has('uid', 1).sideEffect(__.drop()).valueMap('uid')", "two vertices and edge 101" },
        { "g.E().has('uid', 101).sideEffect(__.drop()).inV().values('uid')", "two vertices and edge 101" },
        { "g.V().has('uid', 1).sideEffect(__.drop()).property('k', 1)", "two vertices and edge 101" } };
    for (final String[] q : qs)
      for (final Graph graph : new Graph[] { arc, tink })
        System.out.println("RESULT " + (graph == arc ? "ArcadeDB" : "TinkerGraph") + " | start: " + q[1] + " | " + q[0] + " | " + run(graph, q[0], q[1].contains("edge")));
    // the first traversal on two vertices, then every vertex dropped
    for (final Graph graph : new Graph[] { arc, tink }) {
      run(graph, addE, false);
      String after;
      try { graph.traversal().V().drop().iterate(); commit(graph); after = "ok"; } catch (Throwable t) { close(graph); after = "error " + err(t); }
      System.out.println("RESULT " + (graph == arc ? "ArcadeDB" : "TinkerGraph") + " | start: two vertices | " + addE + ", then g.V().drop() | " + after + " | afterwards " + state(graph));
    }
    arc.close(); System.exit(0);
  }

}
