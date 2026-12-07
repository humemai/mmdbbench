// REMOVE WHEN: the schema-change hunt result is folded into issues-trail.md and any issue it produced closes.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class Min {
  static List<Object> col(Database db, String sql) { List<Object> l = new ArrayList<>(); try (ResultSet rs = db.query("sql", sql)) { while (rs.hasNext()) l.add(rs.next().getProperty("n")); } return l; }
  static void rep(Database db, String label, String sql) { var l = col(db, sql); System.out.println(label + " rows=" + l.size() + (l.size() <= 12 ? " " + l : " first=" + l.subList(0, 6))); }
  public static void main(String[] a) throws Exception {
    // A: numbers stored in a schemaless property, property then declared STRING, index created
    String path = a[0] + "/minA"; new java.io.File(path).mkdirs();
    DatabaseFactory f = new DatabaseFactory(path); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE T");
    final Database d1 = db; db.transaction(() -> { for (int i = 1; i <= 200; i++) d1.newDocument("T").set("n", i).save(); });
    System.out.println("stored: 200 documents, n = 1..200 as Integer; expected rows with 20 <= n < 100: 80");
    System.out.println("CREATE PROPERTY T.n STRING -> " + db.command("sql", "CREATE PROPERTY T.n STRING").next().toJSON());
    System.out.println("CREATE INDEX -> " + db.command("sql", "CREATE INDEX ON T (n) NOTUNIQUE").next().toJSON());
    qq(db, "after create index");
    db.close(); db = f.open(); qq(db, "after reopen"); db.close();
    // B: ALTER TYPE BUCKET - on a populated bucket
    path = a[0] + "/minB"; new java.io.File(path).mkdirs(); f = new DatabaseFactory(path); if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE B BUCKETS 3");
    final Database d2 = db;
    db.transaction(() -> { for (int i = 0; i < 300; i++) d2.newDocument("B").set("n", i).save(); });
    System.out.println("== B: 300 documents in type B (3 buckets)");
    System.out.println("count(B) before: " + col2(db, "SELECT count(*) AS n FROM B") + "; bucket B_0: " + col2(db, "SELECT count(*) AS n FROM bucket:B_0"));
    System.out.println("ALTER TYPE B BUCKET -B_0 -> " + db.command("sql", "ALTER TYPE B BUCKET -B_0").next().toJSON());
    System.out.println("count(B) after: " + col2(db, "SELECT count(*) AS n FROM B") + "; bucket B_0 still holds: " + col2(db, "SELECT count(*) AS n FROM bucket:B_0"));
    db.close(); db = f.open();
    System.out.println("after reopen: count(B)=" + col2(db, "SELECT count(*) AS n FROM B") + "; bucket B_0 holds " + col2(db, "SELECT count(*) AS n FROM bucket:B_0") + "; type B buckets=" + db.getSchema().getType("B").getBuckets(false).size());
    db.close();
    // C: DROP TYPE of a supertype that has a subtype with data
    path = a[0] + "/minC"; new java.io.File(path).mkdirs(); f = new DatabaseFactory(path); if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE P"); db.command("sql", "CREATE DOCUMENT TYPE C EXTENDS P"); db.command("sql", "CREATE PROPERTY P.n INTEGER"); db.command("sql", "CREATE INDEX ON P (n) NOTUNIQUE");
    final Database d3 = db;
    db.transaction(() -> { for (int i = 0; i < 100; i++) { d3.newDocument("P").set("n", i).save(); d3.newDocument("C").set("n", i).save(); } });
    System.out.println("== C: P and C extends P, 100 docs each, index on P.n");
    System.out.println("DROP TYPE P -> " + run(db, "DROP TYPE P"));
    System.out.println("after: count(C)=" + col2(db, "SELECT count(*) AS n FROM C") + " C supertypes=" + db.getSchema().getType("C").getSuperTypes() + " C indexes=" + db.getSchema().getType("C").getAllIndexes(true).size());
    System.out.println("SELECT count(*) FROM C WHERE n = 5 -> " + col2(db, "SELECT count(*) AS n FROM C WHERE n = 5"));
    db.close();
  }
  static String run(Database db, String s) { try { return db.command("sql", s).next().toJSON().toString(); } catch (Throwable e) { return "REFUSED " + e.getMessage(); } }
  static Object col2(Database db, String s) { return col(db, s).get(0); }
  static void qq(Database db, String tag) {
    System.out.println("-- " + tag);
    System.out.println("index (n >= 20 AND n < 100): " + col(db, "SELECT n FROM T WHERE n >= 20 AND n < 100").size() + " rows");
    System.out.println("scan  (ifnull(n,null) >= 20 AND ifnull(n,null) < 100): " + col(db, "SELECT n FROM T WHERE ifnull(n, null) >= 20 AND ifnull(n, null) < 100").size() + " rows");
    System.out.println("plan: " + db.query("sql", "EXPLAIN SELECT n FROM T WHERE n >= 20 AND n < 100").next().getProperty("executionPlanAsString").toString().replace("\n", " | ").substring(0, 160));
    var l = col(db, "SELECT n FROM T ORDER BY n"); System.out.println("ORDER BY n via index, first 8: " + l.subList(0, 8) + " (classes " + l.get(1).getClass().getSimpleName() + ")");
  }
}
