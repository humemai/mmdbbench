import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.google.gson.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

/** modes: run VARIANT DBDIR DATA.json QUERIES.jsonl OUT.jsonl | serve DBDIR   (stdin: one JSON request per line)
 *  VARIANT: typed (declared properties, no index) | idx (declared + indexes on every column) | schemaless (no declared properties)
 *  Request: {"variant":..,"data":{"T":[..],"U":[..]},"queries":[..],"extra_sql":[..],"raw":true}  Response: one JSON line with "results":[..]
 *  Query result: {"ok":true,"rows":[{col:val}],"ms":..} or {"ok":false,"err":".."}; columns whose name starts with '@' are dropped. */
public class Sql {
  static final Gson G = new Gson();
  static Object conv(JsonElement e) {
    if (e.isJsonNull()) return null;
    JsonPrimitive p = e.getAsJsonPrimitive();
    if (p.isBoolean()) return p.getAsBoolean();
    if (p.isString()) return p.getAsString();
    String s = p.getAsString();
    if (s.contains(".") || s.contains("e") || s.contains("E")) return Double.parseDouble(s);
    return Long.parseLong(s);
  }
  static final String[][] SCHEMA = {
    {"T", "id:LONG", "i:INTEGER", "l:LONG", "d:DOUBLE", "s:STRING", "b:BOOLEAN", "g:INTEGER"},
    {"U", "id:LONG", "k:INTEGER", "v:DOUBLE", "w:STRING"}};
  static void indexes(Database db) {
    for (String[] t : SCHEMA) {
      db.command("sql", "CREATE INDEX ON " + t[0] + " (id) UNIQUE");
      for (int k = 2; k < t.length; k++) db.command("sql", "CREATE INDEX ON " + t[0] + " (" + t[k].split(":")[0] + ") NOTUNIQUE");
    }
  }
  /** variants: typed | idx (indexes before load) | idxpost (indexes after load) | bk4 (4 buckets) | bk4idx (4 buckets + indexes before load) | idxchurn (indexes before load; every row first stored with another row's values, then updated; 400 junk rows added and deleted) | schemaless */
  static void setup(Database db, String variant, JsonObject data, List<String> extra) {
    for (String[] t : SCHEMA) {
      db.command("sql", "CREATE DOCUMENT TYPE " + t[0] + (variant.startsWith("bk4") ? " BUCKETS 4" : ""));
      if (!variant.equals("schemaless")) for (int k = 1; k < t.length; k++) { String[] pc = t[k].split(":"); db.command("sql", "CREATE PROPERTY " + t[0] + "." + pc[0] + " " + pc[1]); }
    }
    if (variant.equals("idx") || variant.equals("bk4idx") || variant.equals("idxchurn")) indexes(db);
    for (String s : extra) db.command("sql", s);
    boolean churn = variant.equals("idxchurn");
    for (String[] t : SCHEMA) {
      if (!data.has(t[0])) continue;
      JsonArray arr = data.getAsJsonArray(t[0]); int n = arr.size(); List<com.arcadedb.database.RID> rids = new ArrayList<>();
      db.begin(); int c = 0;
      for (int k = 0; k < n; k++) {
        JsonObject own = arr.get(k).getAsJsonObject(), src = churn ? arr.get((k + 1) % n).getAsJsonObject() : own;   // churn: first store the values of another row
        MutableDocument v = db.newDocument(t[0]);
        for (Map.Entry<String, JsonElement> en : src.entrySet()) { if (churn && en.getKey().equals("id")) continue; Object val = conv(en.getValue()); if (val != null) v.set(en.getKey(), val); }
        if (churn) v.set("id", conv(own.get("id")));
        v.save(); rids.add(v.getIdentity());
        if (++c % 2000 == 0) { db.commit(); db.begin(); }
      }
      db.commit();
      if (churn) {   // update every row to its final values (index entries move), then add and delete junk rows
        db.begin(); c = 0;
        for (int k = 0; k < n; k++) {
          JsonObject own = arr.get(k).getAsJsonObject(); MutableDocument d = db.lookupByRID(rids.get(k), true).asDocument().modify();
          for (Map.Entry<String, JsonElement> en : own.entrySet()) { Object val = conv(en.getValue()); if (val == null) d.remove(en.getKey()); else d.set(en.getKey(), val); }
          d.save(); if (++c % 2000 == 0) { db.commit(); db.begin(); }
        }
        db.commit(); db.begin();
        for (int k = 0; k < 400; k++) { MutableDocument v = db.newDocument(t[0]); v.set("id", 1000000L + k); if (t[0].equals("T")) { v.set("i", k % 7); v.set("s", "junk" + k); v.set("d", k * 0.5); v.set("l", (long) k); v.set("g", k % 3); v.set("b", k % 2 == 0); } else v.set("k", k % 5); v.save(); }
        db.commit();
        db.begin(); db.command("sql", "DELETE FROM " + t[0] + " WHERE id >= 1000000"); db.commit();
      }
    }
    if (variant.equals("idxpost")) indexes(db);
  }
  /** lone UTF-16 surrogates cannot be written as UTF-8: show them as <U+D83D> */
  static String clean(String s) {
    StringBuilder sb = null;
    for (int i = 0; i < s.length(); i++) {
      char c = s.charAt(i);
      boolean bad = false;
      if (Character.isHighSurrogate(c)) { if (i + 1 < s.length() && Character.isLowSurrogate(s.charAt(i + 1))) { if (sb != null) sb.append(c).append(s.charAt(i + 1)); i++; continue; } bad = true; }
      else if (Character.isLowSurrogate(c)) bad = true;
      if (bad) { if (sb == null) { sb = new StringBuilder(s.substring(0, i)); } sb.append(String.format("<U+%04X>", (int) c)); }
      else if (sb != null) sb.append(c);
    }
    return sb == null ? s : sb.toString();
  }
  static JsonElement jv(Object v, boolean raw, List<String> types) {
    if (types != null) types.add(v == null ? "null" : v.getClass().getSimpleName());
    if (v == null) return JsonNull.INSTANCE;
    if (v instanceof Boolean b) return new JsonPrimitive(b);
    if (v instanceof Double d) { if (d.isNaN() || d.isInfinite()) return new JsonPrimitive("#" + d); return new JsonPrimitive(d); }
    if (v instanceof Float d) { if (d.isNaN() || d.isInfinite()) return new JsonPrimitive("#" + d); return new JsonPrimitive(d.doubleValue()); }
    if (v instanceof Integer || v instanceof Long || v instanceof Short || v instanceof Byte) return new JsonPrimitive(((Number) v).longValue());
    if (v instanceof java.math.BigInteger bi) return new JsonPrimitive(bi);
    if (v instanceof java.math.BigDecimal bd) return new JsonPrimitive(bd);
    if (v instanceof String s) return new JsonPrimitive(clean(s));
    if (v instanceof Collection<?> c) { JsonArray a = new JsonArray(); for (Object x : c) a.add(jv(x, raw, null)); return a; }
    return new JsonPrimitive("#" + v.getClass().getSimpleName() + ":" + v);
  }
  static JsonObject runOne(Database db, String q, ExecutorService ex, long tmo, boolean raw) {
    long t0 = System.nanoTime();
    Future<JsonObject> f = ex.submit(() -> {
      JsonObject out = new JsonObject(); JsonArray rows = new JsonArray(); JsonArray tys = new JsonArray();
      try (ResultSet rs = db.query("sql", q)) {
        int n = 0;
        while (rs.hasNext()) {
          Result r = rs.next();
          if (n++ >= 20000) { out.addProperty("ok", false); out.addProperty("err", "TOOBIG"); return out; }
          JsonObject row = new JsonObject(); List<String> ty = raw ? new ArrayList<>() : null;
          for (String pn : r.getPropertyNames()) { if (pn.startsWith("@")) continue; row.add(pn, jv(r.getProperty(pn), raw, ty)); }
          rows.add(row); if (raw) tys.add(G.toJsonTree(ty));
        }
      }
      out.addProperty("ok", true); out.add("rows", rows); if (raw) out.add("types", tys);
      return out;
    });
    try {
      JsonObject o = f.get(tmo, TimeUnit.SECONDS); o.addProperty("ms", (System.nanoTime() - t0) / 1_000_000); return o;
    } catch (TimeoutException te) { f.cancel(true); JsonObject o = new JsonObject(); o.addProperty("ok", false); o.addProperty("err", "TIMEOUT"); return o;
    } catch (ExecutionException ee) { Throwable c = ee.getCause() == null ? ee : ee.getCause(); JsonObject o = new JsonObject(); o.addProperty("ok", false); o.addProperty("err", c.getClass().getSimpleName() + ": " + c.getMessage()); return o;
    } catch (Exception e) { JsonObject o = new JsonObject(); o.addProperty("ok", false); o.addProperty("err", e.toString()); return o; }
  }
  public static void main(String[] a) throws Exception {
    System.setProperty("java.util.logging.level", "WARNING");
    java.util.logging.Logger.getLogger("").setLevel(java.util.logging.Level.WARNING);
    ExecutorService ex = Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    long tmo = Long.parseLong(System.getenv().getOrDefault("QTMO", "30"));
    if (a[0].equals("run")) {
      DatabaseFactory f = new DatabaseFactory(a[2]);
      if (f.exists()) f.open().drop();
      Database db = f.create();
      setup(db, a[1], JsonParser.parseString(Files.readString(Paths.get(a[3]))).getAsJsonObject(), List.of());
      try (BufferedReader r = Files.newBufferedReader(Paths.get(a[4]), StandardCharsets.UTF_8); PrintWriter pw = new PrintWriter(Files.newBufferedWriter(Paths.get(a[5]), StandardCharsets.UTF_8))) {
        String l; int n = 0;
        while ((l = r.readLine()) != null) {
          if (l.isBlank()) continue;
          JsonObject q = JsonParser.parseString(l).getAsJsonObject();
          JsonObject o = runOne(db, q.get("q").getAsString(), ex, tmo, false); o.addProperty("id", q.get("id").getAsString());
          pw.println(o);
          if (++n % 500 == 0) { pw.flush(); System.out.println("done " + n); }
        }
      }
      db.close(); System.exit(0);
    }
    // serve
    BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
    PrintStream out = new PrintStream(new FileOutputStream(FileDescriptor.out), true, StandardCharsets.UTF_8);
    String l;
    while ((l = in.readLine()) != null) {
      if (l.isBlank()) continue;
      JsonObject req = JsonParser.parseString(l).getAsJsonObject();
      JsonObject resp = new JsonObject(); JsonObject multi = new JsonObject();
      List<String> vs = new ArrayList<>();
      if (req.has("variants")) for (JsonElement e : req.getAsJsonArray("variants")) vs.add(e.getAsString()); else vs.add(req.get("variant").getAsString());
      for (String variant : vs) {
        DatabaseFactory f = new DatabaseFactory(a[1]);
        if (f.exists()) f.open().drop();
        Database db = f.create(); JsonArray res = new JsonArray();
        try {
          List<String> extra = new ArrayList<>(); if (req.has("extra_sql")) for (JsonElement e : req.getAsJsonArray("extra_sql")) extra.add(e.getAsString());
          setup(db, variant, req.getAsJsonObject("data"), extra);
          boolean raw = req.has("raw") && req.get("raw").getAsBoolean();
          for (JsonElement q : req.getAsJsonArray("queries")) res.add(runOne(db, q.getAsString(), ex, tmo, raw));
          multi.add(variant, res);
          if (vs.size() == 1) resp.add("results", res);
        } catch (Throwable t) { resp.addProperty("setup_err", t.toString()); }
        db.close();
      }
      resp.add("multi", multi);
      out.println(resp);
    }
    System.exit(0);
  }
}
