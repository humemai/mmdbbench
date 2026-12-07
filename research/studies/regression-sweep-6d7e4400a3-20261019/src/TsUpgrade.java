// Targeted check 4 of the 6d7e4400a3 sweep: a TIMESERIES database written by a77e4fef37 (O) and opened by 6d7e4400a3 (N). The N commits a2abc0eb0a (#9721 per-row null
// bitmap, mutable row format version 2 for new types, nullable Simple-8b layout; #9718/#9720 sealed block layout TSB4, sealed format version 3) change the on-disk formats.
// REMOVE WHEN: the 2026-10-13 regression sweep (6d7e4400a3 against a77e4fef37) is handed back.
//
// Usage: java TsUpgrade write <dir>   : creates the type, loads 24 batches of 500 samples (a compaction after every 6th), leaves the last 3 batches in the mutable buffer.
//        java TsUpgrade verify <dir>  : opens, prints a fixed set of queries (value and Java class of every cell), loads 2 more batches (with real NULL longs), compacts,
//                                       prints the queries again, closes, reopens, prints them a third time.
// The harness runs `write` on O once, copies the directory, and runs `verify` on a copy with O and on a copy with N; the first block of the two verify outputs must be equal.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class TsUpgrade {
  static final long T0 = 1_767_225_600_000L;
  static final int PER = 500;

  static void batch(Database db, int k, boolean realNulls) {
    db.transaction(() -> {
      for (int j = 0; j < PER; j++) {
        final long id = (long) k * PER + j;
        final int h = (int) (id % 4);
        final Double dd = id % 7 == 3 ? null : ((id * 37) % 400) / 4.0 - 20;
        final Float fd = id % 5 == 2 ? null : ((id * 13) % 64) / 8f - 2;
        final boolean llNull = id % 11 == 4;
        final Long ll = llNull ? (realNulls ? null : Long.valueOf(0)) : Long.valueOf((id * 101L) % 1000 - 300);
        final long bg = 9007199254740000L + (id % 1000);
        db.command("sql", "INSERT INTO T SET ts = ?, host = ?, dd = ?, fd = ?, ll = ?, ii = ?, bg = ?", T0 + id * 1000L + h, "h" + h, dd, fd, ll, (int) ((id * 7) % 50) - 10, bg);
      }
    });
  }

  static String cell(Object v) {
    if (v == null) return "null";
    return v + "(" + v.getClass().getSimpleName() + ")";
  }

  static void q(Database db, String tag, String sql, Object... args) {
    final StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.query("sql", sql, args)) {
      int rows = 0;
      while (rs.hasNext() && rows < 12) {
        final Result r = rs.next();
        final List<String> names = new ArrayList<>(r.getPropertyNames());
        Collections.sort(names);
        sb.append(rows++ == 0 ? "" : " ; ");
        for (String n : names)
          sb.append(n).append('=').append(cell(r.getProperty(n))).append(' ');
      }
    } catch (Exception e) {
      sb.append("ERR ").append(e.getClass().getSimpleName()).append(' ').append(String.valueOf(e.getMessage()).split("\n")[0]);
    }
    System.out.println("Q " + tag + " | " + sql + " -> " + sb);
  }

  static void queries(Database db, String phase) {
    System.out.println("PHASE " + phase);
    q(db, phase, "SELECT count(*) AS c, count(ll) AS cl, count(dd) AS cd FROM T");
    q(db, phase, "SELECT sum(dd) AS sd, min(dd) AS nd, max(dd) AS xd, avg(dd) AS ad FROM T");
    q(db, phase, "SELECT sum(ll) AS sl, min(ll) AS nl, max(ll) AS xl, avg(ll) AS al FROM T");
    q(db, phase, "SELECT sum(ii) AS si, min(ii) AS ni, max(ii) AS xi, avg(ii) AS ai FROM T");
    q(db, phase, "SELECT sum(bg) AS sb, min(bg) AS nb, max(bg) AS xb, avg(bg) AS ab FROM T");
    q(db, phase, "SELECT host, count(*) AS c, sum(ll) AS sl, min(ll) AS nl, max(bg) AS xb FROM T GROUP BY host ORDER BY host");
    q(db, phase, "SELECT count(*) AS c FROM T WHERE ll = 0");
    q(db, phase, "SELECT count(*) AS c, sum(ii) AS si FROM T WHERE ll > 100");
    q(db, phase, "SELECT count(*) AS c, max(bg) AS xb FROM T WHERE bg >= 9007199254740500");
    q(db, phase, "SELECT count(*) AS c FROM T WHERE ts >= ? AND ts < ?", T0 + 2_000_000L, T0 + 4_000_000L);
    q(db, phase, "SELECT ts, ll FROM T ORDER BY ts LIMIT 3");
    q(db, phase, "SELECT ts, ll FROM T WHERE ll = 0 ORDER BY ts LIMIT 3");
    q(db, phase, "SELECT count(*) AS c FROM T WHERE ll IS NULL");
  }

  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(a[1] + "/upg");
    if (a[0].equals("write")) {
      if (f.exists()) f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (dd DOUBLE, fd FLOAT, ll LONG, ii INTEGER, bg LONG) SHARDS 2").close();
      for (int k = 0; k < 24; k++) {
        batch(db, k, false);
        if (k % 6 == 5 && k < 21) db.command("sql", "COMPACT TIMESERIES TYPE T").close();
      }
      queries(db, "written");
      db.close();
      System.exit(0);
    }
    Database db = f.open();
    queries(db, "reopened-as-found");
    for (int k = 24; k < 26; k++) batch(db, k, true);
    queries(db, "after-new-batches-mutable");
    db.command("sql", "COMPACT TIMESERIES TYPE T").close();
    queries(db, "after-compact");
    db.close();
    db = f.open();
    queries(db, "after-reopen");
    db.close();
    System.exit(0);
  }
}
