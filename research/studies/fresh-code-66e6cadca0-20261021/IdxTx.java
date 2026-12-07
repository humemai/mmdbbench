// REMOVE WHEN: see run.sh. IdxTx: CREATE INDEX inside a transaction (Java tx / sqlscript) next to writes of every shape, for each index family;
// the oracle is a scan of the committed records. Prints one line per (family, mode, scenario): OK or MISMATCH with expected vs index answer.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class IdxTx {
  static Database db; static int n = 0; static DatabaseFactory F; static boolean REOPEN;
  static final String[] FAM = {"tree", "unique", "ft", "vec", "item"};
  static String create(String fam, String t) {
    return switch (fam) {
      case "tree" -> "CREATE INDEX ON " + t + " (k) NOTUNIQUE";
      case "unique" -> "CREATE INDEX ON " + t + " (k) UNIQUE";
      case "ft" -> "CREATE INDEX ON " + t + " (s) FULL_TEXT";
      case "vec" -> "CREATE INDEX ON " + t + " (v) LSM_VECTOR METADATA {dimensions: 3, similarity: 'COSINE'}";
      default -> "CREATE INDEX ON " + t + " (tags BY ITEM) NOTUNIQUE";
    };
  }
  static String ins(String t, int k) { return "INSERT INTO " + t + " SET k = " + k + ", s = 'w" + (k % 2) + " common', v = [" + (0.1 + k % 7) + ", 0.5, 0.25], tags = ['t" + k + "', 'b']"; }
  static long q1(String sql, Object... p) { try (ResultSet rs = db.query("sql", sql, p)) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  static long cnt(String sql) { try (ResultSet rs = db.query("sql", sql)) { long c = 0; while (rs.hasNext()) { rs.next(); c++; } return c; } }
  static String check(String fam, String t) {
    // oracle: scan the committed records with the index bypassed by iterating the type in Java
    long total = 0, withCommon = 0, withB = 0; Map<Integer, Integer> byK = new HashMap<>();
    Iterator<com.arcadedb.database.Record> it = db.iterateType(t, true);
    while (it.hasNext()) { Document d = (Document) it.next(); total++; byK.merge(((Number) d.get("k")).intValue(), 1, Integer::sum);
      if (String.valueOf(d.get("s")).contains("common")) withCommon++; Object tg = d.get("tags"); if (tg instanceof Collection<?> c && c.contains("b")) withB++; }
    StringBuilder sb = new StringBuilder(); boolean ok = true;
    switch (fam) {
      case "tree", "unique" -> { long bad = 0; for (var e : byK.entrySet()) if (q1("SELECT count(*) AS c FROM " + t + " WHERE k = ?", e.getKey()) != e.getValue()) bad++;
        long ent = 0; for (var ix : db.getSchema().getType(t).getAllIndexes(true)) ent = ix.countEntries();
        ok = bad == 0 && ent == total; sb.append("scan=" + total + " indexEntries=" + ent + " keysWrong=" + bad); }
      case "ft" -> { long r = cnt("SELECT FROM " + t + " WHERE SEARCH_INDEX('" + t + "[s]', 'common') = true"); ok = r == withCommon; sb.append("scan=" + withCommon + " search=" + r); }
      case "vec" -> { long r = cnt("SELECT expand(vectorNeighbors('" + t + "[v]', [0.9, 0.5, 0.25], 100))"); long ent = 0; for (var ix : db.getSchema().getType(t).getAllIndexes(true)) ent = ix.countEntries(); ok = r == total && ent == total; sb.append("scan=" + total + " neighbors=" + r + " indexEntries=" + ent); }
      default -> { long r = q1("SELECT count(*) AS c FROM " + t + " WHERE tags CONTAINS 'b'"); ok = r == withB; sb.append("scan=" + withB + " viaIndex=" + r); }
    }
    return (ok ? "OK       " : "MISMATCH ") + sb;
  }
  static void run(String fam, String mode, String scn) {
    String t = "X" + (n++), u = "U" + n, sub = t + "S"; String res;
    try {
      db.command("sql", "CREATE DOCUMENT TYPE " + t); db.command("sql", "CREATE PROPERTY " + t + ".k INTEGER"); db.command("sql", "CREATE PROPERTY " + t + ".s STRING");
      db.command("sql", "CREATE PROPERTY " + t + ".v ARRAY_OF_FLOATS"); db.command("sql", "CREATE PROPERTY " + t + ".tags LIST");
      db.command("sql", "CREATE DOCUMENT TYPE " + sub + " EXTENDS " + t); db.command("sql", "CREATE DOCUMENT TYPE " + u);
      db.transaction(() -> { for (int i = 1; i <= 6; i++) db.command("sql", ins(t, i)); for (int i = 11; i <= 12; i++) db.command("sql", ins(sub, i)); });
      List<String> pre = new ArrayList<>(); String end = scn.endsWith("-rollback") ? "ROLLBACK" : "COMMIT";
      switch (scn.replace("-rollback", "")) {
        case "none" -> {}
        case "same" -> pre.add(ins(t, 100));
        case "other" -> pre.add("INSERT INTO " + u + " SET x = 1");
        case "del" -> pre.add("DELETE FROM " + t + " WHERE k = 2");
        case "upd" -> pre.add("UPDATE " + t + " SET k = 200, s = 'upd common', v = [0.2, 0.2, 0.9], tags = ['u', 'b'] WHERE k = 3");
        case "sub" -> pre.add(ins(sub, 101));
        case "subdel" -> pre.add("DELETE FROM " + sub + " WHERE k = 11");
        case "otherdel" -> { pre.add("INSERT INTO " + u + " SET x = 1"); pre.add("DELETE FROM " + t + " WHERE k = 2"); }
      }
      if (mode.equals("script")) { StringBuilder sc = new StringBuilder("BEGIN;"); for (String s : pre) sc.append(s).append(';'); sc.append(create(fam, t)).append(';').append(end).append(';'); db.command("sqlscript", sc.toString()).close(); }
      else { db.begin(); for (String s : pre) db.command("sql", s).close(); db.command("sql", create(fam, t)).close(); if (end.equals("COMMIT")) db.commit(); else db.rollback(); }
      res = check(fam, t); if (REOPEN) { db.close(); db = F.open(); res += " || reopen " + check(fam, t); }
    } catch (Throwable e) { res = "ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' '); }
    System.out.println("RESULT " + fam + " | " + mode + " | " + scn + " | " + res);
  }
  public static void main(String[] a) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    REOPEN = a.length > 1; F = new DatabaseFactory(a[0]); if (F.exists()) F.open().drop(); db = F.create();
    String[] scns = {"none", "same", "other", "del", "upd", "sub", "subdel", "otherdel", "same-rollback", "other-rollback", "del-rollback", "upd-rollback", "sub-rollback"};
    for (String fam : FAM) for (String mode : new String[] {"java", "script"}) for (String s : scns) run(fam, mode, s);
    db.close();
  }
}
