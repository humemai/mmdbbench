// REMOVE WHEN: the gremlin-writes candidates are filed or dropped.
// GW CASES.jsonl OUT.jsonl WORKDIR tx|auto [timeoutSec]
// Per case and engine (tink = TinkerGraph, tinkr = TinkerGraph seeded in reverse order, arc = ArcadeGraph): reset, seed a tiny graph, read it back (start),
// run ONE write traversal (tx: commit on success, rollback on error; auto: nothing, the thread's own state is read back, then also from a second thread),
// read the whole graph back as sorted strings (ids never compared).
import com.arcadedb.gremlin.ArcadeGraph;
import com.google.gson.*;
import org.apache.tinkerpop.gremlin.jsr223.GremlinLangScriptEngine;
import org.apache.tinkerpop.gremlin.process.traversal.Traversal;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.structure.*;
import org.apache.tinkerpop.gremlin.tinkergraph.structure.TinkerGraph;

import javax.script.Bindings;
import javax.script.SimpleBindings;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

public class GW {
  static final Gson GS = new GsonBuilder().disableHtmlEscaping().create();
  static ExecutorService newEx() { return Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "q"); t.setDaemon(true); return t; }); }
  static ExecutorService ex2 = newEx();
  static boolean CMD;

  static class Eng {
    String name; Graph graph; GraphTraversalSource g; boolean rev; ExecutorService ex = newEx();
  }
  static Eng mk(String name, Graph gr, boolean rev) { Eng e = new Eng(); e.name = name; e.graph = gr; e.g = gr.traversal(); e.rev = rev; return e; }

  static Object jv(JsonElement e) {
    if (e.isJsonNull()) return null;
    if (e.isJsonArray()) { List<Object> l = new ArrayList<>(); for (JsonElement x : e.getAsJsonArray()) l.add(jv(x)); return l; }
    JsonPrimitive p = e.getAsJsonPrimitive();
    if (p.isBoolean()) return p.getAsBoolean();
    if (p.isNumber()) {
      String s = p.getAsString();
      if (s.contains(".") || s.contains("e") || s.contains("E")) return Double.valueOf(s);
      long l = Long.parseLong(s);
      return (l >= Integer.MIN_VALUE && l <= Integer.MAX_VALUE) ? (Object) Integer.valueOf((int) l) : (Object) Long.valueOf(l);
    }
    return p.getAsString();
  }

  static void seed(Graph g, JsonObject s, boolean rev) {
    List<JsonElement> vl = new ArrayList<>(), el = new ArrayList<>();
    s.getAsJsonArray("v").forEach(vl::add); s.getAsJsonArray("e").forEach(el::add);
    if (rev) { Collections.reverse(vl); Collections.reverse(el); }
    Map<Integer, Vertex> m = new HashMap<>();
    for (JsonElement x : vl) {
      JsonArray a = x.getAsJsonArray(); int uid = a.get(0).getAsInt();
      List<Object> kv = new ArrayList<>(Arrays.asList((Object) T.label, a.get(1).getAsString(), "uid", uid));
      for (Map.Entry<String, JsonElement> en : a.get(2).getAsJsonObject().entrySet()) { kv.add(en.getKey()); kv.add(jv(en.getValue())); }
      m.put(uid, g.addVertex(kv.toArray()));
    }
    for (JsonElement x : el) {
      JsonArray a = x.getAsJsonArray();
      List<Object> kv = new ArrayList<>(Arrays.asList((Object) "uid", a.get(0).getAsInt()));
      for (Map.Entry<String, JsonElement> en : a.get(4).getAsJsonObject().entrySet()) { kv.add(en.getKey()); kv.add(jv(en.getValue())); }
      m.get(a.get(2).getAsInt()).addEdge(a.get(1).getAsString(), m.get(a.get(3).getAsInt()), kv.toArray());
    }
  }

  static volatile boolean MULTI, META;
  static String props(Element el) {
    TreeMap<String, List<String>> m = new TreeMap<>();
    Iterator<? extends Property<Object>> it = el.properties();
    while (it.hasNext()) {
      Property<Object> p = it.next();
      String s = Gd.canon(p.value(), false, Gd.MULTI);
      if (p instanceof VertexProperty<Object> vp) {
        try {
          TreeSet<String> ms = new TreeSet<>();
          for (Iterator<Property<Object>> mi = vp.properties(); mi.hasNext(); ) { Property<Object> mp = mi.next(); ms.add(mp.key() + "=" + Gd.canon(mp.value(), false, Gd.MULTI)); }
          if (!ms.isEmpty()) { s += ms; META = true; }
        } catch (Throwable t) { s += "!meta-err"; }
      }
      m.computeIfAbsent(p.key(), k -> new ArrayList<>()).add(s);
    }
    StringBuilder sb = new StringBuilder();
    for (Map.Entry<String, List<String>> en : m.entrySet()) {
      List<String> l = en.getValue(); Collections.sort(l); if (l.size() > 1) MULTI = true;
      sb.append(en.getKey()).append('=').append(l.size() == 1 ? l.get(0) : l.toString()).append(';');
    }
    return sb.toString();
  }
  static String vfull(Vertex v) { return v.label() + "{" + props(v) + "}"; }
  static JsonArray arr(List<String> l) { JsonArray a = new JsonArray(); for (String s : l) a.add(s); return a; }

  static JsonObject readGraph(Eng e) {
    List<String> ns = new ArrayList<>(), es = new ArrayList<>(); MULTI = false; META = false;
    for (Vertex v : e.g.V().toList()) ns.add(vfull(v));
    for (Edge x : e.g.E().toList()) es.add(x.label() + "|" + vfull(x.outVertex()) + "|" + vfull(x.inVertex()) + "|" + props(x));
    Collections.sort(ns); Collections.sort(es);
    JsonObject o = new JsonObject(); o.add("nodes", arr(ns)); o.add("edges", arr(es)); if (MULTI) o.addProperty("multi", true); if (META) o.addProperty("meta", true); return o;
  }

  static String brief(Throwable t) {
    Throwable r = t; int d = 0;
    while (r.getCause() != null && r.getCause() != r && d++ < 12) r = r.getCause();
    String m = String.valueOf(r.getMessage()); int nl = m.indexOf('\n'); if (nl > 0) m = m.substring(0, nl);
    return r.getClass().getSimpleName() + ": " + (m.length() > 200 ? m.substring(0, 200) : m);
  }
  static void quietRollback(Graph graph) { try { if (graph.features().graph().supportsTransactions() && graph.tx().isOpen()) graph.tx().rollback(); } catch (Throwable ig) { } }

  static JsonObject exec(Eng e, JsonObject c, boolean tx, int tmo) {
    Callable<JsonObject> job = () -> run(e, c, tx, tmo);
    Future<JsonObject> f = e.ex.submit(job);
    try { return f.get(tmo * 3L, TimeUnit.SECONDS); }
    catch (TimeoutException te) {
      f.cancel(true); e.ex.shutdownNow(); e.ex = newEx();
      JsonObject o = new JsonObject(); o.addProperty("timeout", true); o.addProperty("ok", false); return o;
    } catch (Exception ex) { JsonObject o = new JsonObject(); o.addProperty("setup_err", brief(ex)); return o; }
  }

  static JsonObject run(Eng e, JsonObject c, boolean tx, int tmo) {
    JsonObject o = new JsonObject();
    Graph graph = e.graph; GraphTraversalSource g = e.g;
    boolean sup = graph.features().graph().supportsTransactions();
    try {
      quietRollback(graph);
      g.V().drop().iterate(); if (sup) graph.tx().commit();
      seed(graph, c.getAsJsonObject("seed"), e.rev); if (sup) graph.tx().commit();
      JsonArray pre = new JsonArray(); pre.add(g.V().count().next()); pre.add(g.E().count().next());
      o.add("pre", pre); o.add("start", readGraph(e)); if (sup) graph.tx().commit();
    } catch (Throwable t) { o.addProperty("setup_err", brief(t)); quietRollback(graph); return o; }
    String err = null; List<String> res = null; String term = CMD ? "toList" : c.get("term").getAsString();
    try {
      if (CMD && e.name.equals("arc")) {
        com.arcadedb.database.Database db = (com.arcadedb.database.Database) ((ArcadeGraph) graph).getDatabase();
        int n = 0;
        try (com.arcadedb.query.sql.executor.ResultSet rs = db.command("gremlin", c.get("q").getAsString())) { while (rs.hasNext()) { rs.next(); n++; } }
        res = List.of("n:" + n);
      } else {
        Bindings b = new SimpleBindings(); b.put("g", g);
        Object r = new GremlinLangScriptEngine().eval(c.get("q").getAsString(), b);
        Traversal<?, ?> t = (Traversal<?, ?>) r;
        switch (term) {
          case "iterate" -> t.iterate();
          case "hasNext" -> res = List.of("b:" + t.hasNext());
          case "next" -> res = List.of(Gd.canon(t.next(), false, Gd.MULTI));
          default -> { res = new ArrayList<>(); for (Object x : t.toList()) res.add(Gd.canon(x, false, Gd.MULTI)); Collections.sort(res); if (CMD) res = List.of("n:" + res.size()); }
        }
      }
      if (tx && sup) graph.tx().commit();
    } catch (Throwable t) {
      err = brief(t);
      if (tx) { try { if (sup && graph.tx().isOpen()) graph.tx().rollback(); } catch (Throwable ig) { err += " [rollback-failed: " + brief(ig) + "]"; } }
    }
    o.addProperty("ok", err == null); if (err != null) o.addProperty("err", err); if (res != null) o.add("res", arr(res));
    boolean txAfter = false; try { txAfter = sup && graph.tx().isOpen(); } catch (Throwable ig) { }
    o.addProperty("txAfter", txAfter);
    try { o.add("graph", readGraph(e)); } catch (Throwable t) { o.addProperty("rb_err", brief(t)); }
    if (!tx && sup) {
      try { o.add("g2", ex2.submit(() -> { try { return readGraph(e); } finally { quietRollback(graph); } }).get(tmo, TimeUnit.SECONDS)); }
      catch (Throwable t) { o.addProperty("g2_err", brief(t)); }
    }
    quietRollback(graph);
    return o;
  }

  public static void main(String[] a) throws Exception {
    boolean tx = a[3].equals("tx"); CMD = a[3].equals("cmd"); int tmo = a.length > 4 ? Integer.parseInt(a[4]) : 10; String work = a[2];
    Eng tink = mk("tink", TinkerGraph.open(), false), tinkr = mk("tinkr", TinkerGraph.open(), true);
    Gd.rmrf(new Gd.Path0(work + "/arc"));
    Eng arc = mk("arc", ArcadeGraph.open(work + "/arc"), false);
    Eng[] es = {tink, tinkr, arc};
    for (Eng e : new Eng[]{tink, arc}) { var vf = e.graph.features().vertex(); System.out.println("FEATURES " + e.name + " multiProperties=" + vf.supportsMultiProperties() + " metaProperties=" + vf.supportsMetaProperties() + " userSuppliedIds=" + vf.supportsUserSuppliedIds() + " tx=" + e.graph.features().graph().supportsTransactions() + " threadedTx=" + e.graph.features().graph().supportsThreadedTransactions()); }
    List<String> lines = Files.readAllLines(Paths.get(a[0]));
    try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(Paths.get(a[1]), StandardCharsets.UTF_8))) {
      int n = 0; long t0 = System.currentTimeMillis();
      for (String l : lines) {
        if (l.isBlank()) continue;
        JsonObject c = JsonParser.parseString(l).getAsJsonObject(); JsonObject o = new JsonObject();
        for (String k : new String[]{"id", "kind", "q", "term"}) o.add(k, c.get(k));
        for (Eng e : es) o.add(e.name, exec(e, c, tx, tmo));
        out.println(GS.toJson(o));
        if (++n % 250 == 0) { System.out.println(n + " cases, " + (System.currentTimeMillis() - t0) / 1000 + " s"); out.flush(); }
      }
    }
    System.out.println("done"); System.exit(0);
  }
}
