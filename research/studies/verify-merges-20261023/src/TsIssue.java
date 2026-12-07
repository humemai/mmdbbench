// REMOVE WHEN: the verification comment for ArcadeData/arcadedb#10565 is posted or dropped.
// TsIssue DIR: every case of ArcadeData/arcadedb#10560 (fractional bounds, out-of-long bounds incl. the parameter classes, constant-left <>) for SELECT and DELETE, against a hand-written oracle (exact decimal comparison of the sample with the bound) and the plain-document twin. Prints ROW|kind|where|param|TS|DOC|EXPECTED|TS ok|DOC ok.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.*;
import java.util.*;
import java.util.function.*;

public class TsIssue {
  static Database db;
  static final long[] ROWS = { 1000, 2000, 3000 };
  static void run(String q, Object... p) { db.begin(); try { db.command("sql", q, p).close(); db.commit(); } catch (Throwable e) { if (db.isTransactionActive()) db.rollback(); throw e; } }
  static void run(String q, Map<String, Object> pm) { db.begin(); try { db.command("sql", q, pm).close(); db.commit(); } catch (Throwable e) { if (db.isTransactionActive()) db.rollback(); throw e; } }
  static void reset(String t) { run("DELETE FROM " + t); for (long x : ROWS) run("INSERT INTO " + t + " SET ts = " + x + ", t = '" + x + "', i = 1"); }
  static String sel(String t, String w, Map<String, Object> pm) {
    try (ResultSet rs = db.query("sql", "SELECT t, ts FROM " + t + (w.isEmpty() ? "" : " WHERE " + w), pm)) {
      List<Long> l = new ArrayList<>(); while (rs.hasNext()) { l.add(Long.parseLong((String) rs.next().getProperty("t"))); }
      Collections.sort(l); return l.toString();
    } catch (Throwable e) { return "ERR " + e.getClass().getSimpleName(); }
  }
  static String exp(LongPredicate keep, boolean invert) { List<Long> l = new ArrayList<>(); for (long x : ROWS) if (keep.test(x) != invert) l.add(x); return l.toString(); }
  static int cmp(long v, Object b) {
    if (b instanceof Float f && f.isInfinite()) return f > 0 ? -1 : 1;
    if (b instanceof Double d && d.isInfinite()) return d > 0 ? -1 : 1;
    BigDecimal bd = b instanceof BigDecimal x ? x : b instanceof BigInteger x ? new BigDecimal(x) : b instanceof Long x ? BigDecimal.valueOf(x) : new BigDecimal(((Number) b).doubleValue());
    return BigDecimal.valueOf(v).compareTo(bd);
  }
  static boolean op(String o, int c) { return switch (o) { case "<" -> c < 0; case "<=" -> c <= 0; case ">" -> c > 0; case ">=" -> c >= 0; case "=" -> c == 0; default -> c != 0; }; }
  record Case(String where, Object param, LongPredicate keep) {}
  public static void main(String[] a) throws Exception {
    db = new DatabaseFactory(a[0]).create(); System.out.println("engine " + com.arcadedb.Constants.getVersion());
    run("CREATE TIMESERIES TYPE D1 TIMESTAMP ts TAGS (t STRING) FIELDS (i INTEGER)"); run("CREATE DOCUMENT TYPE D2");
    List<Case> cs = new ArrayList<>();
    String[] lits = { "2000.5", "1e19", "-1e19", "1000", "2000" };
    BigDecimal[] lb = { new BigDecimal("2000.5"), new BigDecimal("1e19"), new BigDecimal("-1e19"), BigDecimal.valueOf(1000), BigDecimal.valueOf(2000) };
    String[] ops = { ">", ">=", "<", "<=", "=", "<>" };
    for (int k = 0; k < lits.length; k++) for (String o : ops) { final BigDecimal b = lb[k]; final String oo = o;
      cs.add(new Case("ts " + o + " " + lits[k], null, v -> op(oo, cmp(v, b))));
      cs.add(new Case(lits[k] + " " + o + " ts", null, v -> op(oo, -cmp(v, b)))); }
    cs.add(new Case("ts BETWEEN 1500.5 AND 2500.5", null, v -> v >= 1501 && v <= 2500));
    cs.add(new Case("ts BETWEEN 2000.5 AND 1e19", null, v -> v >= 2001));
    cs.add(new Case("NOT (ts >= 2000.5)", null, v -> v < 2000.5));
    cs.add(new Case("ts >= 2000.5 OR ts = 1000", null, v -> v >= 2001 || v == 1000));
    cs.add(new Case("ts < 2000.5 AND ts > 1000", null, v -> v < 2000.5 && v > 1000));
    Object[] ps = { Double.MAX_VALUE, Float.POSITIVE_INFINITY, Double.NaN, new BigDecimal("9223372036854775808"), new BigInteger("9223372036854775808"), -Double.MAX_VALUE, Float.NEGATIVE_INFINITY, 2000.5, 2000L };
    for (Object p : ps) for (String o : new String[] { "<=", "<", ">=", ">", "<>" }) { final String oo = o; final Object pp = p;
      boolean nan = p instanceof Double d && d.isNaN();
      cs.add(new Case("ts " + o + " :p", p, nan ? null : v -> op(oo, cmp(v, pp)))); }
    for (Case c : cs) {
      Map<String, Object> pm = c.param == null ? Map.of() : Map.of("p", c.param);
      String pn = c.param == null ? "-" : c.param + "(" + c.param.getClass().getSimpleName() + ")";
      reset("D1"); reset("D2");
      String s1 = sel("D1", c.where, pm), s2 = sel("D2", c.where, pm), e = c.keep == null ? "n/a (NaN: unspecified)" : exp(c.keep, false);
      System.out.println("ROW|SELECT|" + c.where + "|" + pn + "|" + s1 + "|" + s2 + "|" + e + "|" + (c.keep == null ? "-" : s1.equals(e)) + "|" + (c.keep == null ? "-" : s2.equals(e)));
      String[] r = new String[2]; int i = 0;
      for (String t : new String[] { "D1", "D2" }) { reset(t); String res; try { run("DELETE FROM " + t + " WHERE " + c.where, pm); res = ""; } catch (Throwable ex) { res = "refused(" + ex.getClass().getSimpleName() + ") "; } r[i++] = res + sel(t, "", Map.of()); }
      String de = c.keep == null ? "n/a (NaN: unspecified)" : exp(c.keep, true);
      System.out.println("ROW|DELETE leaves|" + c.where + "|" + pn + "|" + r[0] + "|" + r[1] + "|" + de + "|" + (c.keep == null ? "-" : r[0].equals(de)) + "|" + (c.keep == null ? "-" : r[1].equals(de)));
    }
    // plain DATETIME property (the PR also claims 2000 = dt and 1000 <> dt on a plain type)
    run("CREATE DOCUMENT TYPE D3"); run("CREATE PROPERTY D3.dt DATETIME");
    for (long x : ROWS) run("INSERT INTO D3 SET dt = " + x + ", i = 1");
        try (ResultSet rs = db.query("sql", "SELECT dt FROM D3")) { while (rs.hasNext()) System.out.println("DT-ROW " + rs.next().getProperty("dt")); }
    for (String w : new String[] { "2000 = dt", "dt = 2000", "1000 <> dt", "dt <> 1000", "dt >= 2000.5", "dt = 2000.5", "dt < 2000.5", "dt <= 2000", "2000 < dt", "dt BETWEEN 1500 AND 2500" }) {
      List<String> l = new ArrayList<>(); String out;
      try (ResultSet rs = db.query("sql", "SELECT dt FROM D3 WHERE " + w)) { while (rs.hasNext()) l.add(String.valueOf((Object) rs.next().getProperty("dt")).substring(14)); Collections.sort(l); out = l.toString(); } catch (Throwable ex) { out = "ERR " + ex.getClass().getSimpleName(); }
      System.out.println("DT|" + w + "|" + out);
    }
    db.close(); System.exit(0);
  }
}
