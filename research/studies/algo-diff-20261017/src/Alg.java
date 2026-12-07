// REMOVE WHEN: the algo-diff hunt is folded into issues-trail.md and its folder archived.
// Alg GRAPH.tsv DBDIR QUERIES.jsonl OUT.jsonl RIDMAP.tsv : build the graph, run each query, dump rows as JSON.
import com.arcadedb.database.*; import com.arcadedb.graph.*; import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*; import com.google.gson.*;
import java.io.*; import java.nio.file.*; import java.util.*; import java.util.regex.*;

public class Alg {
  public static void main(String[] a) throws Exception {
    Path dbp = Path.of(a[1]);
    DatabaseFactory f = new DatabaseFactory(a[1]);
    if (f.exists()) { try (Database d = f.open()) { d.drop(); } }
    Database db = f.create();
    db.transaction(() -> {
      VertexType n = db.getSchema().createVertexType("N");
      n.createProperty("uid", Type.INTEGER); n.createProperty("x", Type.DOUBLE); n.createProperty("y", Type.DOUBLE);
      db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "N", "uid");
      for (String t : new String[]{"E1", "E2"}) { EdgeType e = db.getSchema().createEdgeType(t); e.createProperty("w", Type.DOUBLE); }
    });
    Map<Integer, MutableVertex> vs = new HashMap<>();
    List<String> lines = Files.readAllLines(Path.of(a[0]));
    db.begin();
    int c = 0;
    for (String l : lines) {
      String[] p = l.split("\t");
      if (p[0].equals("V")) {
        MutableVertex v = db.newVertex("N").set("uid", Integer.parseInt(p[1])).set("x", Double.parseDouble(p[2])).set("y", Double.parseDouble(p[3]));
        v.save(); vs.put(Integer.parseInt(p[1]), v);
      } else {
        MutableVertex s = vs.get(Integer.parseInt(p[2])), t = vs.get(Integer.parseInt(p[3]));
        s.newEdge(p[1], t, "w", Double.parseDouble(p[4]));
      }
      if (++c % 5000 == 0) { db.commit(); db.begin(); }
    }
    db.commit();
    Map<String, Integer> r2u = new HashMap<>();
    try (PrintWriter w = new PrintWriter(a[4])) {
      for (var e : vs.entrySet()) { r2u.put(e.getValue().getIdentity().toString(), e.getKey()); w.println(e.getValue().getIdentity() + "\t" + e.getKey()); }
    }
    Pattern tok = Pattern.compile("@(\\d+)@");
    Gson g = new Gson();
    try (PrintWriter out = new PrintWriter(a[3])) {
      for (String ql : Files.readAllLines(Path.of(a[2]))) {
        JsonObject q = JsonParser.parseString(ql).getAsJsonObject();
        String text = q.get("q").getAsString();
        Matcher m = tok.matcher(text); StringBuilder sb = new StringBuilder();
        while (m.find()) m.appendReplacement(sb, vs.get(Integer.parseInt(m.group(1))).getIdentity().toString());
        m.appendTail(sb);
        StringBuilder o = new StringBuilder("{\"id\":" + q.get("id").getAsString() + ",\"rows\":[");
        String err = null; int k = 0;
        try {
          db.begin();
          try (ResultSet rs = db.query(q.get("lang").getAsString(), sb.toString())) {
            while (rs.hasNext()) { if (k++ > 0) o.append(','); o.append(rs.next().toJSON().toString()); }
          }
          db.rollback();
        } catch (Throwable t) { err = t.getClass().getSimpleName() + ": " + t.getMessage(); try { db.rollback(); } catch (Throwable x) {} }
        o.append("]");
        if (err != null) o.append(",\"err\":" + g.toJson(err));
        o.append("}");
        out.println(o);
      }
    }
    db.close();
    System.exit(0);
  }
}
