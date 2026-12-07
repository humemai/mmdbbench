// REMOVE WHEN: the sql-writes candidates are filed or dropped.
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

/** SqlW DBDIR CASES.jsonl OUT.jsonl START MODE(prop|catch) IDX(0|1)
 *  per case: reset the four tables, load the rows, ONE write statement inside db.transaction(...), read back every table.
 *  prop = an exception leaves the transaction lambda (rollback); catch = the exception is caught inside the lambda and the transaction commits (statement-level atomicity). */
public class SqlW {
  static final String[][] COLS = {{"T", "id", "a", "b", "c", "s", "d"}, {"U", "id", "k", "v"}, {"V", "id", "k", "v", "df"}, {"W", "id", "nn", "x"}};
  static Object conv(JsonElement e) {
    if (e.isJsonNull()) return null;
    JsonPrimitive p = e.getAsJsonPrimitive();
    if (p.isBoolean()) return p.getAsBoolean();
    if (p.isString()) return p.getAsString();
    String s = p.getAsString();
    if (s.contains(".") || s.contains("e") || s.contains("E")) return Double.parseDouble(s);
    return Long.parseLong(s);
  }
  static JsonElement jv(Object v) {
    if (v == null) return JsonNull.INSTANCE;
    if (v instanceof Boolean b) return new JsonPrimitive(b);
    if (v instanceof Double d) { if (d.isNaN() || d.isInfinite()) return new JsonPrimitive("#" + d); return new JsonPrimitive(d); }
    if (v instanceof Float d) return new JsonPrimitive(d.doubleValue());
    if (v instanceof Integer || v instanceof Long || v instanceof Short || v instanceof Byte) return new JsonPrimitive(((Number) v).longValue());
    if (v instanceof String s) return new JsonPrimitive(s);
    return new JsonPrimitive("#" + v.getClass().getSimpleName() + ":" + v);
  }
  static void schema(Database db, boolean idx) {
    String[] ddl = {"CREATE DOCUMENT TYPE T", "CREATE PROPERTY T.id LONG", "CREATE PROPERTY T.a INTEGER", "CREATE PROPERTY T.b INTEGER", "CREATE PROPERTY T.c INTEGER", "CREATE PROPERTY T.s STRING", "CREATE PROPERTY T.d DOUBLE",
      "CREATE DOCUMENT TYPE U", "CREATE PROPERTY U.id LONG", "CREATE PROPERTY U.k INTEGER", "CREATE PROPERTY U.v INTEGER",
      "CREATE DOCUMENT TYPE V", "CREATE PROPERTY V.id LONG", "CREATE PROPERTY V.k INTEGER", "CREATE PROPERTY V.v INTEGER", "CREATE PROPERTY V.df INTEGER (default 7)", "CREATE INDEX ON V (k) UNIQUE",
      "CREATE DOCUMENT TYPE W", "CREATE PROPERTY W.id LONG", "CREATE PROPERTY W.nn INTEGER (mandatory true, notnull true)", "CREATE PROPERTY W.x INTEGER"};
    for (String s : ddl) db.command("sql", s).close();
    if (idx) for (String s : new String[]{"T (id)", "T (a)", "T (b)", "T (c)", "T (s)", "T (d)", "U (id)", "U (k)", "U (v)", "V (v)", "V (id)", "W (x)", "W (id)"}) db.command("sql", "CREATE INDEX ON " + s + " NOTUNIQUE").close();
  }
  static JsonObject state(Database db) {
    JsonObject st = new JsonObject();
    for (String[] t : COLS) {
      JsonArray arr = new JsonArray();
      try (ResultSet rs = db.query("sql", "SELECT FROM " + t[0])) {
        while (rs.hasNext()) { Result r = rs.next(); JsonArray row = new JsonArray(); for (int k = 1; k < t.length; k++) row.add(jv(r.getProperty(t[k]))); arr.add(row); }
      }
      st.add(t[0], arr);
    }
    return st;
  }
  static String errs(Throwable t) { Throwable c = t; while (c.getCause() != null && c.getCause() != c) c = c.getCause(); String m = String.valueOf(c.getMessage()).replace('\n', ' '); return c.getClass().getSimpleName() + ": " + (m.length() > 240 ? m.substring(0, 240) : m); }
  static volatile long deadline = Long.MAX_VALUE; static volatile String curId = ""; static PrintWriter pw;
  public static void main(String[] a) throws Exception {
    System.setProperty("java.util.logging.level", "WARNING");
    java.util.logging.Logger.getLogger("").setLevel(java.util.logging.Level.WARNING);
    int start = Integer.parseInt(a[3]); boolean catchMode = a[4].equals("catch"); boolean idx = a[5].equals("1");
    long tmo = Long.parseLong(System.getenv().getOrDefault("QTMO", "20")) * 1000;
    DatabaseFactory f = new DatabaseFactory(a[0]);
    final boolean fresh = "1".equals(System.getenv("FRESH"));   // FRESH=1: drop and re-create the database before every case (no history: record placement and bucket state are the same each time)
    Database[] H = new Database[1];
    if (start == 0 || fresh) { if (f.exists()) f.open().drop(); H[0] = f.create(); schema(H[0], idx); } else H[0] = f.open();
    List<JsonObject> cases = new ArrayList<>();
    try (BufferedReader r = Files.newBufferedReader(Paths.get(a[1]), StandardCharsets.UTF_8)) { String l; while ((l = r.readLine()) != null) if (!l.isBlank()) cases.add(JsonParser.parseString(l).getAsJsonObject()); }
    pw = new PrintWriter(new BufferedWriter(new OutputStreamWriter(new FileOutputStream(a[2], start > 0), StandardCharsets.UTF_8)));
    Thread wd = new Thread(() -> { while (true) { try { Thread.sleep(200); } catch (Exception e) { } if (System.currentTimeMillis() > deadline) { synchronized (pw) { pw.println("{\"id\":\"" + curId + "\",\"ok\":false,\"err\":\"TIMEOUT\",\"cnt\":-1,\"nres\":0}"); pw.flush(); } Runtime.getRuntime().halt(3); } } });
    wd.setDaemon(true); wd.start();
    for (int i = start; i < cases.size(); i++) {
      if (fresh && i > start) { H[0].drop(); H[0] = f.create(); schema(H[0], idx); }
      final Database db = H[0];
      JsonObject c = cases.get(i); String id = c.get("id").getAsString(); curId = id; deadline = System.currentTimeMillis() + tmo;
      JsonObject o = new JsonObject(); o.addProperty("id", id);
      try {
        JsonObject rows = c.getAsJsonObject("rows");
        db.transaction(() -> {
          for (String[] t : COLS) { try (ResultSet rs = db.command("sql", "DELETE FROM " + t[0])) { while (rs.hasNext()) rs.next(); } }
          for (String[] t : COLS) if (rows.has(t[0])) for (JsonElement re : rows.getAsJsonArray(t[0])) {
            JsonArray ra = re.getAsJsonArray(); MutableDocument d = db.newDocument(t[0]);
            for (int k = 1; k < t.length; k++) { Object v = conv(ra.get(k - 1)); if (v != null) d.set(t[k], v); }
            d.save();
          }
        });
        o.add("pre", state(db));
      } catch (Throwable t) { o.addProperty("ok", false); o.addProperty("setup_err", errs(t)); synchronized (pw) { pw.println(o); pw.flush(); } continue; }
      final String stmt = c.get("arc").getAsString(); final String[] err = {null}; final int[] cnt = {-1}, nres = {0};
      try {
        db.transaction(() -> {
          try (ResultSet rs = db.command("sql", stmt)) {
            while (rs.hasNext()) { Result r = rs.next(); nres[0]++; if (cnt[0] < 0 && r.hasProperty("count")) cnt[0] = ((Number) r.getProperty("count")).intValue(); }
          } catch (RuntimeException e) { if (!catchMode) throw e; err[0] = errs(e); }
        });
      } catch (Throwable t) { err[0] = errs(t); }
      o.addProperty("ok", err[0] == null); if (err[0] != null) o.addProperty("err", err[0]);
      o.addProperty("cnt", cnt[0]); o.addProperty("nres", nres[0]);
      try { o.add("post", state(db)); } catch (Throwable t) { o.addProperty("read_err", errs(t)); }
      synchronized (pw) { pw.println(o); if ((i + 1) % 100 == 0) pw.flush(); }
    }
    synchronized (pw) { pw.flush(); }
    deadline = Long.MAX_VALUE; H[0].close(); System.exit(0);
  }
}
