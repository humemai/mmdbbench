// REMOVE WHEN: the upstream issues drafted from this folder (issue-*.md) are fixed or declined; then delete the folder.
// java TextNonBmp.java DIR cases.json BUILD: runs every case of cases.json (written by ref.py gen) against a fresh database and prints one
// "RESULT <id> <json>" line per case; strings are printed as {"s":[code points]} so no encoding step can alter them. Compare with: ref.py cmp.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.fasterxml.jackson.databind.*;
import java.io.File;
import java.util.*;
public class TextNonBmp {
  static Object tag(Object v) {
    if (v == null) return null;
    if (v instanceof CharSequence cs) { String s = cs.toString(); return Map.of("s", s.codePoints().boxed().toList()); }
    if (v instanceof Boolean) return v;
    if (v instanceof Float || v instanceof Double) return ((Number) v).doubleValue();
    if (v instanceof Number n) return n.longValue();
    if (v instanceof Collection<?> c) { List<Object> o = new ArrayList<>(); for (Object e : c) o.add(tag(e)); return o; }
    if (v instanceof Object[] c) { List<Object> o = new ArrayList<>(); for (Object e : c) o.add(tag(e)); return o; }
    if (v instanceof Map<?, ?> m) { Map<String, Object> o = new TreeMap<>(); for (var e : m.entrySet()) o.put(String.valueOf(e.getKey()), tag(e.getValue())); return o; }
    return Map.of("other", v.getClass().getSimpleName() + ":" + v);
  }
  public static void main(String[] a) throws Exception {
    ObjectMapper om = new ObjectMapper();
    JsonNode root = om.readTree(new File(a[1]));
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    for (String t : new String[] {"T", "U"}) {
      db.command("sql", "CREATE VERTEX TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
      db.command("sql", "CREATE PROPERTY " + t + ".s STRING");
    }
    db.command("sql", "CREATE INDEX ON U (s) NOTUNIQUE");
    db.transaction(() -> {
      int i = 0;
      for (JsonNode s : root.get("strings")) {
        db.newVertex("T").set("id", i).set("s", s.asText()).save();
        db.newVertex("U").set("id", i).set("s", s.asText()).save();
        i++;
      }
    });
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " build " + a[2] + " java " + System.getProperty("java.version"));
    for (JsonNode c : root.get("cases")) {
      Map<String, Object> params = new HashMap<>();
      c.get("params").fields().forEachRemaining(e -> params.put(e.getKey(), e.getValue().isInt() ? (Object) e.getValue().asInt() : e.getValue().asText()));
      boolean rows = c.has("rows");
      Object out;
      try (ResultSet rs = db.query(c.get("lang").asText().equals("cypher") ? "opencypher" : "sql", c.get("q").asText(), params)) {
        List<Object> all = new ArrayList<>();
        while (rs.hasNext()) { Result r = rs.next(); all.add(tag(r.<Object>getProperty("v"))); }
        out = rows ? all : (all.isEmpty() ? Map.of("err", "no rows") : all.get(0));
      } catch (Throwable e) {
        String m = String.valueOf(e.getMessage()).replace('\n', ' ');
        out = Map.of("err", e.getClass().getSimpleName() + ": " + m.substring(0, Math.min(150, m.length())));
      }
      System.out.println("RESULT " + c.get("id").asInt() + " " + om.writeValueAsString(out));
    }
    db.drop();
  }
}
