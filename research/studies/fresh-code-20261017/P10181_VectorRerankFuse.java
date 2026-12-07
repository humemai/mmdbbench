// REMOVE WHEN: candidates filed or dropped. PR 10181: vector.rerank keeps a heap of k and scores the record a row already carries; vector.fuse takes an index cursor.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import java.util.*;

public class P10181_VectorRerankFuse {
  static Database db; static int bad = 0;
  static void line(String name, Object actual, Object expected) {
    boolean ok = Objects.equals(String.valueOf(actual), String.valueOf(expected)); if (!ok) bad++;
    System.out.println("CASE " + name + " | actual=" + actual + " | expected=" + expected + (ok ? "" : " | BAD"));
  }
  static void sql(String s) { db.command("sql", s).close(); }
  static List<String> names(String q, Map<String, Object> params) {
    List<String> l = new ArrayList<>();
    try (var rs = params == null ? db.query("sql", q) : db.query("sql", q, params)) { while (rs.hasNext()) { Object o = rs.next().getProperty("name"); l.add(String.valueOf(o)); } }
    catch (Exception e) { l.add("EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ").substring(0, Math.min(100, String.valueOf(e.getMessage()).length()))); }
    return l;
  }
  static double cos(float[] x, float[] y) { double d = 0, nx = 0, ny = 0; for (int i = 0; i < x.length; i++) { d += x[i] * y[i]; nx += x[i] * x[i]; ny += y[i] * y[i]; } return d / (Math.sqrt(nx) * Math.sqrt(ny)); }
  /** stable sort by descending cosine over the candidates in input order, top k; zero vectors are left out of the oracle */
  static List<String> oracle(LinkedHashMap<String, float[]> docs, float[] q, int k) {
    List<Map.Entry<String, float[]>> es = new ArrayList<>();
    for (var e : docs.entrySet()) if (e.getValue() != null && !Double.isNaN(cos(e.getValue(), q))) es.add(e);
    es.sort((x, y) -> Double.compare(cos(y.getValue(), q), cos(x.getValue(), q)));
    List<String> out = new ArrayList<>(); for (int i = 0; i < Math.min(k, es.size()); i++) out.add(es.get(i).getKey()); return out;
  }
  static String arr(float[] v) { return Arrays.toString(v); }

  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    sql("CREATE DOCUMENT TYPE Doc"); sql("CREATE PROPERTY Doc.name STRING"); sql("CREATE PROPERTY Doc.text STRING"); sql("CREATE PROPERTY Doc.emb ARRAY_OF_FLOATS");
    LinkedHashMap<String, float[]> docs = new LinkedHashMap<>();
    docs.put("a", new float[] {1, 0, 0}); docs.put("b", new float[] {0.9f, 0.1f, 0}); docs.put("c", new float[] {0.9f, 0.1f, 0}); docs.put("d", new float[] {0, 1, 0});
    docs.put("e", new float[] {0.5f, 0.5f, 0}); docs.put("f", new float[] {1, 0, 0}); docs.put("h", new float[] {-1, 0, 0}); docs.put("i", new float[] {0.9f, 0.1f, 0});
    String[] texts = {"alpha beta", "alpha", "beta", "gamma", "alpha gamma", "beta gamma", "delta", "alpha"};
    db.transaction(() -> { int i = 0; for (var e : docs.entrySet()) sql("INSERT INTO Doc SET name = '" + e.getKey() + "', text = '" + texts[i++] + "', emb = " + arr(e.getValue())); });
    final float[] q = {1, 0, 0};
    List<String> rids = new ArrayList<>(); try (var rs = db.query("sql", "SELECT @rid AS r, name FROM Doc")) { while (rs.hasNext()) rids.add(String.valueOf((Object) rs.next().getProperty("r"))); }
    final int n = docs.size();

    // R1/R2: ties straddle the cut (a=f, b=c=i): keep the earlier candidate of a tie
    for (int k = 1; k <= n + 1; k++) {
      line("rerank (SELECT FROM Doc) k=" + k, names("SELECT expand(vector.rerank((SELECT FROM Doc), [1,0,0], 'emb', " + k + "))", null), oracle(docs, q, k));
      line("rerank RID list k=" + k, names("SELECT expand(vector.rerank([" + String.join(",", rids) + "], [1,0,0], 'emb', " + k + "))", null), oracle(docs, q, k));
    }
    // reversed input order: ties must follow the input order, not the stored order
    List<String> rev = new ArrayList<>(rids); Collections.reverse(rev);
    LinkedHashMap<String, float[]> revDocs = new LinkedHashMap<>(); List<String> keys = new ArrayList<>(docs.keySet()); Collections.reverse(keys); for (String kk : keys) revDocs.put(kk, docs.get(kk));
    for (int k : new int[] {1, 2, 3, 4, 5, 7})
      line("rerank reversed RID list k=" + k, names("SELECT expand(vector.rerank([" + String.join(",", rev) + "], [1,0,0], 'emb', " + k + "))", null), oracle(revDocs, q, k));
    // duplicate RIDs in the input
    List<String> dup = new ArrayList<>(rids); dup.addAll(rids);
    line("rerank duplicated RID list k=3 (each candidate once per occurrence)", names("SELECT expand(vector.rerank([" + String.join(",", dup) + "], [1,0,0], 'emb', 3))", null), List.of("a", "a", "f"));

    // R3: rows held from before an UPDATE in the same transaction
    final List<String>[] heldAfterUpdate = new List[2];
    db.transaction(() -> {
      List<Result> rows = new ArrayList<>(); try (var rs = db.query("sql", "SELECT FROM Doc")) { while (rs.hasNext()) rows.add(rs.next()); }
      sql("UPDATE Doc SET emb = [1,0,0] WHERE name = 'd'");
      heldAfterUpdate[0] = names("SELECT expand(vector.rerank(:rows, [1,0,0], 'emb', 3))", Map.of("rows", rows));
      List<String> fresh = new ArrayList<>(); try (var rs = db.query("sql", "SELECT @rid AS r FROM Doc")) { while (rs.hasNext()) fresh.add(String.valueOf((Object) rs.next().getProperty("r"))); }
      heldAfterUpdate[1] = names("SELECT expand(vector.rerank([" + String.join(",", fresh) + "], [1,0,0], 'emb', 3))", null);
    });
    line("rerank rows held across an UPDATE in the same tx (d now [1,0,0]) vs the same RIDs", heldAfterUpdate[0], heldAfterUpdate[1]);
    line("rerank RIDs after UPDATE d=[1,0,0], k=3, input order a,d?,f", heldAfterUpdate[1], List.of("a", "d", "f"));
    docs.put("d", new float[] {1, 0, 0});
    // same across commit
    List<Result> held = new ArrayList<>(); try (var rs = db.query("sql", "SELECT FROM Doc")) { while (rs.hasNext()) held.add(rs.next()); }
    db.transaction(() -> sql("UPDATE Doc SET emb = [0,0,1] WHERE name = 'a'"));
    docs.put("a", new float[] {0, 0, 1});
    line("rerank rows held across a committed UPDATE (a now [0,0,1]) vs oracle k=3", names("SELECT expand(vector.rerank(:rows, [1,0,0], 'emb', 3))", Map.of("rows", held)), oracle(docs, q, 3));

    // R4: zero vector candidate and a null embedding
    db.transaction(() -> { sql("INSERT INTO Doc SET name = 'zero', emb = [0,0,0]"); sql("INSERT INTO Doc SET name = 'nul'"); });
    List<String> z = names("SELECT expand(vector.rerank((SELECT FROM Doc), [1,0,0], 'emb', 3))", null);
    line("rerank with a zero-vector candidate: zero must not outrank a perfect match, top-1", z.isEmpty() ? "" : z.get(0), "not zero");
    System.out.println("INFO rerank top-3 with a zero vector: " + z + " ; zero-vector query: " + names("SELECT expand(vector.rerank((SELECT FROM Doc), [0,0,0], 'emb', 3))", null));

    // R5: neighbors rows carry the record; rerank of neighbors; property names that collide with the row keys
    sql("CREATE DOCUMENT TYPE Doc2"); sql("CREATE PROPERTY Doc2.name STRING"); sql("CREATE PROPERTY Doc2.emb ARRAY_OF_FLOATS"); sql("CREATE PROPERTY Doc2.score FLOAT"); sql("CREATE PROPERTY Doc2.distance FLOAT"); sql("CREATE PROPERTY Doc2.record STRING");
    db.transaction(() -> { sql("INSERT INTO Doc2 SET name = 'p', emb = [1,0,0], score = 0.25, distance = 7.5, record = 'mine'"); sql("INSERT INTO Doc2 SET name = 'q', emb = [0.6,0.8,0], score = 0.75, distance = 9.5, record = 'yours'"); sql("INSERT INTO Doc2 SET name = 'r', emb = [0,1,0], score = 0.5, distance = 1.5, record = 'his'"); });
    try { sql("CREATE INDEX ON Doc2 (emb) LSM_VECTOR METADATA {\"dimensions\": 3, \"similarity\": \"COSINE\"}"); } catch (Exception e) { System.out.println("INFO vector index: EXC " + e.getMessage()); }
    System.out.println("INFO neighbors rows: " + names("SELECT expand(vector.neighbors('Doc2[emb]', [1,0,0], 3))", null));
    try (var rs = db.query("sql", "SELECT expand(vector.neighbors('Doc2[emb]', [1,0,0], 3))")) { while (rs.hasNext()) { var r = rs.next(); System.out.println("INFO neighbors row " + r.getProperty("name") + " distance=" + r.getProperty("distance") + " score=" + r.getProperty("score") + " record=" + r.getProperty("record") + " @rid=" + r.getProperty("@rid") + " @type=" + r.getProperty("@type") + " keys=" + new TreeSet<>(r.getPropertyNames())); } } catch (Exception e) { System.out.println("INFO neighbors EXC " + e); }
    List<String> rr = names("SELECT expand(vector.rerank(vector.neighbors('Doc2[emb]', [1,0,0], 3), [1,0,0], 'emb', 3))", null);
    line("rerank of neighbors output, k=3, cosine order p,q,r", rr, List.of("p", "q", "r"));
    List<String> fz = names("SELECT expand(vector.fuse(vector.neighbors('Doc2[emb]', [1,0,0], 3), vector.neighbors('Doc2[emb]', [0,1,0], 3), {fusion: 'RRF'}))", null);
    System.out.println("INFO fuse of two neighbors lists (names): " + fz);
    line("fuse of neighbors lists whose records have a user property `score`: ranks by distance, not by the user's score; p (near [1,0,0]) and r (near [0,1,0]) tie, q third", fz.size() == 3 ? fz.get(2) : fz, "q");

    // R6: fuse with an index cursor as a source
    try { sql("CREATE INDEX ON Doc (text) FULL_TEXT"); } catch (Exception e) { System.out.println("INFO full text index: EXC " + e.getMessage()); }
    for (String fusion : new String[] {"RRF", "LINEAR", "DBSF"}) {
      List<String> byCursor = names("SELECT expand(vector.fuse(search_index('Doc[text]', 'alpha'), search_index('Doc[text]', 'beta'), {fusion: '" + fusion + "'}))", null);
      List<String> byRows = names("SELECT expand(vector.fuse((SELECT @rid, $score AS score FROM Doc WHERE search_index('Doc[text]', 'alpha') = true), (SELECT @rid, $score AS score FROM Doc WHERE search_index('Doc[text]', 'beta') = true), {fusion: '" + fusion + "'}))", null);
      System.out.println("INFO fuse " + fusion + " cursor=" + byCursor + " rows=" + byRows);
      line("fuse " + fusion + " cursor sources: first result is the document that matches both terms", byCursor.isEmpty() ? "" : byCursor.get(0), "a");
      line("fuse " + fusion + " cursor sources: result set (alpha or beta)", new TreeSet<>(byCursor), new TreeSet<>(List.of("a", "b", "c", "e", "f", "i")));
    }
    // scores behind the LINEAR / DBSF order
    for (String q2 : new String[] {
        "SELECT name, $score AS s FROM Doc WHERE search_index('Doc[text]', 'alpha') = true",
        "SELECT name, $score AS s FROM Doc WHERE search_index('Doc[text]', 'beta') = true",
        "SELECT expand(vector.fuse(search_index('Doc[text]', 'alpha'), search_index('Doc[text]', 'beta'), {fusion: 'LINEAR'}))",
        "SELECT expand(vector.fuse(search_index('Doc[text]', 'alpha'), search_index('Doc[text]', 'beta'), {fusion: 'LINEAR', weights: [1.0, 1.0]}))" }) {
      StringBuilder sb = new StringBuilder();
      try (var rs = db.query("sql", q2)) { while (rs.hasNext()) { var r = rs.next(); Object nm = r.getProperty("name"); Object sc = r.hasProperty("s") ? r.getProperty("s") : r.getProperty("score"); sb.append(nm).append('=').append(sc).append(' '); } } catch (Exception e) { sb.append("EXC ").append(e.getMessage()); }
      System.out.println("INFO scores " + q2.substring(0, Math.min(120, q2.length())) + " -> " + sb);
    }
    // the same stale-row question in one SQL script
    db.transaction(() -> sql("UPDATE Doc SET emb = [0,1,0] WHERE name = 'a'"));
    try (var rs = db.command("sqlscript", "BEGIN;\nLET $c = SELECT FROM Doc;\nUPDATE Doc SET emb = [1,0,0] WHERE name = 'a';\nLET $r = SELECT expand(vector.rerank($c, [1,0,0], 'emb', 1));\nLET $fresh = SELECT expand(vector.rerank((SELECT FROM Doc), [1,0,0], 'emb', 1));\nCOMMIT;\nRETURN [$r, $fresh];")) {
      StringBuilder sb = new StringBuilder(); while (rs.hasNext()) sb.append(rs.next().toJSON().toString().replaceAll("\"emb\":\\[[^\\]]*\\],?", ""));
      System.out.println("INFO script held-LET rows then UPDATE a=[1,0,0]: " + sb);
    } catch (Exception e) { System.out.println("INFO script EXC " + e); }
    System.out.println("SUMMARY bad=" + bad);
    db.close();
  }
}
