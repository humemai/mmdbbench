// REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

/** GroupByCce DIR: which GROUP BY <tag> aggregate shapes over a TIMESERIES type throw ClassCastException (String to char[])? Tries each shape with the data in the mutable buffer and compacted. */
public class GroupByCce {
  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    DatabaseFactory f = new DatabaseFactory(a[0] + "/g"); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (dd DOUBLE, ll LONG, bg LONG)");
    db.transaction(() -> { for (int i = 0; i < 1000; i++) db.command("sql", "INSERT INTO T SET ts = ?, host = ?, dd = ?, ll = ?, bg = ?", 1767225600000L + i * 1000L, "h" + (i % 4), (double) (i % 50), (long) (i % 70), 9007199254740990L + i % 9); });
    String[] shapes = { "count(*)", "sum(dd)", "max(ll)", "min(bg)", "count(*), sum(dd)", "sum(dd), max(ll)", "max(ll), min(bg)", "count(*) AS c, sum(dd) AS sd, max(ll) AS xl, min(bg) AS nbg", "avg(dd), max(dd)", "min(ll), max(ll)", "sum(ll)", "min(dd)" };
    for (int pass = 0; pass < 2; pass++) {
      if (pass == 1) db.command("sql", "COMPACT TIMESERIES TYPE T");
      for (String sh : shapes) {
        String sql = "SELECT host, " + sh + " FROM T GROUP BY host";
        try (ResultSet rs = db.query("sql", sql)) { int n = 0; while (rs.hasNext()) { rs.next(); n++; } System.out.println((pass == 0 ? "mutable   " : "compacted ") + "ok     " + n + " rows  " + sql); }
        catch (Throwable e) { System.out.println((pass == 0 ? "mutable   " : "compacted ") + "THROWS " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0] + "  " + sql); }
      }
    }
    db.close();
  }
}
