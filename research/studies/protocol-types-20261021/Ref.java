// REMOVE WHEN: see run.sh. java Ref.java write ROOT CASES   -> creates databases ref and wire (same schema) under ROOT/databases and writes the reference records
// (path=ref) through the embedded Java API with natural Java types; java Ref.java dump ROOT OUT -> OUT/dump-<db>.jsonl: stored Java class and value of every property.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.schema.*;
import com.arcadedb.serializer.json.*;
import java.io.*;
import java.math.BigDecimal;
import java.nio.file.*;
import java.time.*;
import java.util.*;

public class Ref {
  static final String[] TYPES = {"BOOLEAN","BYTE","SHORT","INTEGER","LONG","FLOAT","DOUBLE","DECIMAL","STRING","BINARY","DATE","DATETIME","DATETIME_SECOND","DATETIME_MICROS","DATETIME_NANOS","LIST","MAP","EMBEDDED"};

  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    if (a[0].equals("write")) write(a[1], a[2]); else dump(a[1], a[2]);
    System.exit(0);
  }

  static void write(String root, String casesFile) throws Exception {
    JSONArray cases = new JSONArray(Files.readString(Path.of(casesFile)));
    for (String n : new String[] {"ref", "wire"}) {
      DatabaseFactory f = new DatabaseFactory(root + "/databases/" + n);
      if (f.exists()) f.open().drop();
      Database db = f.create();
      db.getSchema().createDocumentType("EmbT");
      for (String t : TYPES) {
        VertexType vt = db.getSchema().createVertexType("T_" + t);
        vt.createProperty("k", Type.STRING); vt.createProperty("path", Type.STRING);
        vt.createProperty("v", Type.valueOf(t));
      }
      if (n.equals("wire")) { db.close(); continue; }
      for (int i = 0; i < cases.length(); i++) {
        JSONObject c = cases.getJSONObject(i);
        String t = c.getString("t"), name = c.getString("n");
        try {
          db.transaction(() -> {
            MutableVertex v = db.newVertex("T_" + t).set("k", name).set("path", "ref");
            if (t.equals("EMBEDDED")) {
              for (String p : new String[] {"v", "u"}) {
                MutableEmbeddedDocument e = v.newEmbeddedDocument("EmbT", p);
                Map<String, Object> m = c.getJSONObject("j").toMap();
                for (Map.Entry<String, Object> en : m.entrySet()) if (!en.getKey().startsWith("@")) e.set(en.getKey(), en.getValue());
              }
            } else { Object val = value(t, c); v.set("v", val).set("u", val); }
            v.save();
          });
        } catch (Throwable e) { System.out.println("RESULT write-error " + t + " " + name + " " + e); }
      }
      if (n.equals("ref")) {   // offsets and zones through the embedded API (x_ rows): a String with an offset, OffsetDateTime, ZonedDateTime
        Object[][] xs = {{"x_plus2", "2020-01-02T03:04:05+02:00"}, {"x_z", "2020-01-02T03:04:05Z"}, {"x_ams", "2020-07-02T03:04:05+02:00[Europe/Amsterdam]"},
          {"x_plus2_odt", OffsetDateTime.parse("2020-01-02T03:04:05+02:00")}, {"x_ams_zdt", ZonedDateTime.parse("2020-07-02T03:04:05+02:00[Europe/Amsterdam]")}};
        for (Object[] x : xs) { try { db.transaction(() -> db.newVertex("T_DATETIME").set("k", (String) x[0]).set("path", "ref").set("v", x[1]).set("u", x[1]).save()); }
          catch (Throwable e) { System.out.println("RESULT write-error DATETIME " + x[0] + " " + e); } }
      }
      db.close();
    }
  }

  static Object value(String t, JSONObject c) {
    if (t.equals("LIST")) return c.getJSONArray("j").toList();
    if (t.equals("MAP")) return c.getJSONObject("j").toMap();
    String s = c.getString("s");
    switch (t) {
      case "BOOLEAN": return Boolean.parseBoolean(s);
      case "BYTE": return Byte.valueOf(s);
      case "SHORT": return Short.valueOf(s);
      case "INTEGER": return Integer.valueOf(s);
      case "LONG": return Long.valueOf(s);
      case "FLOAT": return Float.valueOf(s);
      case "DOUBLE": return Double.valueOf(s);
      case "DECIMAL": return new BigDecimal(s);
      case "STRING": return s;
      case "BINARY": { byte[] b = new byte[s.length() / 2]; for (int i = 0; i < b.length; i++) b[i] = (byte) Integer.parseInt(s.substring(2 * i, 2 * i + 2), 16); return b; }
      case "DATE": return LocalDate.parse(s);
      default: return LocalDateTime.parse(s);
    }
  }

  static String r(Object o) {
    if (o == null) return "null";
    if (o instanceof byte[] b) { StringBuilder s = new StringBuilder("hex:"); for (byte x : b) s.append(String.format("%02x", x)); return s.toString(); }
    if (o instanceof List<?> l) { StringBuilder s = new StringBuilder("["); for (Object x : l) s.append(cls(x)).append(':').append(r(x)).append(','); return s.append(']').toString(); }
    if (o instanceof Map<?, ?> m) { StringBuilder s = new StringBuilder("{"); new TreeMap<>(m).forEach((k, x) -> s.append(k).append('=').append(cls(x)).append(':').append(r(x)).append(',')); return s.append('}').toString(); }
    if (o instanceof Document d) { StringBuilder s = new StringBuilder("doc(" + d.getTypeName() + "){"); for (String p : new TreeSet<>(d.getPropertyNames())) s.append(p).append('=').append(cls(d.get(p))).append(':').append(r(d.get(p))).append(','); return s.append('}').toString(); }
    return String.valueOf(o);
  }
  static String cls(Object o) { return o == null ? "null" : o.getClass().getSimpleName(); }

  static void dump(String root, String out) throws Exception {
    Files.createDirectories(Path.of(out));
    for (String n : new String[] {"ref", "wire"}) {
      Database db = new DatabaseFactory(root + "/databases/" + n).open(com.arcadedb.engine.ComponentFile.MODE.READ_ONLY);
      try (PrintWriter w = new PrintWriter(Path.of(out, "dump-" + n + ".jsonl").toFile(), "UTF-8")) {
        for (String t : TYPES) {
          Iterator<com.arcadedb.database.Record> it = db.iterateType("T_" + t, false);
          while (it.hasNext()) {
            Document d = (Document) it.next().asDocument();
            JSONObject o = new JSONObject().put("type", t).put("k", d.getString("k")).put("path", d.getString("path"));
            JSONObject props = new JSONObject();
            for (String p : new String[] {"v", "u"}) if (d.has(p)) props.put(p, new JSONArray().put(cls(d.get(p))).put(r(d.get(p))));
            o.put("props", props);
            w.println(o);
          }
        }
      }
      db.close();
    }
  }
}
