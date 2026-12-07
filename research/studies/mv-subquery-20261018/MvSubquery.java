// REMOVE WHEN: the materialized-view subquery issue is filed and verified on its fix (2026-10-18).
// A materialized view whose projection holds a SELECT subquery, created REFRESH INCREMENTAL, against the same view
// created with the default refresh and the plain query.   java MvSubquery.java <dir>
import com.arcadedb.database.*;

public class MvSubquery {
  static Database db;
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    run("CREATE DOCUMENT TYPE Base"); run("CREATE PROPERTY Base.id INTEGER"); run("CREATE PROPERTY Base.n INTEGER"); run("CREATE DOCUMENT TYPE Owner");
    db.transaction(() -> { for (int i = 0; i < 5; i++) db.newDocument("Base").set("id", i).set("n", i).save(); for (int i = 0; i < 2; i++) db.newDocument("Owner").set("k", i).save(); });
    String q = "SELECT id, (SELECT count(*) FROM Owner) AS oc FROM Base WHERE n < 3";
    show("plain query", q);
    System.out.println("RESULT create default refresh -> " + run("CREATE MATERIALIZED VIEW vm AS " + q));
    show("default-refresh view", "SELECT id, oc FROM vm ORDER BY id");
    System.out.println("RESULT create REFRESH INCREMENTAL -> " + run("CREATE MATERIALIZED VIEW vi AS " + q + " REFRESH INCREMENTAL"));
    show("incremental view", "SELECT id, oc FROM vi ORDER BY id");
    String q2 = "SELECT id, n FROM Base WHERE n < 3";
    System.out.println("RESULT control, no subquery, REFRESH INCREMENTAL -> " + run("CREATE MATERIALIZED VIEW vc AS " + q2 + " REFRESH INCREMENTAL"));
    run("CREATE DOCUMENT TYPE T");
    String[] ins = new String[1]; db.transaction(() -> ins[0] = run("INSERT INTO T FROM " + q)); System.out.println("RESULT INSERT INTO T FROM the same query, in a transaction -> " + ins[0]);
    show("T after the INSERT", "SELECT id, oc FROM T ORDER BY id");
    db.close();
    db = f.open();   // the stored values read back from disk, not from the session that wrote them
    for (String t : new String[] { "vm", "vi", "T" }) if (db.getSchema().existsType(t)) show("after reopen, " + t, "SELECT id, oc FROM " + t + " ORDER BY id");
    db.close();
  }
  static String run(String s) {
    try { db.command("sql", s).close(); return "ok"; }
    catch (Exception e) { StackTraceElement[] st = e.getStackTrace(); StringBuilder fr = new StringBuilder(); for (int i = 0; i < Math.min(4, st.length); i++) fr.append(" <- ").append(st[i]); return "EXC " + e.getClass().getName() + fr; }
  }
  static void show(String label, String q) {
    StringBuilder b = new StringBuilder();
    try (var rs = db.query("sql", q)) { while (rs.hasNext()) { var r = rs.next(); b.append(r.toJSON().toString()).append(' '); } }
    catch (Exception e) { b.append("EXC ").append(e.getClass().getSimpleName()).append(": ").append(e.getMessage()); }
    System.out.println("RESULT " + label + " | " + q + " -> " + b.toString().trim());
  }
}
