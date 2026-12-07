import com.arcadedb.gremlin.ArcadeGraph;
import org.apache.tinkerpop.gremlin.jsr223.*;
import org.apache.tinkerpop.gremlin.process.traversal.Traversal;
import org.apache.tinkerpop.gremlin.process.traversal.Path;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.structure.*;
import org.apache.tinkerpop.gremlin.tinkergraph.structure.TinkerGraph;
import javax.script.SimpleBindings;
import java.io.File;
import java.math.BigDecimal;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

public class Diff {
  static int dbN = 0;
  static boolean sortLists = false;
  static String root;

  static void build(Graph g) {
    Vertex[] p = new Vertex[7];
    Object[][] props = {
        {"n", 1, "name", "marko", "age", 29, "score", 1.5, "val", 1},
        {"n", 2, "name", "vadas", "age", 27, "score", 2.5, "val", 1L},
        {"n", 3, "name", "josh", "age", 32, "val", 1.0d},
        {"n", 4, "name", "peter", "age", 35, "score", 0.5, "val", "1"},
        {"n", 5, "name", "lonely", "val", new BigDecimal("1")},
        {"n", 6, "name", "Marko", "age", 29L, "score", 2.5f, "val", true},
    };
    for (int i = 0; i < 6; i++) {
      Object[] kv = new Object[props[i].length + 2];
      kv[0] = T.label; kv[1] = "person";
      System.arraycopy(props[i], 0, kv, 2, props[i].length);
      p[i + 1] = g.addVertex(kv);
    }
    Vertex s1 = g.addVertex(T.label, "software", "n", 10, "name", "lop", "lang", "java");
    Vertex s2 = g.addVertex(T.label, "software", "n", 11, "name", "ripple", "lang", "java");
    Vertex s3 = g.addVertex(T.label, "software", "n", 12, "name", "tink", "lang", "go");
    p[1].addEdge("knows", p[2], "w", 0.5, "e", 1);
    p[1].addEdge("knows", p[3], "w", 1.0, "e", 2);
    p[1].addEdge("knows", p[3], "w", 2.0, "e", 3);
    p[2].addEdge("knows", p[2], "w", 3.0, "e", 4);
    p[4].addEdge("knows", p[1], "w", 4.0, "e", 5);
    p[1].addEdge("created", s1, "w", 0.4, "e", 6);
    p[3].addEdge("created", s1, "w", 0.4, "e", 7);
    p[3].addEdge("created", s2, "w", 1.0, "e", 8);
    p[4].addEdge("created", s2, "w", 0.2, "e", 9);
    p[3].addEdge("knows", p[4], "e", 10);
    p[6].addEdge("created", s3, "w", 1.0, "e", 11);
    if (g instanceof ArcadeGraph) g.tx().commit();
  }

  static String num(Object o) { return o + ":" + o.getClass().getSimpleName(); }

  static String norm(Object o, boolean types) {
    if (o == null) return "null";
    if (o instanceof Vertex v) return "v[" + v.label() + "#" + (v.keys().contains("n") ? v.value("n") : "?") + "]";
    if (o instanceof Edge e) return "e[" + e.label() + "#" + (e.keys().contains("e") ? e.value("e") : "?") + "]";
    if (o instanceof VertexProperty<?> vp) return "vp[" + vp.key() + "=" + norm(vp.value(), types) + "]";
    if (o instanceof Property<?> pr) return pr.isPresent() ? "p[" + pr.key() + "=" + norm(pr.value(), types) + "]" : "p[empty]";
    if (o instanceof Path pa) {
      StringBuilder sb = new StringBuilder("path(");
      for (Object x : pa.objects()) sb.append(norm(x, types)).append(',');
      return sb + ")" + pa.labels();
    }
    if (o instanceof Map<?, ?> m) {
      List<String> es = new ArrayList<>();
      for (Map.Entry<?, ?> e : m.entrySet()) {
        if (e.getKey() == T.id) { es.add("T.id"); continue; }
        es.add(norm(e.getKey(), types) + "=" + norm(e.getValue(), types));
      }
      if (!(m instanceof LinkedHashMap) || true) Collections.sort(es);
      return "{" + String.join(", ", es) + "}";
    }
    if (o instanceof Collection<?> c) {
      List<String> es = new ArrayList<>();
      for (Object x : c) es.add(norm(x, types));
      if (o instanceof Set || sortLists) Collections.sort(es);
      return (o instanceof Set ? "set" : "list") + es;
    }
    if (o instanceof Number n) return types ? num(o) : (o instanceof Double || o instanceof Float || o instanceof BigDecimal ? String.valueOf(n.doubleValue()) : String.valueOf(n.longValue()));
    if (o instanceof String s) return "'" + s + "'";
    return o.getClass().getSimpleName() + ":" + o;
  }

  static List<String> dump(Graph g, boolean arcade) {
    StringBuilder sb = new StringBuilder();
    List<String> vs = new ArrayList<>();
    g.vertices().forEachRemaining(v -> {
      List<String> ps = new ArrayList<>();
      v.properties().forEachRemaining(pp -> ps.add(pp.key() + "=" + norm(pp.value(), true)));
      Collections.sort(ps);
      vs.add(v.label() + ps);
    });
    Collections.sort(vs);
    List<String> es = new ArrayList<>();
    g.edges().forEachRemaining(e -> {
      List<String> ps = new ArrayList<>();
      e.properties().forEachRemaining(pp -> ps.add(pp.key() + "=" + norm(pp.value(), true)));
      Collections.sort(ps);
      es.add(e.label() + "(" + norm(e.outVertex(), true) + "->" + norm(e.inVertex(), true) + ")" + ps);
    });
    Collections.sort(es);
    List<String> all = new ArrayList<>(); for (String x : vs) all.add("V " + x); for (String x : es) all.add("E " + x); return all;
  }

  static Object run(GremlinLangScriptEngine eng, GraphTraversalSource g, String q, boolean arcade) throws Exception {
    ExecutorService ex = Executors.newSingleThreadExecutor();
    Future<Object> f = ex.submit(() -> {
      SimpleBindings b = new SimpleBindings();
      b.put("g", g);
      Object r = eng.eval(q, b);
      Object out;
      if (r instanceof Traversal<?, ?> t) out = t.toList();
      else out = r;
      if (arcade) g.getGraph().tx().commit();
      return out;
    });
    try {
      return f.get(30, TimeUnit.SECONDS);
    } catch (TimeoutException t) {
      return "HANG";
    } catch (ExecutionException e) {
      Throwable c = e;
      while (c.getCause() != null) c = c.getCause();
      return "EXC " + c.getClass().getSimpleName();
    } finally { ex.shutdownNow(); }
  }

  static boolean gavOn = false;
  static void maybeGav(ArcadeGraph g) {
    if (!gavOn) return;
    com.arcadedb.graph.olap.GraphAnalyticalView.builder((com.arcadedb.database.Database) g.getDatabase()).withVertexTypes("person", "software").withEdgeTypes("knows", "created").build();
  }
  static List<String> ddl = new ArrayList<>();
  static ArcadeGraph newArcade() {
    String dir = root + "/db" + (dbN++);
    com.arcadedb.utility.FileUtils.deleteRecursively(new File(dir));
    ArcadeGraph g = ArcadeGraph.open(dir);
    for (String d : ddl) g.getDatabase().command("sql", d).close();
    return g;
  }

  public static void main(String[] a) throws Exception {
    root = a[0];
    java.util.logging.LogManager.getLogManager().reset();
    List<String> lines = Files.readAllLines(Paths.get(a[1]));
    GremlinLangScriptEngine eng = new GremlinLangScriptEngine();
    ArcadeGraph ag = newArcade(); TinkerGraph tg = TinkerGraph.open();
    build(ag); build(tg); maybeGav(ag);
    int same = 0, loose = 0, diff = 0;
    for (String line : lines) {
      line = line.trim();
      if (line.isEmpty() || line.startsWith("#")) continue;
      if (line.equals("%GAV")) { gavOn = true; ag.close(); ag = newArcade(); tg = TinkerGraph.open(); build(ag); build(tg); maybeGav(ag); continue; }
      if (line.startsWith("%")) { ddl.add(line.substring(1)); ag.close(); ag = newArcade(); tg = TinkerGraph.open(); build(ag); build(tg); maybeGav(ag); continue; }
      boolean write = line.startsWith("!");
      if (write) line = line.substring(1);
      Graph ga = ag, gt = tg;
      if (write) { ag.close(); ag = newArcade(); tg = TinkerGraph.open(); build(ag); build(tg); maybeGav(ag); }
      Object ra = run(eng, ag.traversal(), line, true);
      Object rt = run(eng, tg.traversal(), line, false);
      String sa = ra instanceof String s && (s.startsWith("EXC") || s.equals("HANG")) ? (String) ra : norm(ra, true);
      String st = rt instanceof String s2 && (s2.startsWith("EXC") || s2.equals("HANG")) ? (String) rt : norm(rt, true);
      sortLists = !line.contains("order(") && !line.contains("limit") && !line.contains("range") && !line.contains("tail") && !line.contains("skip") && !line.contains("sample");
      String la = sa, lt = st;
      if (!(ra instanceof String)) la = norm(ra, false);
      if (!(rt instanceof String)) lt = norm(rt, false);
      // unordered compare: sort top-level list
      if (ra instanceof List<?> l1 && rt instanceof List<?> l2 && sortLists) {
        List<String> x = new ArrayList<>(), y = new ArrayList<>(), x2 = new ArrayList<>(), y2 = new ArrayList<>();
        for (Object o : l1) { x.add(norm(o, true)); x2.add(norm(o, false)); }
        for (Object o : l2) { y.add(norm(o, true)); y2.add(norm(o, false)); }
        Collections.sort(x); Collections.sort(y); Collections.sort(x2); Collections.sort(y2);
        sa = x.toString(); st = y.toString(); la = x2.toString(); lt = y2.toString();
      }
      String state = "";
      if (write) {
        List<String> da = dump(ag, true), dt = dump(tg, false);
        if (!da.equals(dt)) {
          List<String> onlyA = new ArrayList<>(da); for (String x : dt) onlyA.remove(x);
          List<String> onlyB = new ArrayList<>(dt); for (String x : da) onlyB.remove(x);
          state = "\n   STATE only-ARCADE: " + onlyA + "\n   STATE only-TINKER: " + onlyB;
        }
      }
      if (sa.equals(st) && state.isEmpty()) same++;
      else if (la.equals(lt) && state.isEmpty()) { loose++; System.out.println("TYPE-DIFF " + line + "\n   ARCADE: " + sa + "\n   TINKER: " + st); }
      else { diff++; System.out.println("DIFF " + line + "\n   ARCADE: " + sa + "\n   TINKER: " + st + state); }
    }
    System.out.println("SUMMARY same=" + same + " typeonly=" + loose + " diff=" + diff);
    ag.close();
    System.exit(0);
  }
}
