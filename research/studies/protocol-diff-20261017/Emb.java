// REMOVE WHEN: the protocol-diff candidates of 2026-10-17 are filed or dropped.
// java -cp '/alib/*' Emb.java DBPATH PHASE QFILE OUTDIR : the embedded Java API route (emb-sql, emb-cy); same output format as client.py.
import com.arcadedb.database.*; import com.arcadedb.graph.*; import com.arcadedb.query.sql.executor.*;
import com.google.gson.*; import java.io.*; import java.math.*; import java.nio.charset.StandardCharsets; import java.nio.file.*;
import java.time.*; import java.util.*;

public class Emb {
  static String fnum(double x) { return Double.isNaN(x) ? "NaN" : Double.isInfinite(x) ? (x > 0 ? "Infinity" : "-Infinity") : Double.toString(x); }
  static JsonObject o(String t, Object v, Object j) {
    JsonObject r = new JsonObject(); r.addProperty("t", t);
    if (v instanceof Boolean b) r.addProperty("v", b); else if (v instanceof String s) r.addProperty("v", s); else if (v instanceof JsonElement e) r.add("v", e);
    if (j != null) r.addProperty("j", j.getClass().getSimpleName());
    return r;
  }
  static JsonObject tag(Object v) {
    if (v == null) return o("null", null, null);
    if (v instanceof Boolean b) return o("bool", b, v);
    if (v instanceof Byte || v instanceof Short || v instanceof Integer || v instanceof Long || v instanceof BigInteger) return o("int", v.toString(), v);
    if (v instanceof Float f) return o("float", (Float.isNaN(f) || Float.isInfinite(f)) ? fnum(f) : Float.toString(f), v);
    if (v instanceof Double d) return o("float", fnum(d), v);
    if (v instanceof BigDecimal d) return o("decimal", d.toString(), v);
    if (v instanceof String s) return o("str", s, v);
    if (v instanceof byte[] b) return o("bytes", HexFormat.of().formatHex(b), v);
    if (v instanceof Binary b) return o("bytes", HexFormat.of().formatHex(b.toByteArray()), v);
    if (v instanceof java.util.Date d) return o("datetime", d.toInstant().toString(), v);
    if (v instanceof LocalDate d) return o("date", d.toString(), v);
    if (v instanceof LocalDateTime || v instanceof ZonedDateTime || v instanceof OffsetDateTime || v instanceof Instant) return o("datetime", v.toString(), v);
    if (v instanceof Map<?, ?> m) { JsonObject mm = new JsonObject(); for (Map.Entry<?, ?> e : m.entrySet()) mm.add(String.valueOf(e.getKey()), tag(e.getValue())); return o("map", mm, v); }
    if (v instanceof Collection<?> c) { JsonArray a = new JsonArray(); for (Object x : c) a.add(tag(x)); return o("list", a, v); }
    if (v instanceof Object[] c) { JsonArray a = new JsonArray(); for (Object x : c) a.add(tag(x)); return o("list", a, v); }
    if (v.getClass().isArray()) { JsonArray a = new JsonArray(); for (int i = 0; i < java.lang.reflect.Array.getLength(v); i++) a.add(tag(java.lang.reflect.Array.get(v, i))); return o("list", a, v); }
    if (v instanceof Result r) return tag(r.toMap());
    if (v instanceof RID rid) return o("rid", rid.toString(), v);
    if (v instanceof Document d) {
      JsonObject mm = new JsonObject(); for (Map.Entry<String, Object> e : d.toMap(false).entrySet()) mm.add(e.getKey(), tag(e.getValue()));
      JsonObject r = o(d instanceof Vertex ? "node" : d instanceof Edge ? "rel" : "map", mm, v); r.addProperty("labels", d.getTypeName()); return r;
    }
    return o("other", v.toString(), v);
  }
  static Object conv(JsonElement e) {
    if (e.isJsonPrimitive()) { JsonPrimitive p = e.getAsJsonPrimitive(); if (p.isNumber()) { String s = p.getAsString(); return s.matches("-?\\d+") ? (Object) Long.valueOf(s) : (Object) Double.valueOf(s); } if (p.isBoolean()) return p.getAsBoolean(); return p.getAsString(); }
    if (e.isJsonArray()) { List<Object> l = new ArrayList<>(); for (JsonElement x : e.getAsJsonArray()) l.add(conv(x)); return l; }
    if (e.isJsonObject()) { Map<String, Object> m = new LinkedHashMap<>(); for (var x : e.getAsJsonObject().entrySet()) m.put(x.getKey(), conv(x.getValue())); return m; }
    return null;
  }
  static Object param(JsonObject p) {
    String t = p.get("t").getAsString(); JsonElement ve = p.get("v"); String v = ve.isJsonPrimitive() ? ve.getAsString() : null;
    switch (t) {
      case "bool": return Boolean.parseBoolean(v); case "short": return Short.valueOf(v); case "int": return Integer.valueOf(v); case "long": return Long.valueOf(v);
      case "float": return Float.parseFloat(v); case "double": return Double.parseDouble(v); case "decimal": return new BigDecimal(v); case "str": return v;
      case "bytes": return HexFormat.of().parseHex(v); case "date": return LocalDate.parse(v); case "datetime": case "datetime_n": return LocalDateTime.parse(v);
      case "datetimetz": return OffsetDateTime.parse(v); case "null": return null;
      case "list_int": { List<Object> l = new ArrayList<>(); for (JsonElement x : ve.getAsJsonArray()) l.add(Integer.valueOf(x.getAsString())); return l; }
      default: return conv(ve);
    }
  }
  static String esc(String json) { StringBuilder b = new StringBuilder(); for (char c : json.toCharArray()) { if (c > 126) b.append(String.format("\\u%04x", (int) c)); else b.append(c); } return b.toString(); }
  static String first(Throwable t) { String s = String.valueOf(t.getMessage()); String l = s.strip().split("\n")[0]; String r = t.getClass().getSimpleName() + ": " + l; return r.substring(0, Math.min(300, r.length())); }
  public static void main(String[] a) throws Exception {
    String path = a[0], phase = a[1], outdir = a[3]; JsonArray qs = JsonParser.parseString(Files.readString(Path.of(a[2]), StandardCharsets.UTF_8)).getAsJsonArray();
    Files.createDirectories(Path.of(outdir));
    DatabaseFactory f = new DatabaseFactory(path); Database db = f.open();
    Map<String, JsonObject> outs = new HashMap<>(); outs.put("emb-sql", new JsonObject()); outs.put("emb-cy", new JsonObject());
    for (JsonElement qe : qs) {
      JsonObject e = qe.getAsJsonObject(); if (!e.get("phase").getAsString().equals(phase)) continue;
      boolean sql = e.get("lang").getAsString().equals("sql"); String route = sql ? "emb-sql" : "emb-cy";
      if (e.has("route") && !e.get("route").getAsString().equals(route)) continue;
      if (e.has("routes")) { boolean ok = false; for (JsonElement r : e.get("routes").getAsJsonArray()) ok |= r.getAsString().equals(route); if (!ok) continue; }
      Map<String, Object> params = new LinkedHashMap<>();
      for (var pe : e.getAsJsonObject("params").entrySet()) params.put(pe.getKey(), param(pe.getValue().getAsJsonObject()));
      String q = sql ? e.get("q").getAsString().replaceAll("\\{p(\\d+)\\}", ":p$1") : e.get("q").getAsString();
      String lang = sql ? "sql" : "opencypher"; JsonObject res = new JsonObject();
      try {
        List<Result> rows = new ArrayList<>();
        if (phase.startsWith("write")) db.transaction(() -> { try (ResultSet rs = db.command(lang, q, params)) { while (rs.hasNext()) rs.next(); } });
        else { try (ResultSet rs = db.query(lang, q, params)) { while (rs.hasNext()) rows.add(rs.next()); } }
        LinkedHashSet<String> cols = new LinkedHashSet<>(); for (Result r : rows) cols.addAll(r.getPropertyNames());
        JsonArray ca = new JsonArray(); for (String c : cols) ca.add(c); JsonArray ra = new JsonArray();
        for (Result r : rows) { JsonArray row = new JsonArray(); for (String c : cols) row.add(r.hasProperty(c) ? tag(r.getProperty(c)) : o("missing", null, null)); ra.add(row); }
        res.addProperty("ok", true); res.add("cols", ca); res.add("rows", ra);
      } catch (Throwable t) { res.addProperty("ok", false); res.addProperty("err", first(t)); }
      outs.get(route).add(e.get("id").getAsString(), res);
    }
    db.close(); f.close();
    for (var en : outs.entrySet()) {
      Files.writeString(Path.of(outdir, phase + "-" + en.getKey() + ".json"), esc(new GsonBuilder().serializeNulls().create().toJson(en.getValue())), StandardCharsets.US_ASCII);
      int ok = 0, er = 0; for (var x : en.getValue().entrySet()) if (x.getValue().getAsJsonObject().get("ok").getAsBoolean()) ok++; else er++;
      System.out.println(en.getKey() + " " + phase + " queries " + (ok + er) + " ok " + ok + " err " + er);
    }
  }
}
