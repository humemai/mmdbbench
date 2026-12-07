import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.opencypher.traversal.TraversalPath;
import com.arcadedb.query.sql.executor.*;
import com.google.gson.*;
import java.io.*;
import java.math.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

/**
 * Differential harness, ArcadeDB side. Loads a typed-JSON graph, optionally adds indexes or a Graph Analytical View,
 * runs a JSONL list of Cypher queries and writes one canonical JSON line per query.
 *
 *   java CyHarness <dbDir> graph.json queries.jsonl out.jsonl mode(plain|idx|idxpre|gav|gavidx)
 */
public class CyHarness {
  static Database db;

  public static void main(String[] a) throws Exception {
    final String dir = a[0], graphPath = a[1], qPath = a[2], outPath = a[3], mode = a[4];
    db = new DatabaseFactory(dir).create();
    final JsonObject g = JsonParser.parseString(Files.readString(Path.of(graphPath))).getAsJsonObject();
    if (mode.equals("idxpre"))
      indexes();
    load(g);
    if (mode.equals("idx") || mode.equals("gavidx"))
      indexes();
    if (mode.startsWith("gav")) {
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g UPDATE MODE SYNCHRONOUS");
      final GraphAnalyticalView v = GraphAnalyticalViewRegistry.get(db, "g");
      if (v == null || !v.awaitReady(120, TimeUnit.SECONDS))
        throw new IllegalStateException("view not ready");
    }
    final ExecutorService ex = Executors.newSingleThreadExecutor(r -> {
      Thread t = new Thread(r);
      t.setDaemon(true);
      return t;
    });
    int n = 0, errs = 0;
    try (PrintWriter out = new PrintWriter(new FileWriter(outPath)); BufferedReader in = Files.newBufferedReader(Path.of(qPath))) {
      String line;
      ExecutorService cur = ex;
      while ((line = in.readLine()) != null) {
        if (line.isBlank())
          continue;
        final JsonObject q = JsonParser.parseString(line).getAsJsonObject();
        final String id = q.get("id").getAsString();
        final Future<String> f = cur.submit(() -> runOne(q));
        String res;
        try {
          res = f.get(30, TimeUnit.SECONDS);
        } catch (TimeoutException te) {
          f.cancel(true);
          res = "{\"err\":\"TIMEOUT\"}";
          cur = Executors.newSingleThreadExecutor(r -> {
            Thread t = new Thread(r);
            t.setDaemon(true);
            return t;
          });
        } catch (ExecutionException ee) {
          res = "{\"err\":" + str(String.valueOf(ee.getCause())) + "}";
        }
        if (res.startsWith("{\"err\""))
          errs++;
        out.println("{\"id\":" + str(id) + ",\"res\":" + res + "}");
        n++;
      }
    }
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java "
        + System.getProperty("java.version") + " mode=" + mode + " queries=" + n + " errors=" + errs);
    System.exit(0);
  }

  static String runOne(JsonObject q) {
    final Map<String, Object> params = q.has("params") ? toMap(q.getAsJsonObject("params")) : Map.of();
    final String text = q.get("q").getAsString();
    try {
      if (q.has("readback")) {
        db.begin();
        try {
          final String w = rows(db.command("opencypher", text, params));
          final String r = rows(db.query("opencypher", q.get("readback").getAsString(), params));
          return "{\"w\":" + w + ",\"r\":" + r + "}";
        } finally {
          if (db.isTransactionActive())
            db.rollback();
        }
      }
      return "{\"rows\":" + rows(db.query("opencypher", text, params)) + "}";
    } catch (Throwable t) {
      if (db.isTransactionActive())
        try {
          db.rollback();
        } catch (Throwable ignored) {
        }
      String m = t.getClass().getSimpleName() + ": " + t.getMessage();
      if (m.length() > 300)
        m = m.substring(0, 300);
      return "{\"err\":" + str(m) + "}";
    }
  }

  static String rows(ResultSet rs) {
    final StringBuilder sb = new StringBuilder("[");
    boolean first = true;
    while (rs.hasNext()) {
      final Result r = rs.next();
      if (!first)
        sb.append(',');
      first = false;
      sb.append('{');
      boolean f2 = true;
      for (String k : new TreeSet<>(r.getPropertyNames())) {
        if (!f2)
          sb.append(',');
        f2 = false;
        sb.append(str(k)).append(':');
        enc(sb, r.getProperty(k));
      }
      sb.append('}');
    }
    rs.close();
    return sb.append(']').toString();
  }

  static void enc(StringBuilder sb, Object v) {
    if (v == null)
      sb.append("null");
    else if (v instanceof Boolean b)
      sb.append(b);
    else if (v instanceof Byte || v instanceof Short || v instanceof Integer || v instanceof Long || v instanceof BigInteger)
      sb.append("{\"I\":").append(v).append('}');
    else if (v instanceof Float fl)
      dbl(sb, Double.parseDouble(Float.toString(fl)), "FL");
    else if (v instanceof Double d)
      dbl(sb, d, "F");
    else if (v instanceof BigDecimal bd)
      sb.append("{\"D\":").append(str(bd.toString())).append('}');
    else if (v instanceof String s)
      sb.append(str(s));
    else if (v instanceof Character c)
      sb.append(str(c.toString()));
    else if (v instanceof TraversalPath p) {
      sb.append("{\"P\":[");
      final List<Object> alt = p.toAlternatingList();
      for (int i = 0; i < alt.size(); i++) {
        if (i > 0)
          sb.append(',');
        enc(sb, alt.get(i));
      }
      sb.append("]}");
    } else if (v instanceof Edge e) {
      sb.append("{\"R\":");
      enc(sb, e.get("eid"));
      sb.append(",\"t\":").append(str(e.getTypeName())).append('}');
    } else if (v instanceof Vertex vx) {
      sb.append("{\"N\":");
      enc(sb, vx.get("id"));
      sb.append('}');
    } else if (v instanceof Document d) {
      sb.append("{\"DOC\":").append(str(d.getTypeName())).append('}');
    } else if (v instanceof RID rid) {
      try {
        enc(sb, rid.getRecord());
      } catch (Exception e) {
        sb.append("{\"RID\":").append(str(rid.toString())).append('}');
      }
    } else if (v instanceof Result r) {
      final Map<String, Object> m = new TreeMap<>();
      for (String k : r.getPropertyNames())
        m.put(k, r.getProperty(k));
      encMap(sb, m);
    } else if (v instanceof Map<?, ?> m) {
      final Map<String, Object> mm = new TreeMap<>();
      for (var en : m.entrySet())
        mm.put(String.valueOf(en.getKey()), en.getValue());
      encMap(sb, mm);
    } else if (v instanceof Iterable<?> it) {
      sb.append('[');
      boolean first = true;
      for (Object o : it) {
        if (!first)
          sb.append(',');
        first = false;
        enc(sb, o);
      }
      sb.append(']');
    } else if (v.getClass().isArray()) {
      sb.append('[');
      final int len = java.lang.reflect.Array.getLength(v);
      for (int i = 0; i < len; i++) {
        if (i > 0)
          sb.append(',');
        enc(sb, java.lang.reflect.Array.get(v, i));
      }
      sb.append(']');
    } else if (v instanceof java.time.temporal.Temporal || v instanceof java.util.Date)
      sb.append("{\"X\":").append(str(v.toString())).append('}');
    else
      sb.append("{\"?\":").append(str(v.getClass().getName() + ":" + v)).append('}');
  }

  static void dbl(StringBuilder sb, double d, String tag) {
    if (Double.isNaN(d) || Double.isInfinite(d))
      sb.append("{\"").append(tag).append("\":").append(str(Double.toString(d))).append('}');
    else
      sb.append("{\"").append(tag).append("\":").append(Double.toString(d)).append('}');
  }

  static void encMap(StringBuilder sb, Map<String, Object> m) {
    sb.append("{\"M\":{");
    boolean first = true;
    for (var en : m.entrySet()) {
      if (!first)
        sb.append(',');
      first = false;
      sb.append(str(en.getKey())).append(':');
      enc(sb, en.getValue());
    }
    sb.append("}}");
  }

  static String str(String s) {
    final StringBuilder sb = new StringBuilder("\"");
    for (char c : s.toCharArray()) {
      switch (c) {
      case '"' -> sb.append("\\\"");
      case '\\' -> sb.append("\\\\");
      case '\n' -> sb.append("\\n");
      case '\r' -> sb.append("\\r");
      case '\t' -> sb.append("\\t");
      default -> {
        if (c < 0x20)
          sb.append(String.format("\\u%04x", (int) c));
        else
          sb.append(c);
      }
      }
    }
    return sb.append('"').toString();
  }

  // ------------------------------------------------------------------ loading
  static Object typed(JsonElement e) {
    if (e == null || e.isJsonNull())
      return null;
    if (e.isJsonPrimitive()) {
      final JsonPrimitive p = e.getAsJsonPrimitive();
      if (p.isBoolean())
        return p.getAsBoolean();
      if (p.isString())
        return p.getAsString();
      throw new IllegalArgumentException("untyped number " + p);
    }
    if (e.isJsonArray()) {
      final List<Object> l = new ArrayList<>();
      for (JsonElement x : e.getAsJsonArray())
        l.add(typed(x));
      return l;
    }
    final JsonObject o = e.getAsJsonObject();
    if (o.has("I"))
      return o.get("I").getAsLong();
    if (o.has("F")) {
      final JsonPrimitive p = o.getAsJsonPrimitive("F");
      return p.isString() ? Double.parseDouble(p.getAsString()) : p.getAsDouble();
    }
    if (o.has("M"))
      return toMap(o.getAsJsonObject("M"));
    throw new IllegalArgumentException("unknown typed value " + o);
  }

  static Map<String, Object> toMap(JsonObject o) {
    final Map<String, Object> m = new LinkedHashMap<>();
    for (var en : o.entrySet())
      m.put(en.getKey(), typed(en.getValue()));
    return m;
  }

  static void load(JsonObject g) {
    final Map<Integer, RID> rids = new HashMap<>();
    db.transaction(() -> {
      for (JsonElement ne : g.getAsJsonArray("nodes")) {
        final JsonObject n = ne.getAsJsonObject();
        final StringBuilder lab = new StringBuilder();
        for (JsonElement l : n.getAsJsonArray("labels"))
          lab.append(':').append(l.getAsString());
        final Map<String, Object> p = toMap(n.getAsJsonObject("props"));
        try (ResultSet rs = db.command("opencypher", "CREATE (n" + lab + ") SET n = $p RETURN n", Map.of("p", p))) {
          final Result r = rs.next();
          final Object v = r.getProperty("n");
          rids.put(n.get("id").getAsInt(), ((Identifiable) v).getIdentity());
        }
      }
    });
    for (JsonElement ee : g.getAsJsonArray("edges"))
      db.getSchema().getOrCreateEdgeType(ee.getAsJsonObject().get("type").getAsString());
    db.transaction(() -> {
      for (JsonElement ee : g.getAsJsonArray("edges")) {
        final JsonObject e = ee.getAsJsonObject();
        final Vertex s = rids.get(e.get("src").getAsInt()).asVertex();
        final Vertex d = rids.get(e.get("dst").getAsInt()).asVertex();
        final MutableEdge me = s.modify().newEdge(e.get("type").getAsString(), d);
        for (var en : toMap(e.getAsJsonObject("props")).entrySet())
          if (en.getValue() != null)
            me.set(en.getKey(), en.getValue());
        me.save();
      }
    });
  }

  static void indexes() {
    final String[] ddl = { "CREATE INDEX FOR (n:A) ON (n.x)", "CREATE INDEX FOR (n:A) ON (n.name)", "CREATE INDEX FOR (n:B) ON (n.y)",
        "CREATE INDEX FOR (n:A) ON (n.id)", "CREATE INDEX FOR (n:B) ON (n.id)", "CREATE INDEX FOR (n:C) ON (n.id)", "CREATE INDEX FOR (n:B) ON (n.x)",
        "CREATE INDEX FOR (n:C) ON (n.name)", "CREATE INDEX FOR (n:A) ON (n.f)", "CREATE INDEX FOR (n:B) ON (n.flag)",
        "CREATE INDEX FOR (n:C) ON (n.v)", "CREATE INDEX FOR (n:A) ON (n.tags)", "CREATE INDEX FOR ()-[r:R]-() ON (r.w)",
        "CREATE INDEX FOR ()-[r:S]-() ON (r.k)" };
    for (String s : ddl)
      try {
        db.command("opencypher", s);
      } catch (Exception e) {
        System.out.println("RESULT index ddl failed: " + s + " -> " + e);
      }
  }
}
