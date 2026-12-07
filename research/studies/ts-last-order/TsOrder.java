import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Is a composite-index-ordered read right? Point(host STRING, ts LONG), UNIQUE index on (host, ts), N points over H
 * hosts, ts = (i / H) * 10 ascending per host, committed every COMMIT points. For a few hosts, reads
 *   SELECT ts FROM Point WHERE host = ? ORDER BY ts ASC|DESC [LIMIT k]
 * and checks the rows against the known sequence: the first row, the count, and whether the stream is sorted.
 *
 *   java TsOrder <dbDir> <n> <hosts> <commitEvery>
 */
public class TsOrder {
  public static void main(String[] a) throws Exception {
    final int n = Integer.parseInt(a[1]), hosts = Integer.parseInt(a[2]), commit = Integer.parseInt(a[3]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", hosts " + hosts + ", commit every " + commit);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Point");
    db.command("sql", "CREATE PROPERTY Point.host STRING");
    db.command("sql", "CREATE PROPERTY Point.ts LONG");
    db.command("sql", "CREATE INDEX ON Point (host, ts) UNIQUE");
    db.begin();
    for (int i = 0; i < n; i++) {
      db.newDocument("Point").set("host", "host_" + (i % hosts), "ts", (long) (i / hosts) * 10).save();
      if ((i + 1) % commit == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final long perHost = n / hosts;
    // Index content or lookup? A scan that cannot use the index, the type's count, and the same lookup after a pause and
    // after a rebuild of the index
    final String probeHost = "host_7";
    final String idxName = db.getSchema().getType("Point").getIndexesByProperties("host", "ts").iterator().next().getName();
    final java.util.function.Supplier<String> counts = () -> {
      final long viaIndex = db.query("sql", "SELECT count(*) AS c FROM Point WHERE host = ?", probeHost).next().<Number>getProperty("c").longValue();
      final long viaScan = db.query("sql", "SELECT count(*) AS c FROM Point WHERE host.toUpperCase() = ?", probeHost.toUpperCase()).next()
          .<Number>getProperty("c").longValue();
      final long all = db.countType("Point", false);
      return "via index " + viaIndex + ", via scan " + viaScan + ", type count " + all + " (want " + perHost + ", " + perHost + ", " + n + ")";
    };
    System.out.println("\nRESULT counts after load:          " + counts.get());
    if (Boolean.getBoolean("pause")) {
      Thread.sleep(15_000);
      System.out.println("\nRESULT counts after a 15 s pause:  " + counts.get());
    }
    if (Boolean.getBoolean("rebuild")) {
      db.command("sql", "REBUILD INDEX `" + idxName + "`");
      System.out.println("\nRESULT counts after REBUILD INDEX: " + counts.get());
    }
    // The same host's rows without an ORDER BY, counted, and over a ts range: how much of the loss is the ordered read
    for (String host : new String[] { "host_7", "host_" + (hosts - 1) }) {
      final String[][] other = { { "no ORDER BY, rows", "SELECT ts FROM Point WHERE host = ?" },
          { "count(*)", "SELECT count(*) AS c FROM Point WHERE host = ?" },
          { "ts in [0, 1000), rows", "SELECT ts FROM Point WHERE host = ? AND ts >= 0 AND ts < 1000" },
          { "ts in [0, 1000) ASC, rows", "SELECT ts FROM Point WHERE host = ? AND ts >= 0 AND ts < 1000 ORDER BY ts ASC" } };
      for (String[] q : other) {
        long rows = 0, c = -1;
        try (ResultSet rs = db.query("sql", q[1], host)) {
          while (rs.hasNext()) {
            final Result r = rs.next();
            rows++;
            if (r.hasProperty("c"))
              c = ((Number) r.getProperty("c")).longValue();
          }
        }
        final long value = c >= 0 ? c : rows, want = q[0].startsWith("ts in") ? 100 : perHost;
        System.out.printf("%nRESULT %-8s %-28s %7d want %7d %s%n", host, q[0], value, want, value == want ? "ok" : "WRONG");
      }
    }
    for (String host : new String[] { "host_0", "host_7", "host_" + (hosts - 1) }) {
      for (String dir : new String[] { "ASC", "DESC" }) {
        final long expectFirst = dir.equals("ASC") ? 0 : (perHost - 1) * 10;
        for (String lim : new String[] { " LIMIT 1", " LIMIT 5", "" }) {
          final List<Long> got = new ArrayList<>();
          try (ResultSet rs = db.query("sql", "SELECT ts FROM Point WHERE host = ? ORDER BY ts " + dir + lim, host)) {
            while (rs.hasNext())
              got.add(((Number) rs.next().getProperty("ts")).longValue());
          }
          boolean sorted = true;
          for (int i = 1; i < got.size(); i++)
            if (dir.equals("ASC") ? got.get(i) < got.get(i - 1) : got.get(i) > got.get(i - 1))
              sorted = false;
          final boolean ok = !got.isEmpty() && got.get(0) == expectFirst && sorted && (lim.isEmpty() ? got.size() == perHost : true);
          System.out.printf("%nRESULT %-8s %-4s %-8s first %-7s want %-7d rows %-6d sorted %-5s %s%s%n", host, dir, lim.isEmpty() ? "(all)" : lim.trim(),
              got.isEmpty() ? "-" : got.get(0), expectFirst, got.size(), sorted, ok ? "ok" : "WRONG", got.size() <= 5 ? " " + got : "");
        }
      }
    }
    db.close();
  }
}
