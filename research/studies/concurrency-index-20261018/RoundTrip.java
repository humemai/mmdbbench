// REMOVE WHEN: the round-trip probe over more index kinds is filed or dropped (2026-10-18). #10269's shape on other indexes: one
// committed record X; tx1 changes X's indexed value away and back; tx2 deletes X or changes the value; then the index and the
// query answer are held against the records.   java RoundTrip.java <dir>
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import java.util.*;

public class RoundTrip {
  static Database db;
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    for (String tx2 : new String[] { "none", "delete", "update" }) {
      nullStrategy(tx2); fullText(tx2); compositeHash(tx2); vector(tx2);
    }
    db.close();
  }
  static void fresh(String... ddl) { if (db.getSchema().existsType("T")) db.getSchema().dropType("T"); db.command("sql", "CREATE DOCUMENT TYPE T").close(); for (String d : ddl) db.command("sql", d).close(); }
  static RID one(Map<String, Object> props) { RID[] r = new RID[1]; db.transaction(() -> { MutableDocument d = db.newDocument("T"); props.forEach(d::set); d.save(); r[0] = d.getIdentity(); }); return r[0]; }
  static void set(RID x, String p, Object v) { x.asDocument().modify().set(p, v).save(); }
  static void tx(Runnable r) { db.begin(); r.run(); db.commit(); }
  static List<Object> col(String q, String p, Object... args) { List<Object> o = new ArrayList<>(); try (var rs = db.query("sql", q, args)) { while (rs.hasNext()) o.add(rs.next().getProperty(p)); } return o; }
  static long count(String q, Object... args) { try (var rs = db.query("sql", q, args)) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  static void out(String kind, String tx2, String verdict) { System.out.println("RESULT " + kind + " | tx2 " + tx2 + " | " + verdict); }

  // LSM NOTUNIQUE that indexes nulls: k 1 -> null -> 1
  static void nullStrategy(String tx2) {
    fresh("CREATE PROPERTY T.k INTEGER", "CREATE INDEX ON T (k) NOTUNIQUE NULL_STRATEGY INDEX");
    RID x = one(Map.of("k", 1));
    tx(() -> { set(x, "k", null); set(x, "k", 1); });
    if (tx2.equals("delete")) tx(() -> x.asDocument().delete()); else if (tx2.equals("update")) tx(() -> set(x, "k", 2));
    long want1 = tx2.equals("none") ? 1 : 0, want2 = tx2.equals("update") ? 1 : 0;
    long c1 = count("SELECT count(*) AS c FROM T WHERE k = 1"), c2 = count("SELECT count(*) AS c FROM T WHERE k = 2"), cn = count("SELECT count(*) AS c FROM T WHERE k IS NULL");
    out("NOTUNIQUE NULL_STRATEGY INDEX, k 1 -> null -> 1", tx2, c1 == want1 && c2 == want2 && cn == 0 ? "ok" : "WRONG count k=1 " + c1 + " (want " + want1 + "), k=2 " + c2 + " (want " + want2 + "), k IS NULL " + cn + " (want 0), k=1 rows " + col("SELECT k FROM T WHERE k = 1", "k"));
  }
  // FULL_TEXT: txt 'alpha beta' -> 'gamma' -> 'alpha beta'
  static void fullText(String tx2) {
    fresh("CREATE PROPERTY T.txt STRING", "CREATE INDEX ON T (txt) FULL_TEXT");
    RID x = one(Map.of("txt", "alpha beta"));
    tx(() -> { set(x, "txt", "gamma"); set(x, "txt", "alpha beta"); });
    if (tx2.equals("delete")) tx(() -> x.asDocument().delete()); else if (tx2.equals("update")) tx(() -> set(x, "txt", "delta"));
    String[] words = { "alpha", "beta", "gamma", "delta" }; List<String> wrong = new ArrayList<>();
    for (String w : words) {
      boolean want = !tx2.equals("delete") && (tx2.equals("update") ? w.equals("delta") : (w.equals("alpha") || w.equals("beta")));
      List<Object> got = col("SELECT txt FROM T WHERE SEARCH_INDEX('T[txt]', ?) = true", "txt", w);
      if (got.size() != (want ? 1 : 0)) wrong.add(w + " -> " + got + " (want " + (want ? 1 : 0) + ")");
    }
    out("FULL_TEXT, txt 'alpha beta' -> 'gamma' -> 'alpha beta'", tx2, wrong.isEmpty() ? "ok" : "WRONG " + String.join("; ", wrong));
  }
  // NOTUNIQUE_HASH on (a, b): a 1 -> 4 -> 1, b stays 7
  static void compositeHash(String tx2) {
    fresh("CREATE PROPERTY T.a INTEGER", "CREATE PROPERTY T.b INTEGER", "CREATE INDEX ON T (a, b) NOTUNIQUE_HASH");
    RID x = one(Map.of("a", 1, "b", 7));
    tx(() -> { set(x, "a", 4); set(x, "a", 1); });
    if (tx2.equals("delete")) tx(() -> x.asDocument().delete()); else if (tx2.equals("update")) tx(() -> set(x, "a", 2));
    long want1 = tx2.equals("none") ? 1 : 0;
    List<Object> rows = col("SELECT a FROM T WHERE a = 1 AND b = 7", "a");
    Index idx = db.getSchema().getIndexByName("T[a,b]"); int n = 0; IndexCursor c = idx.get(new Object[] { 1, 7 }); while (c.hasNext()) { c.next(); n++; }
    out("NOTUNIQUE_HASH (a, b), a 1 -> 4 -> 1", tx2, rows.size() == want1 && n == want1 ? "ok" : "WRONG index get(1, 7) " + n + " entries, SELECT a ... WHERE a = 1 AND b = 7 -> " + rows + " (want " + want1 + ")");
  }
  // LSM_VECTOR: v -> w -> v, then the kNN of v must not return a deleted record or one whose vector moved
  static void vector(String tx2) {
    fresh("CREATE PROPERTY T.v ARRAY_OF_FLOATS", "CREATE PROPERTY T.name STRING", "CREATE INDEX ON T (v) LSM_VECTOR METADATA {dimensions: 4, similarity: 'EUCLIDEAN'}");
    float[] v = { 1, 0, 0, 0 }, w = { 0, 1, 0, 0 }, u = { 0, 0, 1, 0 };
    db.transaction(() -> { for (int i = 0; i < 20; i++) { MutableDocument d = db.newDocument("T"); d.set("name", "f" + i); d.set("v", new float[] { 0, 0, 0, 1 + i }); d.save(); } });
    RID x = one(Map.of("name", "x", "v", v));
    tx(() -> { set(x, "v", w); set(x, "v", v); });
    if (tx2.equals("delete")) tx(() -> x.asDocument().delete()); else if (tx2.equals("update")) tx(() -> set(x, "v", u));
    List<Object> top = new ArrayList<>();
    try (var rs = db.query("sql", "SELECT expand(vector.neighbors('T[v]', ?, 3))", (Object) v)) { while (rs.hasNext()) { var r = rs.next(); Object nm = r.getProperty("name"); if (nm == null && r.getProperty("record") != null) nm = ((Document) r.getProperty("record")).get("name"); top.add(nm); } }
    catch (Exception e) { top.add("EXC " + e.getClass().getSimpleName() + " " + e.getMessage()); }
    boolean xFirst = !top.isEmpty() && "x".equals(top.get(0)), hasX = top.contains("x");
    boolean ok = tx2.equals("none") ? xFirst : !hasX || (tx2.equals("update") && !xFirst);
    long cnt = db.getSchema().getIndexByName("T[v]").countEntries();
    out("LSM_VECTOR, v -> w -> v", tx2, (ok ? "ok" : "WRONG") + " | top 3 of v: " + top + " | countEntries " + cnt + " (records " + count("SELECT count(*) AS c FROM T") + ")");
  }
}
