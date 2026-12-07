import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.google.gson.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

/** Arc2 DBDIR CASES.jsonl OUT.jsonl START MODE(tx|auto): one fresh db, per case: reset, setup, ONE write query, read-back of the whole graph. */
public class Arc2 {
  static String esc(String s) { return new Gson().toJson(s); }
  static String exec(Database db, String q, boolean cmd, boolean tx) throws Throwable {
    boolean began = false;
    if (cmd && tx) { db.begin(); began = true; }
    try {
      StringBuilder sb = new StringBuilder("[");
      try (ResultSet rs = cmd ? db.command("opencypher", q) : db.query("opencypher", q)) {
        int n = 0;
        while (rs.hasNext()) {
          Result r = rs.next();
          if (n++ > 0) sb.append(',');
          sb.append(r.toJSON().toString());
          if (n > 5000) throw new RuntimeException("TOOBIG");
        }
      }
      if (began) db.commit();
      return sb.append(']').toString();
    } catch (Throwable t) {
      if (began && db.isTransactionActive()) { try { db.rollback(); } catch (Throwable ig) { } }
      throw t;
    }
  }
  static long count(Database db, String q) throws Throwable {
    JsonArray a = JsonParser.parseString(exec(db, q, false, false)).getAsJsonArray();
    return a.get(0).getAsJsonObject().get("c").getAsLong();
  }
  static List<JsonObject> readJsonl(Path p) throws IOException {
    List<JsonObject> out = new ArrayList<>();
    try (BufferedReader r = Files.newBufferedReader(p, StandardCharsets.UTF_8)) {
      String l; while ((l = r.readLine()) != null) if (!l.isBlank()) out.add(JsonParser.parseString(l).getAsJsonObject());
    }
    return out;
  }
  public static void main(String[] a) throws Exception {
    System.setProperty("java.util.logging.level", "WARNING");
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    // REOPEN (2026-10-20, the reopen differential): REOPEN=1 closes and reopens the database after each case's write, before its read-back,
    // so the read-back sees what was persisted; unset keeps the original run byte for byte
    final boolean REOPEN = "1".equals(System.getenv("REOPEN"));
    final Database[] H = { f.create() };
    Database db = H[0];
    // EDGEDECL (2026-10-20, repros/view-light-fuzz-20261020): declare R and S with these modifiers before the cases (UNIDIRECTIONAL,
    // LIGHTWEIGHT or both) and read the relationships back from the target side too; empty keeps the original run byte for byte
    final String DECL = System.getenv().getOrDefault("EDGEDECL", "");
    if (!DECL.isEmpty()) for (String t : new String[]{"R", "S"}) db.command("sql", "CREATE EDGE TYPE " + t + " " + DECL).close();
    // PRESQL (2026-10-20): ';'-separated SQL run once before the cases (indexes, property declarations); empty keeps the original run
    for (String st : System.getenv().getOrDefault("PRESQL", "").split(";")) if (!st.isBlank()) db.command("sql", st.trim()).close();
    List<JsonObject> cases = readJsonl(Paths.get(a[1]));
    int start = Integer.parseInt(a[3]); boolean tx = a[4].equals("tx");
    long tmo = Long.parseLong(System.getenv().getOrDefault("QTMO", "20"));
    ExecutorService ex = Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    final String NQ = "MATCH (n) RETURN labels(n) AS l, properties(n) AS p";
    final String RQ = "MATCH (a)-[r]->(b) RETURN labels(a) AS al, properties(a) AS ap, type(r) AS t, properties(r) AS rp, labels(b) AS bl, properties(b) AS bp";
    final String RQIN = "MATCH (b)<-[r]-(a) RETURN labels(a) AS al, properties(a) AS ap, type(r) AS t, properties(r) AS rp, labels(b) AS bl, properties(b) AS bp";
    try (PrintWriter pw = new PrintWriter(new BufferedWriter(new OutputStreamWriter(new FileOutputStream(a[2], start > 0), StandardCharsets.UTF_8)))) {
      for (int i = start; i < cases.size(); i++) {
        JsonObject c = cases.get(i);
        String id = c.get("id").getAsString();
        StringBuilder o = new StringBuilder("{\"id\":" + esc(id));
        try {
          exec(H[0], "MATCH (n) DETACH DELETE n", true, true);
          String su = c.get("setup").getAsString();
          if (!su.isEmpty()) exec(H[0], su, true, true);
          o.append(",\"pre\":[").append(count(H[0], "MATCH (n) RETURN count(*) AS c")).append(',').append(count(H[0], "MATCH ()-[r]->() RETURN count(*) AS c")).append(']');
        } catch (Throwable t) {
          pw.println(o.append(",\"ok\":false,\"setup_err\":").append(esc(String.valueOf(t))).append('}')); pw.flush(); continue;
        }
        final String q = c.get("q").getAsString();
        final Database cdb = H[0];
        Future<String> fut = ex.submit(() -> { try { return exec(cdb, q, true, tx); } catch (Exception e) { throw e; } catch (Throwable t) { throw new RuntimeException(t); } });
        String rows = null, err = null;
        try { rows = fut.get(tmo, TimeUnit.SECONDS); }
        catch (TimeoutException te) { pw.println(o.append(",\"ok\":false,\"err\":\"TIMEOUT\",\"timeout\":true}")); pw.flush(); System.exit(3); }
        catch (ExecutionException ee) { Throwable t = ee.getCause() == null ? ee : ee.getCause(); err = t.getClass().getSimpleName() + ": " + t.getMessage(); }
        if (err == null) o.append(",\"ok\":true,\"rows\":").append(rows); else o.append(",\"ok\":false,\"err\":").append(esc(err));
        if (REOPEN) { H[0].close(); H[0] = f.open(); }
        try { o.append(",\"nodes\":").append(exec(H[0], NQ, false, false)).append(",\"rels\":").append(exec(H[0], RQ, false, false));
          if (!DECL.isEmpty()) o.append(",\"rels_in\":").append(exec(H[0], RQIN, false, false)); }
        catch (Throwable t) { o.append(",\"rb_err\":").append(esc(String.valueOf(t))); }
        pw.println(o.append('}'));
        if (i % 200 == 199) pw.flush();
      }
    }
    H[0].close(); System.exit(0);
  }
}
