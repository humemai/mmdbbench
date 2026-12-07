import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.math.*;
import java.time.*;
import java.util.*;

/**
 * Index interplay for coerced writes: write one value into a declared property of an indexed type and of an identical
 * type without the index, then look it up by the stored value and by the original input, in SQL and openCypher.
 * Prints per case: stored value, and counts {sql idx, sql scan, cypher idx, cypher scan} for each operand.
 */
public class IndexMatrix {
  static Database db;
  static int n = 0;

  record Case(String type, Object input, Object[] operands) {
  }

  static final LocalDateTime LDT = LocalDateTime.of(2026, 10, 3, 10, 20, 30, 123456789);

  public static void main(String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    System.out.println("# ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final List<Case> cases = List.of(//
        new Case("INTEGER", 12.7d, new Object[] { 12, 12.7d, "12" }),//
        new Case("INTEGER", "12", new Object[] { 12, "12", 12L }),//
        new Case("INTEGER", true, new Object[] { true, 1 }),//
        new Case("SHORT", "", new Object[] { (short) 0, 0, "" }),//
        new Case("LONG", 1e19d, new Object[] { Long.MAX_VALUE, 1e19d }),//
        new Case("LONG", new BigInteger("12345678901234567890"), new Object[] { -6101065172474983726L, new BigInteger("12345678901234567890") }),//
        new Case("LONG", LDT, new Object[] { 1791022830123L, LDT }),//
        new Case("BOOLEAN", 0.5d, new Object[] { false, 0.5d, true }),//
        new Case("BOOLEAN", 4294967296L, new Object[] { false, 4294967296L, true }),//
        new Case("DATE", "2026-10-03 10:20:30", new Object[] { LocalDate.of(2026, 10, 3), "2026-10-03 10:20:30", "2026-10-03" }),//
        new Case("DATE", 12, new Object[] { LocalDate.of(1970, 1, 13), 12 }),//
        new Case("DATETIME", "12", new Object[] { "12", 12, 12L }),//
        new Case("DATETIME", "1791000000000", new Object[] { "1791000000000", 1791000000000L }),//
        new Case("DATETIME", true, new Object[] { true }),//
        new Case("DATETIME", LocalDate.of(2026, 10, 3), new Object[] { LocalDate.of(2026, 10, 3), LocalDateTime.of(2026, 10, 3, 0, 0) }),//
        new Case("DATETIME_MICROS", LDT, new Object[] { LDT.withNano(123456000), LDT, "2026-10-03 10:20:30.123456" }),//
        new Case("DATETIME_SECOND", "2026-10-03 10:20:30.5", new Object[] { LocalDateTime.of(2026, 10, 3, 10, 20, 30), "2026-10-03 10:20:30.5" }),//
        new Case("DECIMAL", true, new Object[] { true }),//
        new Case("DECIMAL", new ArrayList<>(List.of(1, 2)), new Object[] { new ArrayList<>(List.of(1, 2)) }),//
        new Case("STRING", 12, new Object[] { "12", 12 }),//
        new Case("STRING", new byte[] { 1, 2, 3 }, new Object[] { new byte[] { 1, 2, 3 } }),//
        new Case("LINK", "abc", new Object[] { "abc" }),//
        new Case("BINARY", 12, new Object[] { 12, new byte[] { 12 } }),//
        new Case("FLOAT", 0.1d, new Object[] { 0.1f, 0.1d }),//
        new Case("DOUBLE", 0.1f, new Object[] { 0.1d, 0.1f })//
    );
    for (Case c : cases) {
      final String ti = "VI" + n, ts = "VS" + (n++);
      for (String t : new String[] { ti, ts }) {
        db.command("sql", "CREATE VERTEX TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".p " + c.type);
      }
      db.command("sql", "CREATE INDEX ON " + ti + " (p) NOTUNIQUE");
      Object stored = null;
      String writeErr = null;
      for (String t : new String[] { ti, ts }) {
        try {
          final Object[] st = new Object[1];
          db.transaction(() -> {
            final RID r = db.newVertex(t).set("p", c.input).save().getIdentity();
            st[0] = r;
          });
          stored = db.lookupByRID((RID) st[0], true).asDocument().get("p");
        } catch (Throwable e) {
          writeErr = e.getClass().getSimpleName() + ": " + e.getMessage();
        }
      }
      System.out.println("== " + c.type + " <- " + fmt(c.input) + "  stored " + fmt(stored) + (writeErr != null ? "  WRITE ERR " + writeErr : ""));
      for (Object op : c.operands) {
        final String s1 = cnt("sql", "SELECT count(*) AS c FROM " + ti + " WHERE p = ?", op);
        final String s2 = cnt("sql", "SELECT count(*) AS c FROM " + ts + " WHERE p = ?", op);
        final String c1 = cnt("opencypher", "MATCH (n:" + ti + ") WHERE n.p = $v RETURN count(n) AS c", Map.of("v", op));
        final String c2 = cnt("opencypher", "MATCH (n:" + ts + ") WHERE n.p = $v RETURN count(n) AS c", Map.of("v", op));
        final boolean disagree = !(s1.equals(s2) && c1.equals(c2) && s1.equals(c1));
        System.out.println("   p = " + fmt(op) + "  sql idx=" + s1 + " scan=" + s2 + "  cypher idx=" + c1 + " scan=" + c2 + (disagree ? "   <-- DISAGREE" : ""));
      }
    }
    db.close();
    System.exit(0);
  }

  static String cnt(String lang, String q, Object arg) {
    try (ResultSet rs = arg instanceof Map<?, ?> m ? db.query(lang, q, (Map<String, Object>) m) : db.query(lang, q, arg)) {
      return String.valueOf(rs.next().<Object>getProperty("c"));
    } catch (Throwable e) {
      return "ERR(" + e.getClass().getSimpleName() + ")";
    }
  }

  static String fmt(Object v) {
    if (v == null)
      return "null";
    if (v instanceof byte[] b)
      return "byte[]" + Arrays.toString(b);
    return v.getClass().getSimpleName() + ":" + v;
  }
}
