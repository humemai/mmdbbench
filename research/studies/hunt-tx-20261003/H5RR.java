import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
public class H5RR {
  static Database db;
  static ExecutorService B = Executors.newSingleThreadExecutor();
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE T");
    db.command("sql", "CREATE PROPERTY T.k INTEGER");
    db.command("sql", "CREATE INDEX ON T (k) UNIQUE");
    for (int size : new int[] {10, 70000}) {
      RID[] r = new RID[2];
      final int base = size * 10;
      db.transaction(() -> { r[0] = db.newVertex("T").set("k", base + 1).set("v", 0).set("s", "x".repeat(size)).save().getIdentity(); r[1] = db.newVertex("T").set("k", base + 2).set("v", 0).save().getIdentity(); });
      db.begin(Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ);
      int first = db.lookupByRID(r[0], true).asDocument().getInteger("v");
      int firstOther = db.lookupByRID(r[1], true).asDocument().getInteger("v");
      B.submit(() -> db.transaction(() -> { db.lookupByRID(r[0], true).asDocument().modify().set("v", 1).save(); db.lookupByRID(r[1], true).asDocument().modify().set("v", 1).save(); })).get();
      int again = db.lookupByRID(r[0], true).asDocument().getInteger("v");
      int otherAgain = db.lookupByRID(r[1], true).asDocument().getInteger("v");
      int sqlV; try (ResultSet rs = db.query("sql", "SELECT v FROM T WHERE k = ?", base + 1)) { sqlV = rs.next().getProperty("v"); }
      int cyV; try (ResultSet rs = db.query("opencypher", "MATCH (t:T {k: $k}) RETURN t.v AS v", Map.of("k", base + 1))) { cyV = ((Number) rs.next().getProperty("v")).intValue(); }
      int scanV = -1; try (ResultSet rs = db.query("sql", "SELECT v, k FROM T")) { while (rs.hasNext()) { Result x = rs.next(); if (((Number) x.getProperty("k")).intValue() == base + 1) scanV = x.getProperty("v"); } }
      db.rollback();
      System.out.println("size " + size + ": REPEATABLE_READ first read v=" + first + "/" + firstOther + ", after concurrent commit: lookupByRID v=" + again + "/" + otherAgain + " sql-index=" + sqlV + " cypher=" + cyV + " sql-scan=" + scanV);
    }
    B.shutdown();
    db.close();
  }
}
