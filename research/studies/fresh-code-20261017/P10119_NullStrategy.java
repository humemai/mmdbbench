// REMOVE WHEN: candidates filed or dropped. PR 10119: TypeIndex.setNullStrategy reaches every bucket index. Probes the siblings the PR tests skip.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.lsm.LSMTreeIndexAbstract.NULL_STRATEGY;
import java.util.*;

public class P10119_NullStrategy {
  static Database db; static int bad = 0;
  static void line(String name, Object actual, Object expected) {
    boolean ok = Objects.equals(String.valueOf(actual), String.valueOf(expected)); if (!ok) bad++;
    System.out.println("CASE " + name + " | actual=" + actual + " | expected=" + expected + (ok ? "" : " | BAD"));
  }
  static void sql(String s) { db.command("sql", s).close(); }
  static long count(String q) { try (var rs = db.query("sql", q)) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  static String ins(String bucket, String set) {
    try { db.transaction(() -> sql("INSERT INTO bucket:" + bucket + " SET " + set)); return "accepted"; }
    catch (Exception e) { return "refused"; }
  }
  static List<String> buckets(String type) { List<String> l = new ArrayList<>(); db.getSchema().getType(type).getBuckets(false).forEach(b -> l.add(b.getName())); return l; }
  static String strategies(String idx) { StringBuilder sb = new StringBuilder(); for (var i : ((TypeIndex) db.getSchema().getIndexByName(idx)).getIndexesOnBuckets()) sb.append(i.getNullStrategy()).append(' '); return sb.toString().trim(); }
  static void allBuckets(String label, String type, String set, String expected) {
    for (String b : buckets(type)) line(label + " bucket " + b, ins(b, set), expected);
  }

  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));

    // 1. SQL-created index with each strategy on a 4-bucket type
    for (String st : new String[] {"ERROR", "SKIP", "INDEX"}) {
      String t = "S" + st;
      sql("CREATE DOCUMENT TYPE " + t + " BUCKETS 4"); sql("CREATE PROPERTY " + t + ".k INTEGER");
      sql("CREATE INDEX ON " + t + " (k) NOTUNIQUE NULL_STRATEGY " + st);
      line("SQL index " + st + " per-bucket strategies", strategies(t + "[k]"), String.join(" ", Collections.nCopies(4, st)));
      allBuckets("SQL index " + st + " null key insert", t, "o = 1", st.equals("ERROR") ? "refused" : "accepted");
    }
    // INDEX strategy: nulls are indexed, IS NULL via index equals full scan
    line("INDEX strategy: WHERE k IS NULL (index) vs scan", count("SELECT count(*) AS c FROM SINDEX WHERE k IS NULL"), count("SELECT count(*) AS c FROM SINDEX WHERE ifnull(k, -1) = -1"));
    line("SKIP strategy: WHERE k IS NULL vs scan", count("SELECT count(*) AS c FROM SSKIP WHERE k IS NULL"), count("SELECT count(*) AS c FROM SSKIP WHERE ifnull(k, -1) = -1"));

    // 2. Java setter on populated type: strategy flips to ERROR; updates that set null on existing records, in every bucket
    sql("CREATE DOCUMENT TYPE U BUCKETS 4"); sql("CREATE PROPERTY U.k INTEGER"); sql("CREATE INDEX ON U (k) NOTUNIQUE NULL_STRATEGY SKIP");
    for (String b : buckets("U")) ins(b, "k = 1, o = 1");
    ((TypeIndex) db.getSchema().getIndexByName("U[k]")).setNullStrategy(NULL_STRATEGY.ERROR);
    line("after setNullStrategy(ERROR): per-bucket", strategies("U[k]"), "ERROR ERROR ERROR ERROR");
    for (String b : buckets("U")) {
      String r;
      try { db.transaction(() -> sql("UPDATE bucket:" + b + " SET k = null")); r = "accepted"; } catch (Exception e) { r = "refused"; }
      line("ERROR strategy UPDATE SET k = null in bucket " + b, r, "refused");
    }
    // 3. bucket added after the strategy change
    sql("CREATE BUCKET U_extra");
    sql("ALTER TYPE U BUCKET +U_extra");
    line("after ALTER TYPE BUCKET +: per-bucket strategies (5 buckets)", strategies("U[k]"), "ERROR ERROR ERROR ERROR ERROR");
    line("null key insert into the added bucket", ins("U_extra", "o = 1"), "refused");
    // 4. restart without any other schema change, and with one
    db.close(); db = f.open();
    line("after reopen (no schema save after the setter): type-level strategy", ((TypeIndex) db.getSchema().getIndexByName("U[k]")).getNullStrategy(), "ERROR");
    line("after reopen: per-bucket strategies", strategies("U[k]"), "ERROR ERROR ERROR ERROR ERROR");
    allBuckets("after reopen null key insert", "U", "o = 2", "refused");

    // 5. unique index + SKIP: nulls never collide; across buckets two equal keys collide
    sql("CREATE DOCUMENT TYPE Q BUCKETS 4"); sql("CREATE PROPERTY Q.k INTEGER"); sql("CREATE INDEX ON Q (k) UNIQUE NULL_STRATEGY SKIP");
    List<String> qb = buckets("Q");
    line("unique SKIP: first null", ins(qb.get(0), "o = 1"), "accepted");
    line("unique SKIP: second null, other bucket", ins(qb.get(3), "o = 2"), "accepted");
    line("unique: k=5 in bucket 0", ins(qb.get(0), "k = 5"), "accepted");
    line("unique: k=5 again in bucket 3", ins(qb.get(3), "k = 5"), "refused");
    line("unique: k=5 count", count("SELECT count(*) AS c FROM Q WHERE k = 5"), 1);
    // 6. composite index with a null part
    for (String st : new String[] {"ERROR", "SKIP", "INDEX"}) {
      String t = "C" + st;
      sql("CREATE DOCUMENT TYPE " + t + " BUCKETS 4"); sql("CREATE PROPERTY " + t + ".a INTEGER"); sql("CREATE PROPERTY " + t + ".b INTEGER");
      sql("CREATE INDEX ON " + t + " (a, b) NOTUNIQUE NULL_STRATEGY " + st);
      for (String b : buckets(t)) line("composite " + st + " (a=1, b missing) bucket " + b, ins(b, "a = 1"), st.equals("ERROR") ? "refused" : "accepted");
    }
    line("composite INDEX: WHERE a = 1 AND b IS NULL vs scan", count("SELECT count(*) AS c FROM CINDEX WHERE a = 1 AND b IS NULL"), count("SELECT count(*) AS c FROM CINDEX WHERE a + 0 = 1 AND ifnull(b, -1) = -1"));
    line("composite SKIP: WHERE a = 1 vs scan", count("SELECT count(*) AS c FROM CSKIP WHERE a = 1"), count("SELECT count(*) AS c FROM CSKIP WHERE a + 0 = 1"));
    // 7. switching a populated SKIP index to INDEX through the setter: IS NULL by index vs scan (old nulls were never indexed)
    sql("CREATE DOCUMENT TYPE W BUCKETS 4"); sql("CREATE PROPERTY W.k INTEGER"); sql("CREATE INDEX ON W (k) NOTUNIQUE NULL_STRATEGY SKIP");
    for (String b : buckets("W")) ins(b, "o = 1");
    ((TypeIndex) db.getSchema().getIndexByName("W[k]")).setNullStrategy(NULL_STRATEGY.INDEX);
    for (String b : buckets("W")) ins(b, "o = 2");
    line("SKIP->INDEX on populated type: WHERE k IS NULL vs scan", count("SELECT count(*) AS c FROM W WHERE k IS NULL"), count("SELECT count(*) AS c FROM W WHERE ifnull(k, -1) = -1"));
    System.out.println("SUMMARY bad=" + bad);
    db.close();
  }
}
