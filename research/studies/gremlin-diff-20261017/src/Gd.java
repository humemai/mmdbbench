// REMOVE WHEN: the gremlin-diff candidates are filed or dropped.
// Gd DATA.tsv QUERIES.tsv OUT.jsonl WORKDIR [timeoutSec]
// Loads the same graph into TinkerGraph, ArcadeDB (schemaless, "arc") and ArcadeDB (declared property types + indexes, "arcx"),
// runs every query string (gremlin-lang, GremlinLangScriptEngine) on all three, writes one JSON line per query with normalized results.
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.database.Database;
import com.arcadedb.graph.olap.GraphAnalyticalView;
import com.arcadedb.schema.Schema;
import com.arcadedb.schema.Type;
import org.apache.tinkerpop.gremlin.jsr223.GremlinLangScriptEngine;
import org.apache.tinkerpop.gremlin.process.traversal.Path;
import org.apache.tinkerpop.gremlin.process.traversal.Traversal;
import org.apache.tinkerpop.gremlin.structure.*;
import org.apache.tinkerpop.gremlin.tinkergraph.structure.TinkerGraph;

import javax.script.Bindings;
import javax.script.SimpleBindings;
import java.io.*;
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.MathContext;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;

public class Gd {
  static final int MULTI = 0, ORD = 1, ORDMAP = 2;

  static String uid(Element e) {
    try {
      Property<Object> p = e.property("uid");
      return p.isPresent() ? String.valueOf(p.value()) : "?";
    } catch (Throwable t) { return "?"; }
  }

  static String num(Number n, boolean strict) {
    if (n instanceof Double || n instanceof Float || n instanceof BigDecimal) {
      double d = n.doubleValue();
      String s;
      if (Double.isNaN(d)) s = "NaN";
      else if (Double.isInfinite(d)) s = d > 0 ? "Inf" : "-Inf";
      else s = new BigDecimal(d).round(new MathContext(9)).stripTrailingZeros().toPlainString();
      return (strict ? (n instanceof Float ? "f:" : n instanceof BigDecimal ? "bd:" : "d:") : "d:") + s;
    }
    String v = n instanceof BigInteger ? n.toString() : String.valueOf(n.longValue());
    return (strict ? n.getClass().getSimpleName().charAt(0) + ":" : "i:") + v;
  }

  static String canon(Object o, boolean strict, int mode) {
    if (o == null) return "null";
    if (o instanceof VertexProperty<?> vp) return "vp(" + vp.key() + "=" + canon(vp.value(), strict, mode) + ")";
    if (o instanceof Vertex v) return "v(" + uid(v) + ":" + v.label() + ")";
    if (o instanceof Edge e) return "e(" + uid(e) + ":" + e.label() + ":" + uid(e.outVertex()) + ">" + uid(e.inVertex()) + ")";
    if (o instanceof Property<?> p) return "p(" + p.key() + "=" + canon(p.value(), strict, mode) + ")";
    if (o instanceof Path p) {
      StringBuilder sb = new StringBuilder("path[");
      List<Object> objs = p.objects();
      List<Set<String>> labs = p.labels();
      for (int i = 0; i < objs.size(); i++) {
        if (i > 0) sb.append(',');
        sb.append(canon(objs.get(i), strict, mode));
        TreeSet<String> ls = new TreeSet<>();
        for (String l : labs.get(i)) if (!l.startsWith("~") && !l.startsWith("^")) ls.add(l);
        if (!ls.isEmpty()) sb.append('@').append(ls);
      }
      return sb.append(']').toString();
    }
    if (o instanceof Map.Entry<?, ?> en) return "(" + canon(en.getKey(), strict, mode) + "->" + canon(en.getValue(), strict, mode) + ")";
    if (o instanceof Map<?, ?> m) {
      List<String> parts = new ArrayList<>();
      for (Map.Entry<?, ?> en : m.entrySet()) {
        if (en.getKey() == org.apache.tinkerpop.gremlin.structure.T.id) continue;   // ids differ between engines
        parts.add(canon(en.getKey(), strict, mode) + "=>" + canon(en.getValue(), strict, mode));
      }
      if (mode != ORDMAP) Collections.sort(parts);
      return "{" + String.join(";", parts) + "}";
    }
    if (o instanceof Collection<?> c) {
      List<String> parts = new ArrayList<>();
      for (Object x : c) parts.add(canon(x, strict, mode));
      if (mode == MULTI || o instanceof Set) Collections.sort(parts);
      return "[" + String.join(",", parts) + "]";
    }
    if (o instanceof java.util.Date || o instanceof java.time.temporal.TemporalAccessor) {
      long ms; try {
        ms = o instanceof java.util.Date d ? d.getTime() : o instanceof java.time.OffsetDateTime x ? x.toInstant().toEpochMilli() : o instanceof java.time.ZonedDateTime x ? x.toInstant().toEpochMilli()
            : o instanceof java.time.Instant x ? x.toEpochMilli() : o instanceof java.time.LocalDateTime x ? x.toInstant(java.time.ZoneOffset.UTC).toEpochMilli() : Long.MIN_VALUE;
      } catch (RuntimeException ex) { ms = Long.MIN_VALUE; }
      return (strict ? o.getClass().getSimpleName() + ":" : "dt:") + (ms == Long.MIN_VALUE ? o.toString() : String.valueOf(ms));
    }
    if (o instanceof Number n) return num(n, strict);
    if (o instanceof String s) return "s:" + s;
    if (o instanceof Boolean b) return "b:" + b;
    if (o instanceof Enum<?> e) return e.getDeclaringClass().getSimpleName() + "." + e.name();
    return o.getClass().getSimpleName() + ":" + o;
  }

  static String esc(String s) {
    StringBuilder sb = new StringBuilder("\"");
    for (char ch : s.toCharArray()) {
      switch (ch) {
        case '"' -> sb.append("\\\"");
        case '\\' -> sb.append("\\\\");
        case '\n' -> sb.append("\\n");
        case '\r' -> sb.append("\\r");
        case '\t' -> sb.append("\\t");
        default -> { if (ch < 0x20) sb.append(String.format("\\u%04x", (int) ch)); else sb.append(ch); }
      }
    }
    return sb.append('"').toString();
  }

  static String sha(String s) throws Exception {
    byte[] h = MessageDigest.getInstance("SHA-1").digest(s.getBytes(StandardCharsets.UTF_8));
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < 8; i++) sb.append(String.format("%02x", h[i]));
    return sb.toString();
  }

  static String trunc(String s) { return s.length() > 2500 ? s.substring(0, 2500) + "...(" + s.length() + ")" : s; }

  static void load(Graph g, List<String[]> rows) {
    Map<Integer, Vertex> vs = new HashMap<>();
    for (String[] r : rows) {
      List<Object> kv = new ArrayList<>();
      if (r[0].equals("V")) {
        kv.add(org.apache.tinkerpop.gremlin.structure.T.label); kv.add(r[2]); kv.add("uid"); kv.add(Integer.parseInt(r[1]));
        addProps(kv, r, 3);
        try { vs.put(Integer.parseInt(r[1]), g.addVertex(kv.toArray())); }
        catch (RuntimeException ex) { System.out.println("LOAD-FAIL vertex " + r[1] + " " + g.getClass().getSimpleName() + ": " + ex); throw ex; }
      } else {
        kv.add("uid"); kv.add(Integer.parseInt(r[1]));
        addProps(kv, r, 5);
        vs.get(Integer.parseInt(r[3])).addEdge(r[2], vs.get(Integer.parseInt(r[4])), kv.toArray());
      }
    }
    if (g.features().graph().supportsTransactions()) g.tx().commit();
  }

  static void addProps(List<Object> kv, String[] r, int from) {
    for (int i = from; i < r.length; i++) {
      int eq = r[i].indexOf('='); String k = r[i].substring(0, eq); char t = r[i].charAt(eq + 1); String v = r[i].substring(eq + 3);
      kv.add(k);
      kv.add(switch (t) { case 'i' -> (Object) Integer.valueOf(v); case 'd' -> (Object) Double.valueOf(v); case 'b' -> (Object) Boolean.valueOf(v); case 'l' -> (Object) Long.valueOf(v);
        case 'f' -> (Object) Float.valueOf(v); case 'D' -> (Object) java.time.OffsetDateTime.parse(v);
        case 'L' -> (Object) (v.isEmpty() ? new ArrayList<String>() : new ArrayList<>(Arrays.asList(v.split(";")))); default -> v; });
    }
  }

  static void declare(Database db) {
    Schema s = db.getSchema();
    String[][] vp = {{"age", "INTEGER"}, {"score", "DOUBLE"}, {"name", "STRING"}, {"flag", "BOOLEAN"}, {"tag", "STRING"}, {"uid", "INTEGER"}, {"big", "LONG"}, {"ratio", "FLOAT"}, {"tags", "LIST"}, {"born", "DATETIME"}};
    String[][] ep = {{"w", "INTEGER"}, {"ew", "DOUBLE"}, {"kind", "STRING"}, {"ok", "BOOLEAN"}, {"uid", "INTEGER"}, {"since", "DATETIME"}};
    for (String t : new String[]{"person", "thing"}) {
      var ty = s.getOrCreateVertexType(t);
      for (String[] p : vp) try { ty.getOrCreateProperty(p[0], Type.valueOf(p[1])); } catch (RuntimeException ex) { System.out.println("DECLARE-FAIL " + t + "." + p[0] + ": " + ex); }
      for (String p : new String[]{"age", "name", "uid", "score"}) s.getOrCreateTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, t, p);
    }
    for (String t : new String[]{"knows", "likes"}) {
      var ty = s.getOrCreateEdgeType(t);
      for (String[] p : ep) try { ty.getOrCreateProperty(p[0], Type.valueOf(p[1])); } catch (RuntimeException ex) { System.out.println("DECLARE-FAIL " + t + "." + p[0] + ": " + ex); }
      for (String p : new String[]{"w", "uid"}) s.getOrCreateTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, t, p);
    }
  }

  static void rmrf(Path0 p) throws IOException {
    java.nio.file.Path d = Paths.get(p.s);
    if (Files.exists(d)) try (var w = Files.walk(d)) { w.sorted(Comparator.reverseOrder()).forEach(x -> x.toFile().delete()); }
  }
  record Path0(String s) {}

  static class Eng {
    String name; Graph graph; Object g; ExecutorService ex = newEx();
    static ExecutorService newEx() { return Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "q"); t.setDaemon(true); return t; }); }
  }

  public static void main(String[] a) throws Exception {
    List<String[]> rows = new ArrayList<>();
    for (String l : Files.readAllLines(Paths.get(a[0]))) if (!l.isEmpty()) rows.add(l.split("\t", -1));
    String work = a[3]; int tmo = a.length > 4 ? Integer.parseInt(a[4]) : 20;
    Eng[] engs = new Eng[4];
    TinkerGraph tg = TinkerGraph.open();
    load(tg, rows);
    ArcadeGraph ag = openArc(work + "/arc", false, rows);
    ArcadeGraph ax = openArc(work + "/arcx", true, rows);
    ArcadeGraph ay = openArc(work + "/arcg", true, rows);
    Database dby = (Database) ay.getDatabase();
    try {
      GraphAnalyticalView.builder(dby).withName("gav").withVertexTypes("person", "thing").withEdgeTypes("knows", "likes")
          .withProperties("age", "score", "name", "flag", "tag", "uid", "big", "ratio").withEdgeProperties("w", "ew", "kind", "ok", "uid").build();
    } catch (Throwable t) {
      System.out.println("GAV with properties failed: " + t + " ; retrying without");
      GraphAnalyticalView.builder(dby).withName("gav2").withVertexTypes("person", "thing").withEdgeTypes("knows", "likes").build();
    }
    Graph[] gs = {tg, ag, ax, ay}; String[] names = {"tink", "arc", "arcx", "arcg"};
    for (int i = 0; i < 4; i++) { engs[i] = new Eng(); engs[i].name = names[i]; engs[i].graph = gs[i]; engs[i].g = gs[i].traversal(); }
    // sanity: the three graphs hold the same counts
    for (Eng e : engs) {
      Object[] c = {run(e, "g.V().count()", MULTI, tmo), run(e, "g.E().count()", MULTI, tmo)};
      System.out.println(e.name + " V=" + c[0] + " E=" + c[1]);
    }
    GremlinLangScriptEngine probe = new GremlinLangScriptEngine();
    List<String> lines = Files.readAllLines(Paths.get(a[1]));
    try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(Paths.get(a[2]), StandardCharsets.UTF_8))) {
      int n = 0; long t0 = System.currentTimeMillis();
      for (String l : lines) {
        if (l.isEmpty()) continue;
        String[] f = l.split("\t", 3);
        int mode = switch (f[1]) { case "o" -> ORD; case "om" -> ORDMAP; default -> MULTI; };
        StringBuilder sb = new StringBuilder("{\"id\":" + f[0] + ",\"mode\":" + esc(f[1]) + ",\"q\":" + esc(f[2]));
        for (Eng e : engs) sb.append(",\"").append(e.name).append("\":").append(run(e, f[2], mode, tmo));
        out.println(sb.append('}'));
        if (++n % 500 == 0) { System.out.println(n + " queries, " + (System.currentTimeMillis() - t0) / 1000 + " s"); out.flush(); }
      }
    }
    System.out.println("done");
    System.exit(0);
  }

  static ArcadeGraph openArc(String dir, boolean declared, List<String[]> rows) throws Exception {
    rmrf(new Path0(dir));
    ArcadeGraph g = ArcadeGraph.open(dir);
    if (declared) declare((Database) g.getDatabase());
    load(g, rows);
    return g;
  }

  /** returns the JSON object text for one engine */
  static String run(Eng e, String q, int mode, int tmo) throws Exception {
    long t0 = System.nanoTime();
    Callable<String> job = () -> {
      GremlinLangScriptEngine se = new GremlinLangScriptEngine();
      Bindings b = new SimpleBindings(); b.put("g", e.g);
      Object r = se.eval(q, b);
      List<?> res = r instanceof Traversal<?, ?> t ? t.toList() : List.of(r);
      List<String> loose = new ArrayList<>(), strict = new ArrayList<>();
      for (Object x : res) { loose.add(canon(x, false, mode)); strict.add(canon(x, true, mode)); }
      if (mode == MULTI) { Collections.sort(loose); Collections.sort(strict); }
      String L = String.join("\n", loose), S = String.join("\n", strict);
      return "{\"s\":\"ok\",\"n\":" + res.size() + ",\"h\":\"" + sha(L) + "\",\"hs\":\"" + sha(S) + "\",\"v\":" + esc(trunc(L)) + (L.equals(S) ? "" : ",\"vs\":" + esc(trunc(S))) + "%MS%}";
    };
    String res;
    Future<String> fu = e.ex.submit(job);
    try {
      res = fu.get(tmo, TimeUnit.SECONDS);
    } catch (TimeoutException te) {
      fu.cancel(true); e.ex.shutdownNow(); e.ex = Eng.newEx();
      res = "{\"s\":\"timeout\"%MS%}";
    } catch (ExecutionException ee) {
      Throwable t = ee.getCause(); while (t.getCause() != null && t.getCause() != t && (t instanceof RuntimeException || t instanceof javax.script.ScriptException) && t.getClass().getName().matches(".*(ScriptException|RuntimeException|IllegalStateException)$") && t.getCause() != null) t = t.getCause();
      String m = String.valueOf(t.getMessage()); int nl = m.indexOf('\n'); if (nl > 0) m = m.substring(0, nl);
      res = "{\"s\":\"err\",\"c\":" + esc(t.getClass().getSimpleName()) + ",\"m\":" + esc(m.length() > 200 ? m.substring(0, 200) : m) + "%MS%}";
    }
    try { if (e.graph.tx().isOpen()) e.graph.tx().rollback(); } catch (Throwable ignore) { }
    return res.replace("%MS%", ",\"ms\":" + (System.nanoTime() - t0) / 1_000_000);
  }
}
