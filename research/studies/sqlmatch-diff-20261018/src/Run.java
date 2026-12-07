import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.google.gson.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

/** args: DBDIR DATA.json idx|noidx QUERIES.jsonl OUT.jsonl  (fresh db each run) */
public class Run {
  static Object conv(JsonElement e) {
    JsonPrimitive p = e.getAsJsonPrimitive();
    if (p.isString()) return p.getAsString();
    return p.getAsLong();
  }
  static String esc(String s) { return new Gson().toJson(s); }
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    JsonObject data = JsonParser.parseString(Files.readString(Paths.get(a[1]))).getAsJsonObject();
    boolean idx = a[2].equals("idx");
    String[] ddl = {"CREATE VERTEX TYPE V", "CREATE VERTEX TYPE A EXTENDS V", "CREATE VERTEX TYPE B EXTENDS A", "CREATE VERTEX TYPE C EXTENDS V",
      "CREATE PROPERTY V.id LONG", "CREATE PROPERTY V.g LONG", "CREATE PROPERTY V.i LONG", "CREATE PROPERTY V.s STRING",
      "CREATE EDGE TYPE R", "CREATE EDGE TYPE R2", "CREATE EDGE TYPE R3",
      "CREATE PROPERTY R.eid LONG", "CREATE PROPERTY R.w LONG", "CREATE PROPERTY R.t STRING", "CREATE PROPERTY R2.eid LONG", "CREATE PROPERTY R2.w LONG", "CREATE PROPERTY R3.eid LONG"};
    for (String s : ddl) db.command("sql", s);
    if (idx) {
      db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
      for (String p : new String[] {"g", "i", "s"}) db.command("sql", "CREATE INDEX ON V (" + p + ") NOTUNIQUE");
      db.command("sql", "CREATE INDEX ON R (w) NOTUNIQUE"); db.command("sql", "CREATE INDEX ON R2 (w) NOTUNIQUE");
    }
    Map<Long, MutableVertex> vs = new HashMap<>();
    db.begin();
    for (JsonElement el : data.getAsJsonArray("vertices")) {
      JsonObject o = el.getAsJsonObject();
      MutableVertex v = db.newVertex(o.get("type").getAsString());
      for (Map.Entry<String, JsonElement> en : o.entrySet()) if (!en.getKey().equals("type")) v.set(en.getKey(), conv(en.getValue()));
      v.save(); vs.put(o.get("id").getAsLong(), v);
    }
    db.commit(); db.begin();
    for (JsonElement el : data.getAsJsonArray("edges")) {
      JsonObject o = el.getAsJsonObject(); List<Object> kv = new ArrayList<>();
      for (String k : new String[] {"eid", "w", "t"}) if (o.has(k)) { kv.add(k); kv.add(conv(o.get(k))); }
      vs.get(o.get("src").getAsLong()).newEdge(o.get("type").getAsString(), vs.get(o.get("dst").getAsLong()), kv.toArray());
    }
    db.commit();
    // mode gav (2026-10-20, the view differential): a Graph Analytical View over V (sub-types included) and R, R2, R3 after the load
    if (a[2].startsWith("gav")) {
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (V) EDGE TYPES (R, R2, R3) PROPERTIES (id, g, i, s) EDGE PROPERTIES (eid, w) UPDATE MODE " + (a[2].equals("gavasync") ? "ASYNCHRONOUS" : "SYNCHRONOUS"));
      String st = "?"; for (int i = 0; i < 600 && !st.equals("READY"); i++) { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews")) { st = String.valueOf(rs.next().<Object>getProperty("status")); } if (!st.equals("READY")) Thread.sleep(100); }
      System.out.println("#META view " + st);
    }
    System.out.println("#META engine=" + com.arcadedb.Constants.getVersion() + " mode=" + a[2]);
    ExecutorService ex = Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    try (PrintWriter pw = new PrintWriter(Files.newBufferedWriter(Paths.get(a[4]), StandardCharsets.UTF_8))) {
      for (String line : Files.readAllLines(Paths.get(a[3]))) {
        if (line.isBlank()) continue;
        JsonObject q = JsonParser.parseString(line).getAsJsonObject();
        String lang = q.get("lang").getAsString(), qs = q.get("q").getAsString(), id = q.get("id").getAsString();
        Future<String> fu = ex.submit(() -> {
          StringBuilder sb = new StringBuilder("[");
          try (ResultSet rs = db.query(lang, qs, new HashMap<>())) {
            int n = 0;
            while (rs.hasNext()) { Result r = rs.next(); if (n++ > 0) sb.append(','); sb.append(r.toJSON().toString()); }
          }
          return sb.append(']').toString();
        });
        try { pw.println("{\"id\":" + esc(id) + ",\"ok\":true,\"rows\":" + fu.get(60, TimeUnit.SECONDS) + "}"); }
        catch (TimeoutException te) { fu.cancel(true); pw.println("{\"id\":" + esc(id) + ",\"ok\":false,\"err\":\"TIMEOUT\"}"); }
        catch (ExecutionException ee) { Throwable c = ee.getCause() == null ? ee : ee.getCause(); pw.println("{\"id\":" + esc(id) + ",\"ok\":false,\"err\":" + esc(c.getClass().getSimpleName() + ": " + c.getMessage()) + "}"); }
      }
    }
    db.close(); System.exit(0);
  }
}
