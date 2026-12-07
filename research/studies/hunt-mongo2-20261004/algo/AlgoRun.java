import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.*;

import java.io.File;
import java.util.*;

/**
 * Builds each scenario graph of a JSON spec in an embedded ArcadeDB, runs the scenario's Cypher or SQL statements verbatim and
 * prints one JSON line per statement. Vertices are numbered by their position in the spec; a vertex or RID in a result is printed
 * as "v<number>".
 */
public class AlgoRun {
  static final ObjectMapper M = new ObjectMapper();
  static Map<String, Integer> rid2idx;

  static Object conv(Object o) {
    if (o == null) return null;
    if (o instanceof Vertex v) { Integer i = rid2idx.get(v.getIdentity().toString()); return i == null ? v.getIdentity().toString() : "v" + i; }
    if (o instanceof RID r) { Integer i = rid2idx.get(r.toString()); return i == null ? r.toString() : "v" + i; }
    if (o instanceof Result r) { Map<String, Object> m = new LinkedHashMap<>(); for (String p : r.getPropertyNames()) m.put(p, conv(r.getProperty(p))); return m; }
    if (o instanceof Number n) { double d = n.doubleValue(); if (Double.isNaN(d) || Double.isInfinite(d)) return String.valueOf(d); return o; }
    if (o instanceof Boolean || o instanceof String) return o;
    if (o instanceof Map<?, ?> mm) { Map<String, Object> m = new LinkedHashMap<>(); for (Map.Entry<?, ?> e : mm.entrySet()) m.put(String.valueOf(e.getKey()), conv(e.getValue())); return m; }
    if (o instanceof Iterable<?> it) { List<Object> l = new ArrayList<>(); for (Object x : it) l.add(conv(x)); return l; }
    if (o instanceof float[] a) { List<Object> l = new ArrayList<>(); for (float x : a) l.add((double) x); return l; }
    if (o instanceof double[] a) { List<Object> l = new ArrayList<>(); for (double x : a) l.add(x); return l; }
    if (o instanceof int[] a) { List<Object> l = new ArrayList<>(); for (int x : a) l.add(x); return l; }
    if (o instanceof long[] a) { List<Object> l = new ArrayList<>(); for (long x : a) l.add(x); return l; }
    if (o.getClass().isArray()) { List<Object> l = new ArrayList<>(); for (int i = 0; i < java.lang.reflect.Array.getLength(o); i++) l.add(conv(java.lang.reflect.Array.get(o, i))); return l; }
    return o.getClass().getSimpleName() + ":" + o;
  }

  static Object plain(JsonNode n) {
    if (n.isNull()) return null;
    if (n.isInt()) return n.intValue();
    if (n.isLong()) return n.longValue();
    if (n.isNumber()) return n.doubleValue();
    if (n.isBoolean()) return n.booleanValue();
    if (n.isTextual()) return n.textValue();
    return n.toString();
  }

  public static void main(String[] args) throws Exception {
    JsonNode spec = M.readTree(new File(args[1]));
    String only = args.length > 2 ? args[2] : null;
    for (JsonNode sc : spec) {
      String name = sc.get("name").asText();
      if (only != null && !only.equals(name)) continue;
      File dir = new File(args[0], name);
      DatabaseFactory f = new DatabaseFactory(dir.getPath());
      if (f.exists()) f.open().drop();
      Database db = f.create();
      rid2idx = new HashMap<>();
      try {
        for (JsonNode t : sc.get("vertexTypes")) db.getSchema().createVertexType(t.asText());
        for (JsonNode t : sc.get("edgeTypes")) db.getSchema().createEdgeType(t.asText());
        List<MutableVertex> vs = new ArrayList<>();
        db.transaction(() -> {
          int i = 0;
          for (JsonNode v : sc.get("vertices")) {
            MutableVertex mv = db.newVertex(v.get("t").asText());
            Iterator<Map.Entry<String, JsonNode>> it = v.get("p").fields();
            while (it.hasNext()) { Map.Entry<String, JsonNode> e = it.next(); mv.set(e.getKey(), plain(e.getValue())); }
            mv.save();
            vs.add(mv);
            rid2idx.put(mv.getIdentity().toString(), i++);
          }
          for (JsonNode e : sc.get("edges")) {
            Object[] props = null;
            JsonNode p = e.get("p");
            if (p != null && p.size() > 0) {
              List<Object> l = new ArrayList<>();
              Iterator<Map.Entry<String, JsonNode>> it = p.fields();
              while (it.hasNext()) { Map.Entry<String, JsonNode> en = it.next(); l.add(en.getKey()); l.add(plain(en.getValue())); }
              props = l.toArray();
            }
            boolean bidi = !e.has("bidi") || e.get("bidi").asBoolean();
            vs.get(e.get("a").asInt()).newEdge(e.get("t").asText(), vs.get(e.get("b").asInt()), bidi, props).save();
          }
        });
        for (JsonNode q : sc.get("queries")) {
          ObjectNode out = M.createObjectNode();
          out.put("scenario", name);
          out.put("id", q.get("id").asText());
          try {
            String lang = q.has("lang") ? q.get("lang").asText() : "opencypher";
            List<Object> rows = new ArrayList<>();
            try (ResultSet rs = db.query(lang, q.get("q").asText())) {
              while (rs.hasNext()) rows.add(conv(rs.next()));
            }
            out.set("rows", M.valueToTree(rows));
          } catch (Throwable ex) {
            Throwable r = ex; while (r.getCause() != null && r.getCause() != r) r = r.getCause();
            out.put("error", ex.getClass().getSimpleName() + ": " + String.valueOf(ex.getMessage()).split("\n")[0] + (r != ex ? " [cause " + r.getClass().getSimpleName() + ": " + String.valueOf(r.getMessage()).split("\n")[0] + "]" : ""));
          }
          System.out.println(M.writeValueAsString(out));
        }
      } finally {
        db.close();
        f.open().drop();
      }
    }
    System.exit(0);
  }
}
