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

/** args: build DBDIR DATADIR | run DBDIR QUERIES.jsonl OUT.jsonl | repro DBDIR SPEC.json OUT.json (fresh db, setup statements, query).
 *  Queries: {"id":..,"q":..}. Output line: {"id":..,"ok":true,"rows":[..],"ms":..} or {"id":..,"ok":false,"err":".."} */
public class Arc {
  static Object conv(JsonElement e) {
    if (e.isJsonNull()) return null;
    if (e.isJsonArray()) { List<Object> l = new ArrayList<>(); for (JsonElement x : e.getAsJsonArray()) l.add(conv(x)); return l; }
    JsonPrimitive p = e.getAsJsonPrimitive();
    if (p.isBoolean()) return p.getAsBoolean();
    if (p.isString()) return p.getAsString();
    String s = p.getAsString();
    if (s.contains(".") || s.contains("e") || s.contains("E")) return Double.parseDouble(s);
    return Long.parseLong(s);
  }
  static List<JsonObject> readJsonl(Path p) throws IOException {
    List<JsonObject> out = new ArrayList<>();
    try (BufferedReader r = Files.newBufferedReader(p, StandardCharsets.UTF_8)) {
      String l; while ((l = r.readLine()) != null) if (!l.isBlank()) out.add(JsonParser.parseString(l).getAsJsonObject());
    }
    return out;
  }
  static void load(Database db, Path dir) throws IOException {
    db.command("sql", "CREATE VERTEX TYPE Person"); db.command("sql", "CREATE PROPERTY Person.id LONG");
    db.command("sql", "CREATE PROPERTY Person.firstName STRING"); db.command("sql", "CREATE PROPERTY Person.lastName STRING");
    db.command("sql", "CREATE PROPERTY Person.gender STRING"); db.command("sql", "CREATE PROPERTY Person.age LONG");
    db.command("sql", "CREATE PROPERTY Person.city LONG"); db.command("sql", "CREATE PROPERTY Person.browser STRING");
    db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE KNOWS"); db.command("sql", "CREATE PROPERTY KNOWS.since LONG");
    db.command("sql", "CREATE VERTEX TYPE N"); db.command("sql", "CREATE PROPERTY N.id LONG"); db.command("sql", "CREATE PROPERTY N.g LONG");
    db.command("sql", "CREATE PROPERTY N.i LONG"); db.command("sql", "CREATE PROPERTY N.f DOUBLE"); db.command("sql", "CREATE PROPERTY N.s STRING");
    db.command("sql", "CREATE PROPERTY N.b BOOLEAN"); db.command("sql", "CREATE PROPERTY N.li LIST"); db.command("sql", "CREATE PROPERTY N.ls LIST");
    db.command("sql", "CREATE INDEX ON N (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE R"); db.command("sql", "CREATE PROPERTY R.w LONG"); db.command("sql", "CREATE PROPERTY R.t STRING");
    // IDX (2026-10-20, the index differential): ';'-separated SQL run after the schema, before the load (secondary indexes); empty keeps the build
    for (String st : System.getenv().getOrDefault("IDX", "").split(";")) if (!st.isBlank()) db.command("sql", st.trim());
    db.command("sql", "CREATE EDGE TYPE R2");
    Map<String, Map<Long, MutableVertex>> by = new HashMap<>();
    for (String[] spec : new String[][] {{"Person", "ldbc_person.jsonl"}, {"N", "syn_nodes.jsonl"}}) {
      Map<Long, MutableVertex> m = new HashMap<>(); by.put(spec[0], m);
      db.begin(); int c = 0;
      for (JsonObject o : readJsonl(dir.resolve(spec[1]))) {
        MutableVertex v = db.newVertex(spec[0]);
        for (Map.Entry<String, JsonElement> en : o.entrySet()) { Object val = conv(en.getValue()); if (val != null) v.set(en.getKey(), val); }
        v.save(); m.put(o.get("id").getAsLong(), v);
        if (++c % 5000 == 0) { db.commit(); db.begin(); }
      }
      db.commit();
    }
    db.begin(); int c = 0;
    for (JsonObject o : readJsonl(dir.resolve("ldbc_knows.jsonl"))) {
      by.get("Person").get(o.get("src").getAsLong()).newEdge("KNOWS", by.get("Person").get(o.get("dst").getAsLong()), "since", o.get("since").getAsLong());
      if (++c % 20000 == 0) { db.commit(); db.begin(); }
    }
    db.commit();
    db.begin();
    for (JsonObject o : readJsonl(dir.resolve("syn_edges.jsonl"))) {
      String t = o.get("type").getAsString();
      MutableVertex s = by.get("N").get(o.get("src").getAsLong()), d = by.get("N").get(o.get("dst").getAsLong());
      List<Object> kv = new ArrayList<>();
      for (String k : new String[] {"w", "t"}) if (o.has(k) && !o.get(k).isJsonNull()) { kv.add(k); kv.add(conv(o.get(k))); }
      s.newEdge(t, d, kv.toArray());
    }
    db.commit();
  }
  static String esc(String s) { return new Gson().toJson(s); }
  static String runOne(Database db, String id, String q, ExecutorService ex, long tmoSec) { return runOne(db, id, q, new HashMap<>(), ex, tmoSec); }
  // params (2026-10-20, the parameter differential): a query line may carry "params", passed to the engine instead of literals
  static String runOne(Database db, String id, String q, Map<String, Object> params, ExecutorService ex, long tmoSec) {
    long t0 = System.nanoTime();
    Future<String> f = ex.submit(() -> {
      StringBuilder sb = new StringBuilder("[");
      try (ResultSet rs = db.query("opencypher", q, params)) {
        int n = 0;
        while (rs.hasNext()) {
          Result r = rs.next();
          if (n >= 20000) return "TOOBIG";
          if (n++ > 0) sb.append(',');
          sb.append(r.toJSON().toString());
        }
      }
      return sb.append(']').toString();
    });
    try {
      String res = f.get(tmoSec, TimeUnit.SECONDS);
      long ms = (System.nanoTime() - t0) / 1_000_000;
      if (res.equals("TOOBIG")) return "{\"id\":" + esc(id) + ",\"ok\":false,\"err\":\"TOOBIG\"}";
      return "{\"id\":" + esc(id) + ",\"ok\":true,\"ms\":" + ms + ",\"rows\":" + res + "}";
    } catch (TimeoutException te) {
      f.cancel(true);
      return "{\"id\":" + esc(id) + ",\"ok\":false,\"err\":\"TIMEOUT\"}";
    } catch (ExecutionException ee) {
      Throwable c = ee.getCause() == null ? ee : ee.getCause();
      return "{\"id\":" + esc(id) + ",\"ok\":false,\"err\":" + esc(c.getClass().getSimpleName() + ": " + String.valueOf(c.getMessage())) + "}";
    } catch (Exception e) {
      return "{\"id\":" + esc(id) + ",\"ok\":false,\"err\":" + esc(e.toString()) + "}";
    }
  }
  /** Record count per type, sorted by name. */
  static String counts(Database db) {
    StringBuilder sb = new StringBuilder();
    db.getSchema().getTypes().stream().map(t -> t.getName()).sorted().forEach(n -> sb.append(n).append('=').append(db.countType(n, false)).append(' '));
    return sb.toString().trim();
  }
  /** Waits up to 300 s for every Graph Analytical View to be READY; returns their names and states (empty without views). */
  static String awaitViews(Database db) throws InterruptedException {
    String st = ""; long end = System.currentTimeMillis() + 300_000;
    while (System.currentTimeMillis() < end) {
      StringBuilder sb = new StringBuilder(); boolean ready = true;
      try (ResultSet rs = db.query("sql", "SELECT name, status FROM schema:graphAnalyticalViews")) {
        while (rs.hasNext()) { Result r = rs.next(); sb.append(r.<Object>getProperty("name")).append('=').append(r.<Object>getProperty("status")).append(' '); ready &= "READY".equals(String.valueOf(r.<Object>getProperty("status"))); }
      } catch (Throwable t) { return "query failed: " + t; }
      st = sb.toString().trim(); if (ready) return st; Thread.sleep(200);
    }
    return st + " (timeout)";
  }
  public static void main(String[] a) throws Exception {
    String mode = a[0];
    System.setProperty("java.util.logging.level", "WARNING");
    DatabaseFactory f = new DatabaseFactory(a[1]);
    if (mode.equals("build")) {
      if (f.exists()) { System.out.println("db exists"); return; }
      Database db = f.create(); load(db, Paths.get(a[2]));
      // POSTSQL (2026-10-20, the view differential): ';'-separated SQL run after the load (a Graph Analytical View), then every view awaited
      for (String st : System.getenv().getOrDefault("POSTSQL", "").split(";")) if (!st.isBlank()) db.command("sql", st.trim());
      System.out.println("#META views " + awaitViews(db)); db.close();
      System.out.println("#META built engine=" + com.arcadedb.Constants.getVersion()); return;
    }
    // reimport (2026-10-20, the export/import differential): reimport DST SRC FILE exports SRC to FILE (JSONL) and imports FILE into a new
    // DST, printing both databases' record counts per type; the query sets then run on DST against SRC's answers.
    // schema (2026-10-20, the export/import differential): prints the types with their properties and the indexes, sorted, to compare two databases
    if (mode.equals("schema")) {
      Database db = f.open(); List<String> out = new ArrayList<>();
      for (var t : db.getSchema().getTypes()) {
        StringBuilder sb = new StringBuilder("TYPE " + t.getName() + " " + t.getClass().getSimpleName() + " super=" + t.getSuperTypes().stream().map(x -> x.getName()).sorted().toList() + " buckets=" + t.getBuckets(false).size());
        t.getPropertyNames().stream().sorted().forEach(pn -> { var pr = t.getProperty(pn); sb.append(" ").append(pn).append(":").append(pr.getType()).append(pr.isMandatory() ? "!" : "").append(pr.isNotNull() ? "nn" : ""); });
        out.add(sb.toString());
        for (var ix : t.getAllIndexes(false)) out.add("INDEX " + t.getName() + " " + ix.getPropertyNames() + " " + ix.getType() + (ix.isUnique() ? " UNIQUE" : "") + " nullStrategy=" + ix.getNullStrategy());
      }
      Collections.sort(out); out.forEach(System.out::println); db.close(); return;
    }
    // ridmap (2026-10-20, the export/import differential): ridmap DB OUT writes RID<TAB>key for every record, a vertex Type:id, an edge
    // Type:outkey->inkey:props#k (k counts identical edges), so answers from two databases with different RIDs can be compared
    if (mode.equals("ridmap")) {
      Database db = f.open(); Map<String, String> vk = new HashMap<>(); List<String> out = new ArrayList<>();
      for (var t : db.getSchema().getTypes()) if (t instanceof com.arcadedb.schema.VertexType)
        db.iterateType(t.getName(), false).forEachRemaining(r -> { String k = t.getName() + ":" + r.asVertex().get("id"); vk.put(r.getIdentity().toString(), k); out.add(r.getIdentity() + "\t" + k); });
      Map<String, Integer> seen = new HashMap<>();
      for (var t : db.getSchema().getTypes()) if (t instanceof com.arcadedb.schema.EdgeType)
        db.iterateType(t.getName(), false).forEachRemaining(r -> { var e = r.asEdge(); var pm = new java.util.TreeMap<>(e.toMap(false));
          String k = t.getName() + ":" + vk.get(e.getOut().toString()) + "->" + vk.get(e.getIn().toString()) + ":" + pm;
          int n = seen.merge(k, 1, Integer::sum); out.add(r.getIdentity() + "\t" + k + "#" + n); });
      Files.write(Paths.get(a[2]), out); System.out.println("#META ridmap " + out.size()); db.close(); return;
    }
    if (mode.equals("reimport")) {
      Database src = new DatabaseFactory(a[2]).open();
      System.out.println("#META export " + new com.arcadedb.integration.exporter.Exporter(src, a[3]).setFormat("jsonl").setOverwrite(true).exportDatabase());
      System.out.println("#META src " + counts(src)); src.close();
      if (f.exists()) f.open().drop();
      Database db = f.create();
      System.out.println("#META import " + new com.arcadedb.integration.importer.Importer(db, "file://" + a[3]).setAllowLocalUrls(true).load());
      System.out.println("#META dst " + counts(db)); db.close(); return;
    }
    if (mode.equals("repro")) {
      JsonObject spec = JsonParser.parseString(Files.readString(Paths.get(a[2]))).getAsJsonObject();
      if (f.exists()) f.open().drop();
      Database db = f.create();
      JsonArray outs = new JsonArray();
      try {
        if (spec.has("arc_sql")) for (JsonElement s : spec.getAsJsonArray("arc_sql")) db.command("sql", s.getAsString());
        for (JsonElement s : spec.getAsJsonArray("setup")) { db.begin(); db.command("opencypher", s.getAsString()); db.commit(); }
      } catch (Throwable t) { JsonObject o = new JsonObject(); o.addProperty("ok", false); o.addProperty("err", "SETUP " + t); outs.add(o); Files.writeString(Paths.get(a[3]), outs.toString()); db.close(); System.exit(0); }
      ExecutorService ex = Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
      for (JsonElement q : spec.getAsJsonArray("queries")) {
        JsonObject o = JsonParser.parseString(runOne(db, "repro", q.getAsString(), ex, 60)).getAsJsonObject();
        // raw view: Java value and class of every column, bypassing Result.toJSON()
        StringBuilder raw = new StringBuilder("[");
        try (ResultSet rs = db.query("opencypher", q.getAsString(), new HashMap<>())) {
          int n = 0;
          while (rs.hasNext() && n++ < 50) { Result r = rs.next(); raw.append(n > 1 ? "," : "").append("{");
            int k = 0; for (String pn : r.getPropertyNames()) { Object v = r.getProperty(pn); raw.append(k++ > 0 ? "," : "").append(esc(pn)).append(":").append(esc(v == null ? "null" : v + " (" + v.getClass().getSimpleName() + ")")); }
            raw.append("}"); }
        } catch (Throwable t) { raw.append("\"ERR ").append(t.getClass().getSimpleName()).append("\""); }
        o.add("raw", JsonParser.parseString(raw.append("]").toString()));
        outs.add(o);
      }
      Files.writeString(Paths.get(a[3]), outs.toString());
      db.close(); System.exit(0);
    }
    Database db = f.open();
    System.err.println("#META views " + awaitViews(db));   // a persisted view is restored on open: query it READY, not the fallback
    ExecutorService ex = Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    long tmo = Long.parseLong(System.getenv().getOrDefault("QTMO", "30"));
    // CONC (2026-10-20, the concurrency differential): k threads on this one database, each running every query in its own
    // seeded order into OUT.t<i>; the answers must equal the single-threaded run's. Unset or 1 keeps the plain run.
    int conc = Integer.parseInt(System.getenv().getOrDefault("CONC", "1"));
    if (conc > 1) {
      List<JsonObject> qs = readJsonl(Paths.get(a[2]));
      List<Thread> ts = new ArrayList<>();
      for (int t = 0; t < conc; t++) {
        final int ti = t;
        Thread th = new Thread(() -> {
          List<JsonObject> mine = new ArrayList<>(qs); Collections.shuffle(mine, new Random(1000 + ti));
          ExecutorService tex = Executors.newCachedThreadPool(r -> { Thread x = new Thread(r); x.setDaemon(true); return x; });
          try (PrintWriter pw = new PrintWriter(Files.newBufferedWriter(Paths.get(a[3] + ".t" + ti), StandardCharsets.UTF_8))) {
            for (JsonObject q : mine) {
              Map<String, Object> params = new HashMap<>();
              if (q.has("params")) for (Map.Entry<String, JsonElement> e : q.getAsJsonObject("params").entrySet()) params.put(e.getKey(), conv(e.getValue()));
              pw.println(runOne(db, q.get("id").getAsString(), q.get("q").getAsString(), params, tex, tmo));
            }
          } catch (IOException e) { System.err.println("thread " + ti + ": " + e); }
        });
        th.start(); ts.add(th);
      }
      for (Thread th : ts) th.join();
      db.close(); System.exit(0);
    }
    try (PrintWriter pw = new PrintWriter(Files.newBufferedWriter(Paths.get(a[3]), StandardCharsets.UTF_8))) {
      int n = 0;
      for (JsonObject q : readJsonl(Paths.get(a[2]))) {
        Map<String, Object> params = new HashMap<>();
        if (q.has("params")) for (Map.Entry<String, JsonElement> e : q.getAsJsonObject("params").entrySet()) params.put(e.getKey(), conv(e.getValue()));
        pw.println(runOne(db, q.get("id").getAsString(), q.get("q").getAsString(), params, ex, tmo));
        if (++n % 200 == 0) { pw.flush(); System.out.println("done " + n); }
      }
    }
    db.close(); System.exit(0);
  }
}
