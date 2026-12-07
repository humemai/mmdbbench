// REMOVE WHEN: the sql-temporal candidates are filed or dropped.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.google.gson.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.time.*;
import java.util.*;
import java.util.concurrent.*;

/** Tmp VARIANT DBDIR DATA.json QUERIES.jsonl OUT.jsonl   VARIANT: typed | idx (indexes before load) | idxpost.
 *  DATA: {"E":[{"id":1,"d1":"2020-02-29","ts":"2020-02-29T12:34:56.789","tm":"..","tn":"..","s":".."},..]}  temporal values are parsed to java.time objects here. */
public class Tmp {
  static final String[] COLS = {"d1:DATE", "d2:DATE", "t0:DATETIME_SECOND", "t1:DATETIME", "t2:DATETIME_MICROS", "t3:DATETIME_NANOS", "s:STRING"};
  static void indexes(Database db) {
    db.command("sql", "CREATE INDEX ON E (id) UNIQUE");
    for (String c : COLS) db.command("sql", "CREATE INDEX ON E (" + c.split(":")[0] + ") NOTUNIQUE");
  }
  static void setup(Database db, String variant, JsonArray rows) {
    db.getSchema().setTimeZone(java.util.TimeZone.getTimeZone("UTC"));
    db.command("sql", "CREATE DOCUMENT TYPE E");
    db.command("sql", "CREATE PROPERTY E.id LONG");
    for (String c : COLS) { String[] p = c.split(":"); db.command("sql", "CREATE PROPERTY E." + p[0] + " " + p[1]); }
    if (variant.equals("idx")) indexes(db);
    db.begin(); int n = 0;
    for (JsonElement el : rows) {
      JsonObject o = el.getAsJsonObject(); MutableDocument d = db.newDocument("E");
      d.set("id", o.get("id").getAsLong());
      for (String c : COLS) {
        String k = c.split(":")[0]; JsonElement v = o.get(k); if (v == null || v.isJsonNull()) continue;
        String s = v.getAsString();
        switch (k) { case "d1", "d2" -> d.set(k, LocalDate.parse(s)); case "s" -> d.set(k, s); default -> d.set(k, LocalDateTime.parse(s)); }
      }
      d.save(); if (++n % 2000 == 0) { db.commit(); db.begin(); }
    }
    db.commit();
    if (variant.equals("idxpost")) indexes(db);
  }
  static JsonElement jv(Object v) {
    if (v == null) return JsonNull.INSTANCE;
    if (v instanceof Boolean b) return new JsonPrimitive(b);
    if (v instanceof Double d) { if (d.isNaN() || d.isInfinite()) return new JsonPrimitive("#" + d); return new JsonPrimitive(d); }
    if (v instanceof Float d) return new JsonPrimitive(d.doubleValue());
    if (v instanceof Integer || v instanceof Long || v instanceof Short || v instanceof Byte) return new JsonPrimitive(((Number) v).longValue());
    if (v instanceof java.math.BigDecimal bd) return new JsonPrimitive(bd);
    if (v instanceof String s) return new JsonPrimitive(s);
    if (v instanceof Collection<?> c) { JsonArray a = new JsonArray(); for (Object x : c) a.add(jv(x)); return a; }
    if (v instanceof Duration du) return new JsonPrimitive(java.math.BigInteger.valueOf(du.getSeconds()).multiply(java.math.BigInteger.valueOf(1_000_000_000L)).add(java.math.BigInteger.valueOf(du.getNano())));
    if (v instanceof java.util.Date dd) return new JsonPrimitive("#LocalDateTime:" + LocalDateTime.ofInstant(dd.toInstant(), ZoneOffset.UTC) + "[Date]");
    return new JsonPrimitive("#" + v.getClass().getSimpleName() + ":" + v);
  }
  static JsonObject runOne(Database db, String q, ExecutorService ex, long tmo) {
    Future<JsonObject> f = ex.submit(() -> {
      JsonObject out = new JsonObject(); JsonArray rows = new JsonArray();
      try (ResultSet rs = db.query("sql", q)) {
        int n = 0;
        while (rs.hasNext()) {
          Result r = rs.next();
          if (n++ >= 20000) { out.addProperty("ok", false); out.addProperty("err", "TOOBIG"); return out; }
          JsonObject row = new JsonObject();
          for (String pn : r.getPropertyNames()) { if (pn.startsWith("@")) continue; row.add(pn, jv(r.getProperty(pn))); }
          rows.add(row);
        }
      }
      out.addProperty("ok", true); out.add("rows", rows); return out;
    });
    try { return f.get(tmo, TimeUnit.SECONDS);
    } catch (TimeoutException te) { f.cancel(true); JsonObject o = new JsonObject(); o.addProperty("ok", false); o.addProperty("err", "TIMEOUT"); return o;
    } catch (ExecutionException ee) { Throwable c = ee.getCause() == null ? ee : ee.getCause(); JsonObject o = new JsonObject(); o.addProperty("ok", false); o.addProperty("err", c.getClass().getSimpleName() + ": " + c.getMessage()); return o;
    } catch (Exception e) { JsonObject o = new JsonObject(); o.addProperty("ok", false); o.addProperty("err", e.toString()); return o; }
  }
  public static void main(String[] a) throws Exception {
    java.util.logging.Logger.getLogger("").setLevel(java.util.logging.Level.WARNING);
    ExecutorService ex = Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    DatabaseFactory f = new DatabaseFactory(a[1]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    setup(db, a[0], JsonParser.parseString(Files.readString(Paths.get(a[2]))).getAsJsonObject().getAsJsonArray("E"));
    try (BufferedReader r = Files.newBufferedReader(Paths.get(a[3]), StandardCharsets.UTF_8); PrintWriter pw = new PrintWriter(Files.newBufferedWriter(Paths.get(a[4]), StandardCharsets.UTF_8))) {
      String l;
      while ((l = r.readLine()) != null) {
        if (l.isBlank()) continue;
        JsonObject q = JsonParser.parseString(l).getAsJsonObject();
        JsonObject o = runOne(db, q.get("q").getAsString(), ex, 30); o.addProperty("id", q.get("id").getAsString());
        pw.println(o);
      }
    }
    db.close(); System.exit(0);
  }
}
