import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * The oldest sample of a TIMESERIES type after COMPACT, when samples arrived out of order. N samples of one series
 * (TAGS host = 'h0'), timestamps drawn so each commit of COMMIT samples covers a random one-hour window of two days,
 * written with SQL INSERT. Before and after COMPACT TIMESERIES TYPE, prints the oldest timestamp three ways against
 * the true minimum: ORDER BY ts ASC LIMIT 1, a bare LIMIT 1, and min(ts); and ORDER BY ts ASC LIMIT 2.
 *
 *   java TsFirstPoint <dbDir> <n> <commit>
 */
public class TsFirstPoint {
  public static void main(String[] a) throws Exception {
    final int n = Integer.parseInt(a[1]), commit = Integer.parseInt(a[2]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", commit every " + commit);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE R TIMESTAMP ts TAGS (host STRING) FIELDS (v DOUBLE)");
    final long T0 = 1_700_000_000_000L;
    final Random rnd = new Random(43);
    long min = Long.MAX_VALUE, window = 0;
    db.begin();
    for (int i = 0; i < n; i++) {
      if (i % commit == 0)
        window = (long) (rnd.nextDouble() * 47 * 3600_000);
      final long ts = T0 + window + (long) (rnd.nextDouble() * 3600_000);
      min = Math.min(min, ts);
      db.command("sql", "INSERT INTO R SET ts = ?, host = 'h0', v = ?", new Date(ts), rnd.nextDouble());
      if ((i + 1) % commit == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    report(db, "before COMPACT", min);
    try (ResultSet rs = db.command("sql", "COMPACT TIMESERIES TYPE R")) {
      System.out.println("\nRESULT " + rs.next().toJSON());
    } catch (com.arcadedb.exception.CommandSQLParsingException e) {
      // 26.9.1 and earlier have no COMPACT statement: the engine call it wraps
      ((com.arcadedb.schema.LocalTimeSeriesType) db.getSchema().getType("R")).getEngine().compactAll();
      System.out.println("\nRESULT compacted with the engine's compactAll() (no COMPACT statement in this build)");
    }
    report(db, "after COMPACT", min);
    db.close();
  }

  static void report(Database db, String when, long min) {
    final String a = ts(db, "SELECT ts FROM R ORDER BY ts ASC LIMIT 1"), b = ts(db, "SELECT ts FROM R LIMIT 1"),
        c = ts(db, "SELECT min(ts) AS ts FROM R"), d = ts(db, "SELECT ts FROM R ORDER BY ts ASC LIMIT 2");
    System.out.printf("%nRESULT %-15s ORDER BY ts ASC LIMIT 1 %s, bare LIMIT 1 %s, min(ts) %s, first of LIMIT 2 %s; true minimum %d%n", when, mark(a, min),
        mark(b, min), mark(c, min), mark(d, min), min);
  }

  static String mark(String got, long min) {
    return got + (got.equals(String.valueOf(min)) ? " (ok)" : " (WRONG)");
  }

  static String ts(Database db, String q) {
    try (ResultSet rs = db.query("sql", q)) {
      final Object o = rs.next().getProperty("ts");
      return String.valueOf(o instanceof Date d ? d.getTime() : o instanceof java.time.Instant i ? i.toEpochMilli()
          : o instanceof java.time.LocalDateTime l ? l.toInstant(java.time.ZoneOffset.UTC).toEpochMilli() : o);
    }
  }
}
