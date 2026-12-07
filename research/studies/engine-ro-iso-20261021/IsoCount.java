// REMOVE WHEN: the draft issue-repeatable-read-count.md is filed or dropped. IsoCount: 100 committed records; thread main begins a transaction (REPEATABLE_READ or READ_COMMITTED, through
// the Java API or through the SQL statement BEGIN ISOLATION), reads, a second thread inserts N records and commits, thread main reads again, then rolls back. Prints what each way of counting answers before and after.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;

public class IsoCount {
  static Database db;
  static long q(String sql) { try (ResultSet rs = db.query("sql", sql)) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  static long iterate(String t) { long c = 0; var it = db.iterateType(t, true); while (it.hasNext()) { it.next(); c++; } return c; }
  static LinkedHashMap<String, Long> readers(String t) {
    LinkedHashMap<String, Long> m = new LinkedHashMap<>();
    m.put("count(*)", q("SELECT count(*) AS c FROM " + t)); m.put("countType", db.countType(t, true));
    m.put("count(*) WHERE v >= 0 (scan)", q("SELECT count(*) AS c FROM " + t + " WHERE v >= 0")); m.put("count(*) WHERE id >= 0 (index)", q("SELECT count(*) AS c FROM " + t + " WHERE id >= 0"));
    m.put("count(id)", q("SELECT count(id) AS c FROM " + t)); m.put("iterateType", iterate(t)); m.put("point read id = 120", q("SELECT count(*) AS c FROM " + t + " WHERE id = 120"));
    return m;
  }
  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    DatabaseFactory F = new DatabaseFactory(a[0]); if (F.exists()) F.open().drop(); db = F.create(); int n = 0;
    for (String api : new String[] {"java-api", "sql"}) for (String level : new String[] {"READ_COMMITTED", "REPEATABLE_READ"}) for (int add : new int[] {50, 5000}) {
      String T = "T" + n++; db.command("sql", "CREATE DOCUMENT TYPE " + T); db.command("sql", "CREATE PROPERTY " + T + ".id LONG"); db.command("sql", "CREATE INDEX ON " + T + " (id) UNIQUE");
      db.transaction(() -> { for (int i = 0; i < 100; i++) db.command("sql", "INSERT INTO " + T + " SET id = ?, v = 0", i); });
      CountDownLatch go = new CountDownLatch(1), done = new CountDownLatch(1);
      Thread w = new Thread(() -> { try { go.await(); db.transaction(() -> { for (int i = 100; i < 100 + add; i++) db.command("sql", "INSERT INTO " + T + " SET id = ?, v = 0", i); }); } catch (Exception e) { e.printStackTrace(); } finally { done.countDown(); } });
      w.start();
      if (api.equals("sql")) { try (ResultSet r = db.command("sql", "BEGIN ISOLATION " + level)) { } } else db.begin(Database.TRANSACTION_ISOLATION_LEVEL.valueOf(level));
      var before = readers(T); go.countDown(); done.await(); var after = readers(T);
      if (api.equals("sql")) { try (ResultSet r = db.command("sql", "ROLLBACK")) { } } else db.rollback();
      w.join();
      StringBuilder sb = new StringBuilder(); for (String k : before.keySet()) sb.append(k).append(": ").append(before.get(k)).append(" -> ").append(after.get(k)).append(" ; ");
      System.out.println("RESULT " + api + " | " + level + " | +" + add + " | " + sb);
    }
    db.close();
  }
}
