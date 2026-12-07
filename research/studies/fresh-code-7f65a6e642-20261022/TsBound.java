// REMOVE WHEN: see run.sh. TsBound DIR: #10528 time-series bound overflow. Same rows in a TIMESERIES type and a plain document type; every predicate shape at the Long boundaries must select (and DELETE) the same rows in both.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class TsBound {
  static Database db;
  static void run(String q, Object... p) { db.begin(); try { db.command("sql", q, p).close(); db.commit(); } catch (Throwable e) { if (db.isTransactionActive()) db.rollback(); throw e; } }
  static String sel(String type, String where, Object... p) { try (ResultSet rs = db.query("sql", "SELECT t FROM " + type + (where.isEmpty() ? "" : " WHERE " + where), p)) { List<Long> l = new ArrayList<>(); while (rs.hasNext()) l.add(Long.parseLong((String) rs.next().getProperty("t"))); Collections.sort(l); return l.toString(); } catch (Throwable e) { return "ERR " + e.getClass().getSimpleName(); } }
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); db = f.create();
    long[] rows = { Long.MIN_VALUE + 1, -5000, -1, 0, 1, 1000, 2000, 3000, Long.MAX_VALUE - 1 };
    run("CREATE TIMESERIES TYPE TS TIMESTAMP ts TAGS (t STRING) FIELDS (i INTEGER)");
    run("CREATE DOCUMENT TYPE DOC");
    for (long x : rows) { try { run("INSERT INTO TS SET ts = " + x + ", t = '" + x + "', i = 1"); } catch (Throwable e) { System.out.println("INSERT-ERR TS " + x + " " + String.valueOf(e.getMessage()).split("\n")[0]); } run("INSERT INTO DOC SET ts = " + x + ", t = '" + x + "', i = 1"); }
    String[] consts = { "9223372036854775807", "9223372036854775806", "9223372036854775808", "-9223372036854775808", "-9223372036854775809", "-9223372036854775807", "0", "-1", "1000", "2000.5", "1e19", "-1e19", "9.223372036854775807E18", "9223372036854775807.5", "0.0", "-0.0", "1000.0", "null", "'abc'", "'2000'", "true" };
    String[] ops = { ">", ">=", "<", "<=", "=", "<>" };
    int bad = 0, n = 0, refused = 0, drefused = 0;
    List<String> wheres = new ArrayList<>();
    for (String c : consts) for (String o : ops) { wheres.add("ts " + o + " " + c); wheres.add(c + " " + o + " ts"); wheres.add("NOT (ts " + o + " " + c + ")"); }
    for (String c : new String[] { "9223372036854775807", "-9223372036854775808", "1000", "9223372036854775808" }) { wheres.add("ts BETWEEN " + c + " AND 9223372036854775807"); wheres.add("ts BETWEEN -9223372036854775808 AND " + c); wheres.add("ts IN [" + c + ", 1000]"); wheres.add("ts > " + c + " AND ts < 9223372036854775807"); wheres.add("ts > " + c + " OR ts < -5000"); wheres.add("ts > " + c + " AND i = 1"); wheres.add("ts >= " + c + " AND i = 1"); }
    wheres.add("ts > :p"); wheres.add(":p < ts"); wheres.add("ts >= :p"); wheres.add("ts <= :p");
    Object[][] params = { { Long.MAX_VALUE }, { Long.MIN_VALUE }, { Double.MAX_VALUE }, { (double) Long.MAX_VALUE }, { new java.math.BigDecimal("9223372036854775808") }, { new java.math.BigInteger("9223372036854775808") }, { Float.POSITIVE_INFINITY }, { Double.NaN }, { 1000L }, { 1000.5 }, { "1000" } };
    for (String w : wheres) {
      boolean hasP = w.contains(":p");
      for (Object[] pr : hasP ? params : new Object[][] { {} }) {
        Map<String, Object> pm = hasP ? Map.of("p", pr[0]) : Map.of();
        String s1, s2; try (ResultSet rs = db.query("sql", "SELECT t FROM TS WHERE " + w, pm)) { List<Long> l = new ArrayList<>(); while (rs.hasNext()) l.add(Long.parseLong((String) rs.next().getProperty("t"))); Collections.sort(l); s1 = l.toString(); } catch (Throwable e) { s1 = "ERR"; }
        try (ResultSet rs = db.query("sql", "SELECT t FROM DOC WHERE " + w, pm)) { List<Long> l = new ArrayList<>(); while (rs.hasNext()) l.add(Long.parseLong((String) rs.next().getProperty("t"))); Collections.sort(l); s2 = l.toString(); } catch (Throwable e) { s2 = "ERR"; }
        n++; if (s1.equals("ERR") && !s2.equals("ERR")) { refused++; } else if (!s1.equals(s2)) { bad++; System.out.println("SELECT-DIFF where=[" + w + "] p=" + (hasP ? pr[0] + "(" + pr[0].getClass().getSimpleName() + ")" : "-") + "\n   TS : " + s1 + "\n   DOC: " + s2); }
      }
    }
    System.out.println("SELECT compared " + n + " differ " + bad + " TS-refused " + refused);
    // DELETE equivalence: for each where, recreate both, delete, compare remaining
    int dn = 0, dbad = 0; String fullRows = sel("DOC", "");
    for (String w : wheres) {
      boolean hasP = w.contains(":p");
      for (Object[] pr : hasP ? new Object[][] { { Long.MAX_VALUE }, { Double.MAX_VALUE }, { new java.math.BigDecimal("9223372036854775808") }, { 1000L } } : new Object[][] { {} }) {
        Map<String, Object> pm = hasP ? Map.of("p", pr[0]) : Map.of();
        String r1 = null, r2 = null;
        for (String t : new String[] { "TS", "DOC" }) {
          run("DELETE FROM " + t);
          for (long x : rows) { try { run("INSERT INTO " + t + " SET ts = " + x + ", t = '" + x + "', i = 1"); } catch (Throwable e) { } }
          String res; try { run("DELETE FROM " + t + " WHERE " + w, pm); res = "ok"; } catch (Throwable e) { res = "ERR"; }
          String rem = sel(t, ""); if (t.equals("TS")) r1 = res + rem; else r2 = res + rem;
        }
        dn++; if (r1.startsWith("ERR")) { drefused++; if (!r1.equals("ERR" + sel("TS", ""))) { } String full = r1.substring(3); if (!full.equals(fullRows)) { dbad++; System.out.println("DELETE-REFUSED-BUT-CHANGED where=[" + w + "] p=" + (hasP ? pr[0] : "-") + " remaining " + full); } } else if (!r1.equals(r2)) { dbad++; System.out.println("DELETE-DIFF where=[" + w + "] p=" + (hasP ? pr[0] : "-") + "\n   TS : " + r1 + "\n   DOC: " + r2); }
      }
    }
    System.out.println("DELETE compared " + dn + " differ " + dbad + " TS-refused " + drefused);
    db.close(); System.exit(0);
  }
}
