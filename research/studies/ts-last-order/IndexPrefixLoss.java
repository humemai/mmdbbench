import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * A lookup by the first property of a composite index misses entries. Point(host STRING, ts LONG), an index on (host,
 * ts), 300,000 documents over 10 hosts (ts = (i / 10) * 10, so 30,000 per host), committed every 1,000. For one host it
 * counts the rows four ways: SQL through the index, SQL by a scan that cannot use the index, the index API over the
 * one-property key range [host]..[host], and the index API over [host, Long.MIN_VALUE]..[host, Long.MAX_VALUE]. Then it closes and reopens the database
 * and counts again. -Dunique=false makes the index NOTUNIQUE.
 *
 *   java IndexPrefixLoss <dbDir>
 */
public class IndexPrefixLoss {
  static final int N = 300_000, HOSTS = 10, COMMIT = 1_000;

  public static void main(String[] a) {
    final boolean unique = Boolean.parseBoolean(System.getProperty("unique", "true"));
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", " + (unique ? "UNIQUE" : "NOTUNIQUE"));
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Point");
    db.command("sql", "CREATE PROPERTY Point.host STRING");
    db.command("sql", "CREATE PROPERTY Point.ts LONG");
    db.command("sql", "CREATE INDEX ON Point (host, ts) " + (unique ? "UNIQUE" : "NOTUNIQUE"));
    db.begin();
    for (int i = 0; i < N; i++) {
      db.newDocument("Point").set("host", "host_" + (i % HOSTS), "ts", (long) (i / HOSTS) * 10).save();
      if ((i + 1) % COMMIT == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    report(db, "after the load");
    db.close();
    db = f.open();
    report(db, "after reopening");
    if (Boolean.getBoolean("workaround")) {
      final long a1 = db.query("sql", "SELECT count(*) AS c FROM Point WHERE host = 'host_7' AND ts >= 0").next().<Number>getProperty("c").longValue();
      final long a2 = db.query("sql", "SELECT count(*) AS c FROM Point WHERE host = 'host_7' AND ts >= -9223372036854775808").next().<Number>getProperty("c")
          .longValue();
      final long a3 = db.query("opencypher", "MATCH (p:Point) WHERE p.host = 'host_7' RETURN count(p) AS c").next().<Number>getProperty("c").longValue();
      db.begin();
      long del;
      try (ResultSet rs = db.command("sql", "DELETE FROM Point WHERE host = 'host_5' AND ts >= 0")) {
        del = rs.next().<Number>getProperty("count").longValue();
      }
      db.commit();
      final long left5 = db.query("sql", "SELECT count(*) AS c FROM Point WHERE host.toUpperCase() = 'HOST_5'").next().<Number>getProperty("c").longValue();
      System.out.printf("%nRESULT workaround: host = 'host_7' AND ts >= 0 -> %d; AND ts >= Long.MIN -> %d; Cypher WHERE p.host = 'host_7' -> %d; DELETE ... host = 'host_5' AND ts >= 0 deleted %d, left %d (want 30000, 30000, ?, 30000, 0)%n",
          a1, a2, a3, del, left5);
    }
    if (Boolean.getBoolean("writes")) {
      // the same lookup drives writes: DELETE and UPDATE through WHERE host = ?
      db.begin();
      long deleted;
      try (ResultSet rs = db.command("sql", "DELETE FROM Point WHERE host = 'host_7'")) {
        deleted = rs.next().<Number>getProperty("count").longValue();
      }
      db.commit();
      db.begin();
      long updated;
      try (ResultSet rs = db.command("sql", "UPDATE Point SET flagged = true WHERE host = 'host_3'")) {
        updated = rs.next().<Number>getProperty("count").longValue();
      }
      db.commit();
      final long left7 = db.query("sql", "SELECT count(*) AS c FROM Point WHERE host.toUpperCase() = 'HOST_7'").next().<Number>getProperty("c").longValue();
      final long flagged3 = db.query("sql", "SELECT count(*) AS c FROM Point WHERE host.toUpperCase() = 'HOST_3' AND flagged = true").next().<Number>getProperty("c")
          .longValue();
      System.out.printf("%nRESULT DELETE FROM Point WHERE host = 'host_7': deleted %d, host_7 rows left (by a scan) %d; UPDATE ... WHERE host = 'host_3': updated %d, flagged by a scan %d; want 30000 deleted, 0 left, 30000 updated%n",
          deleted, left7, updated, flagged3);
    }
    db.close();
  }

  static void report(Database db, String when) {
    final String host = "host_7";
    final TypeIndex index = (TypeIndex) db.getSchema().getType("Point").getIndexesByProperties("host", "ts").iterator().next();
    final long sqlIndex = db.query("sql", "SELECT count(*) AS c FROM Point WHERE host = ?", host).next().<Number>getProperty("c").longValue();
    final long sqlScan = db.query("sql", "SELECT count(*) AS c FROM Point WHERE host.toUpperCase() = ?", host.toUpperCase()).next()
        .<Number>getProperty("c").longValue();
    long apiPrefix = 0, apiRange = 0, firstTs = -1;
    final IndexCursor c1 = index.range(true, new Object[] { host }, true, new Object[] { host }, true);
    while (c1.hasNext()) {
      final Identifiable id = c1.next();
      if (apiPrefix++ == 0)
        firstTs = ((Number) id.asDocument().get("ts")).longValue();
    }
    final IndexCursor c2 = index.range(true, new Object[] { host, Long.MIN_VALUE }, true, new Object[] { host, Long.MAX_VALUE }, true);
    while (c2.hasNext()) {
      c2.next();
      apiRange++;
    }
    System.out.printf("%nRESULT %-16s %s: SQL via index %d, SQL by scan %d, index.range([host], [host]) %d (first ts %d), index.range([host, MIN], [host, MAX]) %d; want %d%n", when,
        host, sqlIndex, sqlScan, apiPrefix, firstTs, apiRange, N / HOSTS);
  }
}
