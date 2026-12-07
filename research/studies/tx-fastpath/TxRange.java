import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Does an index range read inside a transaction see the records that transaction inserted? V(a LONG) with a
 * -Dkind (NOTUNIQUE or UNIQUE) index, N committed vertices with a = 1000..1000+N-1. In one transaction insert 10 with
 * a = 500..509, then count a < 1010, a BETWEEN 500 AND 509, and a = 505 through the index and by a scan. Also through
 * the index API: TypeIndex.range([500], [1009]) and get([505]).
 *
 *   java TxRange <dbDir> <n>
 */
public class TxRange {
  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]);
    final String kind = System.getProperty("kind", "NOTUNIQUE");
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", index " + kind);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.a LONG");
    db.command("sql", "CREATE INDEX ON V (a) " + kind);
    db.begin();
    for (int i = 0; i < n; i++) {
      db.newVertex("V").set("a", 1000L + i).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.begin();
    for (int i = 0; i < 10; i++)
      db.newVertex("V").set("a", 500L + i).save();
    for (String[] q : new String[][] { { "a < 1010", "a + 0 < 1010" }, { "a BETWEEN 500 AND 509", "a + 0 >= 500 AND a + 0 <= 509" }, { "a = 505", "a + 0 = 505" } }) {
      final long x = c(db, "SELECT count(*) AS c FROM V WHERE " + q[0]), y = c(db, "SELECT count(*) AS c FROM V WHERE " + q[1]);
      System.out.printf("%nRESULT in the transaction, %-24s index %3d scan %3d %s%n", q[0], x, y, x == y ? "ok" : "WRONG");
    }
    final com.arcadedb.index.TypeIndex idx = (com.arcadedb.index.TypeIndex) db.getSchema().getType("V").getIndexesByProperties("a").iterator().next();
    long r = 0, g = 0;
    for (var cur = idx.range(true, new Object[] { 500L }, true, new Object[] { 1009L }, true); cur.hasNext(); cur.next())
      r++;
    for (var cur = idx.get(new Object[] { 505L }); cur.hasNext(); cur.next())
      g++;
    System.out.printf("%nRESULT in the transaction, index API: range([500], [1009]) %d (want 20), get([505]) %d (want 1)%n", r, g);
    db.commit();
    System.out.printf("%nRESULT after commit, a < 1010: index %d scan %d%n", c(db, "SELECT count(*) AS c FROM V WHERE a < 1010"),
        c(db, "SELECT count(*) AS c FROM V WHERE a + 0 < 1010"));
    db.close();
  }

  static long c(Database db, String q) {
    try (ResultSet rs = db.query("sql", q)) {
      return rs.next().<Number>getProperty("c").longValue();
    }
  }
}
