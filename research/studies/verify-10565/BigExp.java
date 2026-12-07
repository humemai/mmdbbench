// REMOVE WHEN: the follow-up comment on ArcadeData/arcadedb#10565 (BigDecimal DoS point, final head) is posted or dropped.
// BigExp DIR: a number with a huge exponent as a bound of a TIMESERIES timestamp, a plain DATETIME property and a document type: literal and parameter classes, SELECT and DELETE,
// every statement in its own thread with a 20 s limit; prints the elapsed time and the answer (or the exception class). A statement that is still running after 20 s is reported TIMEOUT.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.*;
import java.util.*;
import java.util.concurrent.*;

public class BigExp {
  static Database db;
  static void run(String q, Map<String, Object> pm) { db.begin(); try { db.command("sql", q, pm).close(); db.commit(); } catch (Throwable e) { if (db.isTransactionActive()) db.rollback(); throw e; } }
  static String sel(String t, String col, String w, Map<String, Object> pm) {
    try (ResultSet rs = db.query("sql", "SELECT t FROM " + t + " WHERE " + w, pm)) { int n = 0; while (rs.hasNext()) { rs.next(); n++; } return "rows=" + n; }
  }
  static void reset(String t, boolean dt) {
    run("DELETE FROM " + t, Map.of());
    for (long x : new long[] { 1000, 2000, 3000 }) run("INSERT INTO " + t + " SET " + (dt ? "dt = " + x + "," : "ts = " + x + ",") + " t = '" + x + "'" + (t.equals("D1") ? ", i = 1" : ""), Map.of());
  }
  static void timed(String label, Callable<String> c) throws Exception {
    ExecutorService ex = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    long t0 = System.nanoTime(); String res;
    Future<String> f = ex.submit(c);
    try { res = f.get(20, TimeUnit.SECONDS); } catch (TimeoutException e) { res = "TIMEOUT (still running after 20 s)"; f.cancel(true); }
    catch (ExecutionException e) { Throwable x = e.getCause(); res = "ERR " + x.getClass().getSimpleName() + (x instanceof OutOfMemoryError ? "" : ": " + String.valueOf(x.getMessage()).replaceAll("\\s+", " ").substring(0, Math.min(80, String.valueOf(x.getMessage()).length()))); }
    System.out.printf("ROW|%s|%d ms|%s%n", label, (System.nanoTime() - t0) / 1_000_000, res); System.out.flush();
    ex.shutdownNow();
  }
  public static void main(String[] a) throws Exception {
    db = new DatabaseFactory(a[0]).create(); System.out.println("engine " + com.arcadedb.Constants.getVersion());
    run("CREATE TIMESERIES TYPE D1 TIMESTAMP ts TAGS (t STRING) FIELDS (i INTEGER)", Map.of());
    run("CREATE DOCUMENT TYPE D2", Map.of()); run("CREATE DOCUMENT TYPE D3", Map.of()); run("CREATE PROPERTY D3.dt DATETIME", Map.of());
    String[] nums = { "1E+999999999", "-1E+999999999", "1E-999999999", "-1E-999999999", "1E+99999", "123456789E+999999000" };
    for (String n : nums) {
      for (String t : new String[] { "D1", "D3", "D2" }) {
        String col = t.equals("D1") ? "ts" : t.equals("D3") ? "dt" : "ts";
        boolean dt = !t.equals("D1") && !t.equals("D2");
        for (String o : new String[] { ">=", "<", "=" }) {
          final String ft = t, fc = col, fo = o, fn = n;
          timed("SELECT " + t + " literal " + col + " " + o + " " + n, () -> { reset(ft, ft.equals("D3")); return sel(ft, fc, fc + " " + fo + " " + fn, Map.of()); });
          timed("SELECT " + t + " param BigDecimal " + col + " " + o + " :p=" + n, () -> { reset(ft, ft.equals("D3")); return sel(ft, fc, fc + " " + fo + " :p", Map.of("p", new BigDecimal(fn))); });
        }
        if (t.equals("D1")) {
          final String fn = n;
          timed("SELECT D1 literal BETWEEN 0 AND " + n, () -> { reset("D1", false); return sel("D1", "ts", "ts BETWEEN 0 AND " + fn, Map.of()); });
          timed("SELECT D1 literal BETWEEN " + n + " AND 0", () -> { reset("D1", false); return sel("D1", "ts", "ts BETWEEN " + fn + " AND 0", Map.of()); });
          timed("DELETE D1 literal ts <= " + n, () -> { reset("D1", false); run("DELETE FROM D1 WHERE ts <= " + fn, Map.of()); try (ResultSet rs = db.query("sql", "SELECT t FROM D1")) { int c = 0; while (rs.hasNext()) { rs.next(); c++; } return "left=" + c; } });
          timed("DELETE D1 param BigDecimal ts <= :p=" + n, () -> { reset("D1", false); run("DELETE FROM D1 WHERE ts <= :p", Map.of("p", new BigDecimal(fn))); try (ResultSet rs = db.query("sql", "SELECT t FROM D1")) { int c = 0; while (rs.hasNext()) { rs.next(); c++; } return "left=" + c; } });
        }
      }
    }
    System.exit(0);
  }
}
