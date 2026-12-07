// REMOVE WHEN: the fresh-code-20261018 findings are filed or closed. Minimized: rows held in a SQL script (LET) before a DELETE / UPDATE of their record; vector.mmr and vector.fuse answer the deleted record and the old property values.
import com.arcadedb.database.*;
import java.util.*;

public class P10170_HeldRowDeleted {
  static Database db; static int bad = 0;
  static void sql(String s) { db.command("sql", s).close(); }
  static void line(String name, Object actual, Object expected) { boolean ok = String.valueOf(actual).equals(String.valueOf(expected)); if (!ok) bad++; System.out.println("CASE " + name + " | actual=" + actual + " | expected=" + expected + (ok ? "" : " | BAD")); }
  static void seed() { db.transaction(() -> { sql("DELETE FROM Doc"); sql("INSERT INTO Doc SET name = 'a', score = 1, emb = [1,0,0]"); sql("INSERT INTO Doc SET name = 'b', score = 0.9, emb = [0.9,0.1,0]"); sql("INSERT INTO Doc SET name = 'c', score = 0.1, emb = [0,1,0]"); }); }
  static List<String> script(String body) {
    seed(); List<String> l = new ArrayList<>();
    try (var rs = db.command("sqlscript", body)) { while (rs.hasNext()) { var r = rs.next(); if (r.hasProperty("name")) l.add(String.valueOf((Object) r.getProperty("name"))); else l.add("J" + r.toJSON()); } } catch (Exception e) { l.add("EXC " + e.getMessage()); } finally { try { if (db.isTransactionActive()) db.rollback(); } catch (Exception e) {} }
    return l;
  }
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    sql("CREATE DOCUMENT TYPE Doc"); sql("CREATE PROPERTY Doc.name STRING"); sql("CREATE PROPERTY Doc.emb ARRAY_OF_FLOATS"); sql("CREATE PROPERTY Doc.score FLOAT");
    db.transaction(() -> { sql("INSERT INTO Doc SET name = 'a', score = 1, emb = [1,0,0]"); sql("INSERT INTO Doc SET name = 'b', score = 0.9, emb = [0.9,0.1,0]"); sql("INSERT INTO Doc SET name = 'c', score = 0.1, emb = [0,1,0]"); });
    String pre = "BEGIN;\nLET $c = SELECT @rid, name, emb, 1.0 AS score FROM Doc;\nLET $h = SELECT FROM Doc;\n";
    // deleted record
    String del = "DELETE FROM Doc WHERE name = 'a';\n";
    line("DELETE a after rows held; fresh SELECT (control)", script(pre + del + "LET $r = SELECT expand(vector.mmr((SELECT FROM Doc), 'emb', {lambda: 0.5, k: 5}));\nCOMMIT;\nRETURN $r;"), "[b, c]".replace("[", "[").replace(", ", ", "));
    line("DELETE a after rows held: mmr(held SELECT FROM Doc)", sorted(script(pre + del + "LET $r = SELECT expand(vector.mmr($h, 'emb', {lambda: 0.5, k: 5}));\nCOMMIT;\nRETURN $r;")), "[b, c]");
    line("DELETE a after rows held: fuse(held, held)", sorted(script(pre + del + "LET $r = SELECT expand(vector.fuse($h, $h, {fusion: 'RRF', limit: 5}));\nCOMMIT;\nRETURN $r;")), "[b, c]");
    line("DELETE a after rows held: rerank(held) (PR 10181 control)", sorted(script(pre + del + "LET $r = SELECT expand(vector.rerank($h, [1,0,0], 'emb', 5));\nCOMMIT;\nRETURN $r;")), "[b, c]");
    line("DELETE a after rows held: boost then mmr", sorted(script(pre + del + "LET $r = SELECT expand(vector.mmr(vector.boost($h, {boosts:[{field:'score', weight:0}]}), 'emb', {lambda: 0.5, k: 5}));\nCOMMIT;\nRETURN $r;")), "[b, c]");
    // updated record
    String upd = "UPDATE Doc SET name = 'a2' WHERE name = 'a';\n";
    line("UPDATE a.name after rows held: fuse(held, held) returns the current name", sorted(script(pre + upd + "LET $r = SELECT expand(vector.fuse($h, $h, {fusion: 'RRF', limit: 5}));\nCOMMIT;\nRETURN $r;")), "[a2, b, c]");
    line("UPDATE a.name after rows held: mmr(held) returns the current name", sorted(script(pre + upd + "LET $r = SELECT expand(vector.mmr($h, 'emb', {lambda: 0.5, k: 5}));\nCOMMIT;\nRETURN $r;")), "[a2, b, c]");
    line("UPDATE c.emb to [1,0,0] after rows held: mmr(held, k=2, lambda=0) uses the current embedding", script(pre + "UPDATE Doc SET emb = [1,0,0] WHERE name = 'c';\nLET $r = SELECT expand(vector.mmr($h, 'emb', {lambda: 0.0, k: 2}));\nCOMMIT;\nRETURN $r;"), sorted(List.of("a","b")));
    System.out.println("SUMMARY bad=" + bad); db.close();
  }
  static List<String> sorted(List<String> l) { List<String> c = new ArrayList<>(l); Collections.sort(c); return c; }
}
