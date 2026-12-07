// REMOVE WHEN: the fresh-code-20261018 findings are filed or closed. PR 10185 / issue 10184: BM25 corpus counters after a random insert/update/delete/rollback workload; BM25 scores must equal a fresh database holding the same final data (and the same database after drop + rebuild of the index).
import com.arcadedb.database.*;
import java.util.*;

public class P10184_Bm25Counters {
  static int bad = 0;
  static final String[] VOCAB = {"alpha", "beta", "gamma", "delta", "epsilon", "zeta", "the", "of", "and", "Alpha", "betas", "x1"};
  static void line(String name, boolean ok, String detail) { if (!ok) bad++; System.out.println("CASE " + name + " | " + detail + (ok ? "" : " | BAD")); }
  static void sql(Database db, String s, Object... args) { db.command("sql", s, args).close(); }
  static String text(Random r) { int n = r.nextInt(9); if (n == 0) return null; if (n == 1) return ""; StringBuilder sb = new StringBuilder(); int len = 1 + r.nextInt(7); for (int i = 0; i < len; i++) sb.append(VOCAB[r.nextInt(VOCAB.length)]).append(r.nextInt(6) == 0 ? ", " : " "); return sb.toString().trim(); }
  static Map<String, Double> scores(Database db, String type, String idx, String q) {
    Map<String, Double> m = new TreeMap<>();
    try (var rs = db.query("sql", "SELECT name, $score AS s FROM " + type + " WHERE SEARCH_INDEX('" + idx + "', ?) = true", q)) { while (rs.hasNext()) { var r = rs.next(); m.put(r.getProperty("name"), ((Number) r.getProperty("s")).doubleValue()); } }
    catch (Exception e) { m.put("EXC " + e.getMessage(), 0.0); }
    return m;
  }
  static String diff(Map<String, Double> x, Map<String, Double> y) {
    List<String> d = new ArrayList<>(); Set<String> all = new TreeSet<>(x.keySet()); all.addAll(y.keySet());
    for (String k : all) { Double a = x.get(k), b = y.get(k); if (a == null || b == null || Math.abs(a - b) > 1e-4 * Math.max(1, Math.abs(b))) d.add(k + ":" + a + "/" + b); }
    return d.size() + " differ" + (d.isEmpty() ? "" : " e.g. " + d.subList(0, Math.min(4, d.size())));
  }
  record Sc(String type, String[] props, String index) {}

  static void scenario(String tag, String base, boolean multi, boolean subtype, boolean reopen, boolean crash, long seed) {
    String dir = base + "-" + tag;
    DatabaseFactory f = new DatabaseFactory(dir); if (f.exists()) f.open().drop(); Database db = f.create();
    String[] props = multi ? new String[] {"title", "body"} : new String[] {"content"};
    String cols = String.join(", ", props);
    sql(db, "CREATE DOCUMENT TYPE P BUCKETS 3"); for (String p : props) sql(db, "CREATE PROPERTY P." + p + " STRING"); sql(db, "CREATE PROPERTY P.name STRING");
    if (subtype) { sql(db, "CREATE DOCUMENT TYPE C EXTENDS P BUCKETS 2"); }
    sql(db, "CREATE INDEX ON P (" + cols + ") FULL_TEXT METADATA {\"similarity\": \"BM25\"}");
    Map<String, String[]> model = new LinkedHashMap<>(); Map<String, String> typeOf = new HashMap<>();
    Random r = new Random(seed); int next = 0;
    for (int round = 0; round < 220; round++) {
      Map<String, String[]> snapM = new LinkedHashMap<>(); for (var e : model.entrySet()) snapM.put(e.getKey(), e.getValue().clone());
      Map<String, String> snapT = new HashMap<>(typeOf);
      db.begin();
      int ops = 1 + r.nextInt(4);
      for (int o = 0; o < ops; o++) {
        int kind = r.nextInt(10); List<String> keys = new ArrayList<>(model.keySet());
        if (kind < 4 || keys.isEmpty()) {
          String name = "d" + (next++); String[] v = new String[props.length]; for (int i = 0; i < v.length; i++) v[i] = text(r);
          String t = subtype && r.nextBoolean() ? "C" : "P"; StringBuilder q = new StringBuilder("INSERT INTO " + t + " SET name = '" + name + "'");
          List<Object> args = new ArrayList<>(); for (int i = 0; i < v.length; i++) if (v[i] != null) { q.append(", ").append(props[i]).append(" = ?"); args.add(v[i]); }
          sql(db, q.toString(), args.toArray()); model.put(name, v); typeOf.put(name, t);
        } else if (kind < 8) {
          String name = keys.get(r.nextInt(keys.size())); int pi = r.nextInt(props.length); String nv = text(r);
          if (nv == null) sql(db, "UPDATE P REMOVE " + props[pi] + " WHERE name = ?", name); else sql(db, "UPDATE P SET " + props[pi] + " = ? WHERE name = ?", nv, name);
          model.get(name)[pi] = nv;
        } else {
          String name = keys.get(r.nextInt(keys.size())); sql(db, "DELETE FROM P WHERE name = ?", name); model.remove(name); typeOf.remove(name);
        }
      }
      if (r.nextInt(8) == 0) { db.rollback(); model = snapM; typeOf = snapT; } else db.commit();
      if ((reopen || crash) && round % 70 == 69) { if (crash) { ((com.arcadedb.database.DatabaseInternal) db).kill(); db.close(); } else db.close(); db = f.open(); }
    }
    String idx = "P[" + cols.replace(" ", "") + "]";
    String[] queries = {"alpha", "beta gamma", "delta", "alpha epsilon zeta", "the"};
    // fresh database with the final data
    String fdir = dir + "-fresh"; DatabaseFactory ff = new DatabaseFactory(fdir); if (ff.exists()) ff.open().drop(); Database fresh = ff.create();
    sql(fresh, "CREATE DOCUMENT TYPE P BUCKETS 3"); for (String p : props) sql(fresh, "CREATE PROPERTY P." + p + " STRING"); sql(fresh, "CREATE PROPERTY P.name STRING");
    if (subtype) sql(fresh, "CREATE DOCUMENT TYPE C EXTENDS P BUCKETS 2");
    sql(fresh, "CREATE INDEX ON P (" + cols + ") FULL_TEXT METADATA {\"similarity\": \"BM25\"}");
    final Map<String, String[]> fm = model; final Map<String, String> ft = typeOf;
    fresh.transaction(() -> { for (var e : fm.entrySet()) { StringBuilder q = new StringBuilder("INSERT INTO " + ft.get(e.getKey()) + " SET name = '" + e.getKey() + "'"); List<Object> args = new ArrayList<>(); for (int i = 0; i < props.length; i++) if (e.getValue()[i] != null) { q.append(", ").append(props[i]).append(" = ?"); args.add(e.getValue()[i]); } sql(fresh, q.toString(), args.toArray()); } });
    long cnt = db.countType("P", true);
    line(tag + " record count", cnt == model.size(), "db=" + cnt + " model=" + model.size());
    Map<String, Map<String, Double>> work = new LinkedHashMap<>(), want = new LinkedHashMap<>();
    for (String q : queries) { work.put(q, scores(db, "P", idx, q)); want.put(q, scores(fresh, "P", idx, q)); }
    for (String q : queries) { String d = diff(work.get(q), want.get(q)); line(tag + " workload vs fresh, query '" + q + "' (" + want.get(q).size() + " hits)", d.startsWith("0 "), d); }
    // drop + rebuild in the workload database
    try { sql(db, "DROP INDEX `" + idx + "`"); sql(db, "CREATE INDEX ON P (" + cols + ") FULL_TEXT METADATA {\"similarity\": \"BM25\"}"); } catch (Exception e) { System.out.println("INFO rebuild EXC " + e); }
    for (String q : queries) { String d = diff(scores(db, "P", idx, q), want.get(q)); line(tag + " rebuilt vs fresh, query '" + q + "'", d.startsWith("0 "), d); }
    db.close(); fresh.close();
  }
  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    scenario("single", a[0], false, false, false, false, 1);
    scenario("multi", a[0], true, false, false, false, 2);
    scenario("subtype", a[0], false, true, false, false, 3);
    scenario("subtypemulti", a[0], true, true, false, false, 4);
    scenario("reopen", a[0], false, true, true, false, 5);
    scenario("crash", a[0], false, true, false, true, 6);
    scenario("crashmulti", a[0], true, false, false, true, 7);
    System.out.println("SUMMARY bad=" + bad);
  }
}
