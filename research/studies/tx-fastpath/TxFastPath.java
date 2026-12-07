import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Fast paths inside a transaction that has written. V(a LONG MANDATORY NOTNULL, NOTUNIQUE index; s STRING), N committed
 * vertices with a = 1000..1000+N-1. Then, in ONE transaction: insert 50 vertices with a in [0, 50) (below every committed
 * key) and 50 with a above every key, delete 30 committed ones, update 20 committed ones' a to 5, and run each read two
 * ways (fast path, and a form no fast path serves), in SQL and Cypher; then roll back and run them again.
 * Finally INSERT INTO V SELECT ... FROM V WHERE a < k (the insert's own rows must not be read back).
 *
 *   java TxFastPath <dbDir> <n>
 */
public class TxFastPath {
  static int bad = 0;

  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    for (String ddl : new String[] { "CREATE VERTEX TYPE V", "CREATE PROPERTY V.a LONG (mandatory true, notnull true)", "CREATE PROPERTY V.s STRING",
        "CREATE INDEX ON V (a) NOTUNIQUE" })
      db.command("sql", ddl);
    final List<RID> rids = new ArrayList<>();
    db.begin();
    for (int i = 0; i < n; i++) {
      final var v = db.newVertex("V").set("a", 1000L + i, "s", "x");
      v.save();
      rids.add(v.getIdentity());
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final String[][] reads = { // label, lang, fast, slow
        { "count(*)", "sql", "SELECT count(*) AS c FROM V", "SELECT count(*) AS c FROM V WHERE s = 'x' OR s <> 'x' OR s IS NULL" },
        { "Cypher count(*)", "opencypher", "MATCH (v:V) RETURN count(*) AS c", "MATCH (v:V) WHERE v.a + 0 >= -1 RETURN count(*) AS c" },
        { "min(a)", "sql", "SELECT min(a) AS c FROM V", "SELECT min(a + 0) AS c FROM V" },
        { "max(a)", "sql", "SELECT max(a) AS c FROM V", "SELECT max(a + 0) AS c FROM V" },
        { "Cypher min(a)", "opencypher", "MATCH (v:V) RETURN min(v.a) AS c", "MATCH (v:V) RETURN min(v.a + 0) AS c" },
        { "Cypher max(a)", "opencypher", "MATCH (v:V) RETURN max(v.a) AS c", "MATCH (v:V) RETURN max(v.a + 0) AS c" },
        { "count WHERE a < 1010", "sql", "SELECT count(*) AS c FROM V WHERE a < 1010", "SELECT count(*) AS c FROM V WHERE a + 0 < 1010" },
        { "count WHERE a = 5", "sql", "SELECT count(*) AS c FROM V WHERE a = 5", "SELECT count(*) AS c FROM V WHERE a + 0 = 5" },
        { "Cypher count WHERE a = 5", "opencypher", "MATCH (v:V) WHERE v.a = 5 RETURN count(*) AS c", "MATCH (v:V) WHERE v.a + 0 = 5 RETURN count(*) AS c" },
        { "first 3 by a ASC", "sql", "SELECT a AS c FROM V ORDER BY a ASC LIMIT 3", "SELECT a + 0 AS c FROM V ORDER BY c ASC LIMIT 3" },
        { "first 3 by a DESC", "sql", "SELECT a AS c FROM V ORDER BY a DESC LIMIT 3", "SELECT a + 0 AS c FROM V ORDER BY c DESC LIMIT 3" },
        { "SQL a ORDER BY a ASC LIMIT 3", "sql", "SELECT a AS c FROM V WHERE a >= 0 ORDER BY a ASC LIMIT 3", "SELECT a + 0 AS c FROM V ORDER BY c ASC LIMIT 3" },
        { "rows WHERE a BETWEEN 0 AND 49", "sql", "SELECT count(*) AS c FROM (SELECT a FROM V WHERE a BETWEEN 0 AND 49)",
          "SELECT count(*) AS c FROM V WHERE a + 0 >= 0 AND a + 0 <= 49" },
        { "count WHERE a > 9999999", "sql", "SELECT count(*) AS c FROM V WHERE a > 9999999", "SELECT count(*) AS c FROM V WHERE a + 0 > 9999999" },
        { "count WHERE a IN [0, 5, 7]", "sql", "SELECT count(*) AS c FROM V WHERE a IN [0, 5, 7]", "SELECT count(*) AS c FROM V WHERE a + 0 IN [0, 5, 7]" },
        { "Cypher count WHERE a < 1010", "opencypher", "MATCH (v:V) WHERE v.a < 1010 RETURN count(*) AS c",
          "MATCH (v:V) WHERE v.a + 0 < 1010 RETURN count(*) AS c" },
        { "Cypher first 3 by a ASC", "opencypher", "MATCH (v:V) RETURN v.a AS c ORDER BY v.a ASC LIMIT 3",
          "MATCH (v:V) RETURN v.a + 0 AS c ORDER BY c ASC LIMIT 3" } };
    final Random rnd = new Random(59);
    db.begin();
    for (int i = 0; i < 50; i++)
      db.newVertex("V").set("a", (long) i, "s", "x").save();
    for (int i = 0; i < 50; i++)
      db.newVertex("V").set("a", 10_000_000L + i, "s", "x").save();
    Collections.shuffle(rids, rnd);
    for (int i = 0; i < 30; i++)
      rids.get(i).asVertex().delete();
    for (int i = 30; i < 50; i++)
      rids.get(i).asVertex().modify().set("a", 5L).save();
    check(db, reads, "inside the transaction");
    if (Boolean.getBoolean("plans"))
      for (String[] r : reads)
        try (ResultSet rs = db.query(r[1], "EXPLAIN " + r[2])) {
          final Result x = rs.next();
          final Object p = x.getProperty("executionPlanAsString") != null ? x.getProperty("executionPlanAsString") : x.toJSON();
          System.out.println("\nRESULT plan " + r[0] + ": " + p.toString().replace("\n", " | ").replaceAll("\\s+", " "));
        }
    db.rollback();
    check(db, reads, "after rollback");
    // Where must an added key sit to be seen by a range read? 10 keys inside the committed span (duplicates of
    // 1001..1010), 10 below it (500..509), 10 above it (300000..300009); then ranges that cover them.
    db.begin();
    for (int i = 0; i < 10; i++) {
      db.newVertex("V").set("a", 1001L + i, "s", "x").save();
      db.newVertex("V").set("a", 500L + i, "s", "x").save();
      db.newVertex("V").set("a", 300_000L + i, "s", "x").save();
    }
    for (String[] r : new String[][] { { "a BETWEEN 1001 AND 1010 (inside: 10 committed + 10 added)", "a BETWEEN 1001 AND 1010", "a + 0 >= 1001 AND a + 0 <= 1010" },
        { "a BETWEEN 500 AND 509 (below, added only)", "a BETWEEN 500 AND 509", "a + 0 >= 500 AND a + 0 <= 509" },
        { "a BETWEEN 500 AND 1010 (below + inside)", "a BETWEEN 500 AND 1010", "a + 0 >= 500 AND a + 0 <= 1010" },
        { "a >= 200990 (last committed + above)", "a >= 200990", "a + 0 >= 200990" },
        { "a >= 300000 (above, added only)", "a >= 300000", "a + 0 >= 300000" } }) {
      final long x = one(db, "sql", "SELECT count(*) AS c FROM V WHERE " + r[1]), y = one(db, "sql", "SELECT count(*) AS c FROM V WHERE " + r[2]);
      if (x != y)
        bad++;
      System.out.printf("%nRESULT where added keys sit: %-58s index %4d scan %4d %s%n", r[0], x, y, x == y ? "ok" : "WRONG");
    }
    db.rollback();
    // INSERT ... SELECT from the same type
    db.begin();
    long before = one(db, "sql", "SELECT count(*) AS c FROM V WHERE a + 0 < 1100");
    String ret;
    try (ResultSet rs = db.command("sql", "INSERT INTO V FROM SELECT a - 1000 AS a, 'y' AS s FROM V WHERE a < 1100")) {
      long k = 0;
      while (rs.hasNext()) {
        rs.next();
        k++;
      }
      ret = String.valueOf(k);
    } catch (Exception e) {
      ret = "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
    }
    final long ys = one(db, "sql", "SELECT count(*) AS c FROM V WHERE s = 'y'");
    final boolean ok = ys == before;
    if (!ok)
      bad++;
    System.out.printf("%nRESULT INSERT INTO V FROM SELECT a - 1000 ... WHERE a < 1100: source rows %d, inserted %d (returned %s) %s%n", before, ys, ret,
        ok ? "ok" : "WRONG");
    db.rollback();
    System.out.println("\nRESULT " + (bad == 0 ? "all ok" : bad + " WRONG"));
    db.close();
  }

  static void check(Database db, String[][] reads, String when) {
    for (String[] r : reads) {
      final String x = col(db, r[1], r[2]), y = col(db, r[1], r[3]);
      if (!x.equals(y))
        bad++;
      System.out.printf("%nRESULT %-22s %-26s fast %-24s check %-24s %s%n", when, r[0], x, y, x.equals(y) ? "ok" : "WRONG");
    }
  }

  static long one(Database db, String lang, String q) {
    try (ResultSet rs = db.query(lang, q)) {
      return rs.next().<Number>getProperty("c").longValue();
    }
  }

  static String col(Database db, String lang, String q) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query(lang, q)) {
      while (rs.hasNext()) {
        final Object v = rs.next().getProperty("c");
        out.add(v == null ? "null" : String.valueOf(((Number) v).longValue()));
      }
    } catch (Exception e) {
      return "ERR " + e.getClass().getSimpleName();
    }
    return out.toString();
  }
}
