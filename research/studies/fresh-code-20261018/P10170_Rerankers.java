// REMOVE WHEN: the fresh-code-20261018 findings are filed or closed. PR 10185 / issue 10170: mmr, boost, discover, fuse stop reloading carried records and copying rows. Differential: run on new/before/release and diff out/*.txt (lines "Q name :: result").
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.Result;
import java.util.*;

public class P10170_Rerankers {
  static Database db;
  static void sql(String s) { db.command("sql", s).close(); }
  static String show(Result r) { String j = r.toJSON().toString(); return j.replaceAll("\"emb\":\\[[^\\]]*\\],?", "").replaceAll("\"@cat\":\"[a-z]\",?", ""); }
  static void q(String name, String query, Map<String, Object> params) {
    StringBuilder sb = new StringBuilder();
    try (var rs = params == null ? db.query("sql", query) : db.query("sql", query, params)) { while (rs.hasNext()) sb.append("\n    ").append(show(rs.next())); }
    catch (Exception e) { sb.append(" EXC ").append(e.getClass().getSimpleName()).append(' ').append(String.valueOf(e.getMessage()).replace("\n", " ")); }
    System.out.println("Q " + name + " ::" + sb);
  }
  static List<Result> rows(String query) { List<Result> l = new ArrayList<>(); try (var rs = db.query("sql", query)) { while (rs.hasNext()) l.add(rs.next()); } return l; }
  static final String NB = "vector.neighbors('Doc[emb]', [1,0.2,0.1,0], 20)";
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion());
    sql("CREATE DOCUMENT TYPE Doc"); sql("CREATE PROPERTY Doc.name STRING"); sql("CREATE PROPERTY Doc.pop INTEGER"); sql("CREATE PROPERTY Doc.emb ARRAY_OF_FLOATS"); sql("CREATE PROPERTY Doc.score FLOAT"); sql("CREATE PROPERTY Doc.record STRING");
    sql("CREATE DOCUMENT TYPE SubDoc EXTENDS Doc");
    sql("CREATE INDEX ON Doc (emb) LSM_VECTOR METADATA {\"dimensions\": 4, \"similarity\": \"COSINE\"}");
    Random rnd = new Random(10170);
    db.transaction(() -> { for (int i = 0; i < 24; i++) sql("INSERT INTO " + (i % 4 == 3 ? "SubDoc" : "Doc") + " SET name = 'n" + String.format("%02d", i) + "', pop = " + (i * 7 % 11) + ", score = " + (0.1f * (i % 5)) + ", record = 'user" + i + "', emb = [" + (1 + rnd.nextFloat()) + "," + rnd.nextFloat() + "," + rnd.nextFloat() + "," + rnd.nextFloat() + "]"); });
    String B = "{boosts:[{field:'pop', weight:0.05}]}";
    String M = "{lambda: 0.5, k: 6}";
    q("mmr neighbors", "SELECT expand(vector.mmr(" + NB + ", 'emb', " + M + "))", null);
    q("mmr SELECT FROM Doc", "SELECT expand(vector.mmr((SELECT FROM Doc), 'emb', " + M + "))", null);
    q("mmr projected rows", "SELECT expand(vector.mmr((SELECT @rid AS rid, name, 0.5 AS score FROM Doc), 'emb', " + M + "))", null);
    q("mmr projected with emb", "SELECT expand(vector.mmr((SELECT @rid AS rid, name, emb, score FROM Doc), 'emb', " + M + "))", null);
    q("boost neighbors", "SELECT expand(vector.boost(" + NB + ", " + B + "))", null);
    q("boost neighbors ORDER BY score", "SELECT name, score, distance FROM (SELECT expand(vector.boost(" + NB + ", " + B + "))) ORDER BY score DESC LIMIT 5", null);
    q("boost SELECT *, score alias", "SELECT expand(vector.boost((SELECT *, 1.0 AS score FROM Doc), " + B + "))", null);
    q("boost SELECT * (user property score)", "SELECT expand(vector.boost((SELECT *, @rid AS rid FROM Doc), " + B + "))", null);
    q("boost projected", "SELECT expand(vector.boost((SELECT @rid AS rid, name, pop, 0.5 AS score FROM Doc), " + B + "))", null);
    q("boost then mmr", "SELECT expand(vector.mmr(vector.boost(" + NB + ", " + B + "), 'emb', " + M + "))", null);
    q("boost then rerank", "SELECT expand(vector.rerank(vector.boost(" + NB + ", " + B + "), [1,0,0,0], 'emb', 5))", null);
    q("boost then fuse with neighbors", "SELECT expand(vector.fuse(vector.boost(" + NB + ", " + B + "), vector.neighbors('Doc[emb]', [0,1,0,0], 20), {fusion: 'RRF', limit: 8}))", null);
    q("boost then boost", "SELECT expand(vector.boost(vector.boost(" + NB + ", " + B + "), {boosts:[{field:'pop', weight:0.2}]}))", null);
    q("fuse neighbors x2 RRF", "SELECT expand(vector.fuse(" + NB + ", vector.neighbors('Doc[emb]', [0,1,0,0], 20), {fusion: 'RRF', limit: 8}))", null);
    q("fuse neighbors x2 LINEAR", "SELECT expand(vector.fuse(" + NB + ", vector.neighbors('Doc[emb]', [0,1,0,0], 20), {fusion: 'LINEAR', limit: 8}))", null);
    q("fuse SELECT sources", "SELECT expand(vector.fuse((SELECT @rid, 1.0 AS score FROM Doc WHERE pop < 6), (SELECT @rid, 2.0 AS score FROM Doc WHERE pop > 3), {fusion: 'LINEAR', limit: 8}))", null);
    q("fuse SELECT * sources overlapping", "SELECT expand(vector.fuse((SELECT *, 1.0 AS score FROM Doc WHERE pop < 6), (SELECT *, 2.0 AS score FROM Doc WHERE pop > 3), {fusion: 'RRF', limit: 8}))", null);
    q("fuse rid-only list + neighbors", "SELECT expand(vector.fuse((SELECT @rid AS rid, 3.0 AS score FROM Doc WHERE pop = 4), " + NB + ", {fusion: 'RRF', limit: 8}))", null);
    q("fuse groupBy", "SELECT expand(vector.fuse(" + NB + ", vector.neighbors('Doc[emb]', [0,1,0,0], 20), {fusion: 'RRF', limit: 6, groupBy: 'pop', groupSize: 1}))", null);
    q("discover", "SELECT expand(vector.discover('Doc[emb]', [[#" + rows("SELECT @rid AS r FROM Doc WHERE name='n00'").get(0).getProperty("r").toString().substring(1) + ", #" + rows("SELECT @rid AS r FROM Doc WHERE name='n01'").get(0).getProperty("r").toString().substring(1) + "]], 6))", null);
    String r0 = rows("SELECT @rid AS r FROM Doc WHERE name='n00'").get(0).getProperty("r").toString(), r1 = rows("SELECT @rid AS r FROM Doc WHERE name='n01'").get(0).getProperty("r").toString();
    q("discover (rids)", "SELECT expand(vector.discover('Doc[emb]', [[" + r0 + ", " + r1 + "]], 6))", null);
    q("discover then mmr", "SELECT expand(vector.mmr(vector.discover('Doc[emb]', [[" + r0 + ", " + r1 + "]], 10), 'emb', " + M + "))", null);
    q("discover then boost", "SELECT expand(vector.boost(vector.discover('Doc[emb]', [[" + r0 + ", " + r1 + "]], 10), " + B + "))", null);
    // ---- held rows across tx changes
    Map<String, Object> p = new HashMap<>();
    db.begin();
    List<Result> held = rows("SELECT FROM Doc"); p.put("rows", held);
    sql("DELETE FROM Doc WHERE name IN ['n00','n01','n02']");
    q("TX held rows, 3 deleted: mmr", "SELECT expand(vector.mmr(:rows, 'emb', {lambda: 0.5, k: 30}))", p);
    q("TX held rows, 3 deleted: boost then mmr", "SELECT expand(vector.mmr(vector.boost(:rows, " + B + "), 'emb', {lambda: 0.5, k: 30}))", p);
    q("TX held rows, 3 deleted: fuse", "SELECT expand(vector.fuse(:rows, :rows, {fusion: 'RRF', limit: 30}))", p);
    q("TX held rows, 3 deleted: rerank (control)", "SELECT expand(vector.rerank(:rows, [1,0,0,0], 'emb', 30))", p);
    q("TX fresh rows, 3 deleted: mmr", "SELECT expand(vector.mmr((SELECT FROM Doc), 'emb', {lambda: 0.5, k: 30}))", null);
    db.rollback();
    db.begin();
    p.put("rows", rows("SELECT FROM Doc"));
    sql("UPDATE Doc SET emb = [1,0.2,0.1,0], pop = 99, name = 'renamed' WHERE name = 'n05'");
    q("TX held rows, n05 updated: mmr (n05 now at the query)", "SELECT expand(vector.mmr(:rows, 'emb', {lambda: 1.0, k: 3}))", p);
    q("TX held rows, n05 updated: boost then mmr", "SELECT expand(vector.mmr(vector.boost(:rows, " + B + "), 'emb', {lambda: 1.0, k: 3}))", p);
    q("TX held rows, n05 updated: fuse", "SELECT expand(vector.fuse(:rows, :rows, {fusion: 'RRF', limit: 30}))", p);
    q("TX fresh rows, n05 updated: mmr", "SELECT expand(vector.mmr((SELECT FROM Doc), 'emb', {lambda: 1.0, k: 3}))", null);
    db.rollback();
    // map rows mutated by the holder after the call is made lazily? (list of maps, rows reused by two calls in one statement)
    List<Map<String, Object>> maps = new ArrayList<>(); for (Result r : rows("SELECT @rid AS r, pop FROM Doc LIMIT 6")) { Map<String, Object> m = new LinkedHashMap<>(); m.put("@rid", r.getProperty("r")); m.put("score", 0.5f); m.put("pop", r.getProperty("pop")); maps.add(m); }
    p.put("maps", maps);
    q("map rows boost twice in one statement", "SELECT $b1.name AS x FROM (SELECT 1) LET $b1 = (SELECT expand(vector.boost(:maps, " + B + "))), $b2 = (SELECT expand(vector.boost(:maps, {boosts:[{field:'pop', weight:1.0}]})))", p);
    q("map rows boost -> json", "SELECT expand(vector.boost(:maps, " + B + "))", p);
    q("map rows boost twice, second sees first?", "SELECT expand(vector.boost(vector.boost(:maps, " + B + "), {boosts:[{field:'pop', weight:1.0}]}))", p);
    System.out.println("maps after: " + maps);
    db.close();
  }
}
