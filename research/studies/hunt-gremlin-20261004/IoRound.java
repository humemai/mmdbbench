import com.arcadedb.gremlin.ArcadeGraph;
import org.apache.tinkerpop.gremlin.structure.*;
import org.apache.tinkerpop.gremlin.structure.io.IoCore;
import org.apache.tinkerpop.gremlin.tinkergraph.structure.TinkerGraph;
import java.math.BigDecimal;
import java.util.*;

public class IoRound {
  static void build(Graph g) {
    Vertex a = g.addVertex(T.label, "person", "name", "a", "age", 29, "score", 1.5, "big", 9007199254740993L, "flag", true, "f", 0.1f);
    Vertex b = g.addVertex(T.label, "person", "name", "b", "age", 30);
    Vertex c = g.addVertex(T.label, "software", "name", "c");
    Vertex d = g.addVertex(T.label, "person", "name", "d \"quoted\" <x> & y");
    a.addEdge("knows", b, "w", 0.5, "since", 2020); a.addEdge("knows", b, "w", 1.0); b.addEdge("knows", b, "w", 2.0);
    a.addEdge("created", c, "w", 0.4); d.addEdge("created", c);
    if (g instanceof ArcadeGraph) g.tx().commit();
  }
  static String dump(Graph g) {
    List<String> out = new ArrayList<>();
    g.vertices().forEachRemaining(v -> { List<String> ps = new ArrayList<>(); v.properties().forEachRemaining(p -> ps.add(p.key() + "=" + p.value() + ":" + p.value().getClass().getSimpleName())); Collections.sort(ps); out.add("V " + v.label() + ps); });
    g.edges().forEachRemaining(e -> { List<String> ps = new ArrayList<>(); e.properties().forEachRemaining(p -> ps.add(p.key() + "=" + p.value() + ":" + p.value().getClass().getSimpleName())); Collections.sort(ps);
      out.add("E " + e.label() + " " + e.outVertex().value("name") + "->" + e.inVertex().value("name") + ps); });
    Collections.sort(out);
    return String.join("\n    ", out);
  }
  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    String[] fmts = { "graphson", "graphml", "gryo" };
    for (String f : fmts) {
      try {
        TinkerGraph t = TinkerGraph.open(); build(t);
        var b3 = switch (f) { case "graphson" -> IoCore.graphson(); case "graphml" -> IoCore.graphml(); default -> IoCore.gryo(); };
        t.io(b3).writeGraph(a[0] + "/tg." + f);
        TinkerGraph t2 = TinkerGraph.open();
        var b4 = switch (f) { case "graphson" -> IoCore.graphson(); case "graphml" -> IoCore.graphml(); default -> IoCore.gryo(); };
        t2.io(b4).readGraph(a[0] + "/tg." + f);
        System.out.println("TinkerGraph " + f + " baseline: " + (dump(t).equals(dump(t2)) ? "identical" : "differs (types)"));
      } catch (Throwable e) { Throwable c = e; while (c.getCause() != null) c = c.getCause(); System.out.println("TinkerGraph " + f + " baseline: EXC " + c); }
      for (String srcKind : new String[] { "arcade" }) {
        try {
          ArcadeGraph src = ArcadeGraph.open(a[0] + "/io-src-" + f);
          build(src);
          String file = a[0] + "/export." + f;
          var builder = switch (f) { case "graphson" -> IoCore.graphson(); case "graphml" -> IoCore.graphml(); case "gryo" -> IoCore.gryo(); default -> IoCore.gryo(); };
          src.io(builder).writeGraph(file);
          String before = dump(src);
          ArcadeGraph dst = ArcadeGraph.open(a[0] + "/io-dst-" + f);
          var builder2 = switch (f) { case "graphson" -> IoCore.graphson(); case "graphml" -> IoCore.graphml(); case "gryo" -> IoCore.gryo(); default -> IoCore.gryo(); };
          dst.io(builder2).readGraph(file);
          dst.tx().commit();
          String after = dump(dst);
          System.out.println("== " + f + ": " + (before.equals(after) ? "round trip identical" : "ROUND TRIP DIFFERS"));
          if (!before.equals(after)) { System.out.println("  before:\n    " + before + "\n  after:\n    " + after); }
          // TinkerGraph baseline
          TinkerGraph t = TinkerGraph.open(); build(t);
          var b3 = switch (f) { case "graphson" -> IoCore.graphson(); case "graphml" -> IoCore.graphml(); case "gryo" -> IoCore.gryo(); default -> IoCore.gryo(); };
          t.io(b3).writeGraph(a[0] + "/tg." + f);
          TinkerGraph t2 = TinkerGraph.open();
          var b4 = switch (f) { case "graphson" -> IoCore.graphson(); case "graphml" -> IoCore.graphml(); case "gryo" -> IoCore.gryo(); default -> IoCore.gryo(); };
          t2.io(b4).readGraph(a[0] + "/tg." + f);
          String tb = dump(t), ta = dump(t2);
          System.out.println("   TinkerGraph baseline: " + (tb.equals(ta) ? "identical" : "differs"));
          if (!tb.equals(ta)) System.out.println("  tinker after:\n    " + ta);
          src.close(); dst.close();
        } catch (Throwable e) { Throwable c = e; while (c.getCause() != null) c = c.getCause(); System.out.println("== " + f + ": EXC " + c); }
      }
    }
    System.exit(0);
  }
}
