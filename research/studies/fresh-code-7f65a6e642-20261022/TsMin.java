// REMOVE WHEN: see run.sh. TsMin: minimal repro for TIMESERIES predicates on the timestamp column with a non-integer or out-of-range numeric bound (SELECT and DELETE).
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class TsMin {
  static Database db;
  static void run(String q, Object... p) { db.begin(); try { db.command("sql", q, p).close(); db.commit(); } catch (Throwable e) { if (db.isTransactionActive()) db.rollback(); throw e; } }
  static String ts(String type, String where, Object... p) { try (ResultSet rs = db.query("sql", "SELECT FROM " + type + " WHERE " + where, p)) { List<Long> l = new ArrayList<>(); while (rs.hasNext()) { Object o = rs.next().getProperty("ts"); l.add(o instanceof Number n ? n.longValue() : o instanceof Date d ? d.getTime() : o.toString().contains("T") ? java.time.LocalDateTime.parse(o.toString()).toInstant(java.time.ZoneOffset.UTC).toEpochMilli() : Long.valueOf(String.valueOf(o))); } Collections.sort(l); return l.toString(); } catch (Throwable e) { return "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; } }
  public static void main(String[] a) throws Exception {
    db = new DatabaseFactory(a[0]).create(); System.out.println("engine " + com.arcadedb.Constants.getVersion());
    run("CREATE TIMESERIES TYPE D1 TIMESTAMP ts TAGS (t STRING) FIELDS (i INTEGER)"); run("CREATE DOCUMENT TYPE D2");
    for (long x : new long[] { 1000, 2000, 3000 }) { run("INSERT INTO D1 SET ts = " + x + ", t = 'h', i = 1"); run("INSERT INTO D2 SET ts = " + x + ", t = 'h', i = 1"); }
    String[] w = { "ts <= 1e19", "ts < 1e19", "ts > -1e19", "ts >= 2000.5", "ts = 2000.5", "ts < 2000.5", "ts <= 2000.5", "ts > 2000.5", "ts <= :p", "ts <= 9223372036854775808" };
    for (String x : w) { Object[] p = x.contains(":p") ? new Object[] { Map.of("p", Double.MAX_VALUE) } : new Object[0]; System.out.println("SELECT WHERE " + x + (p.length > 0 ? " (p = Double.MAX_VALUE)" : "") + "\n   TIMESERIES: " + ts("D1", x, p) + "\n   DOCUMENT  : " + ts("D2", x, p)); }
    System.out.println("SELECT WHERE 1000 <> ts\n   TIMESERIES: " + ts("D1", "1000 <> ts") + "\n   DOCUMENT  : " + ts("D2", "1000 <> ts"));
    for (String x : new String[] { "ts >= 2000.5", "ts = 2000.5", "ts < 2000.5", "ts <= 1e19" }) {
      for (String t : new String[] { "D1", "D2" }) { run("DELETE FROM " + t); for (long v : new long[] { 1000, 2000, 3000 }) run("INSERT INTO " + t + " SET ts = " + v + ", t = 'h', i = 1"); try { run("DELETE FROM " + t + " WHERE " + x); } catch (Throwable e) { System.out.println("   DELETE refused: " + e.getClass().getSimpleName()); } System.out.println("DELETE WHERE " + x + " on " + (t.equals("D1") ? "TIMESERIES" : "DOCUMENT  ") + " leaves " + ts(t, "1 = 1")); }
    }
    db.close(); System.exit(0);
  }
}
