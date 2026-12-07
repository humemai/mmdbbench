import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

/**
 * Edges of the #8872 change (a decimal literal with more digits than a double holds becomes a BigDecimal):
 * 1. a DOUBLE property (indexed, and an unindexed twin) holding 0.1, 1/3 and pi, looked up by the 17-significant-digit
 *    form printf("%.17g") gives (0.10000000000000001, 0.33333333333333331, 3.1415926535897931): the same double, so
 *    the base matched; does the head?
 * 2. the same on a FLOAT property with 9 digits (printf "%.9g" of 0.1f = 0.100000001).
 * 3. what type and value a bare literal yields: negative, exponent forms, 1e400, 1e-500, arithmetic.
 *
 *   java DecimalEdges <dbDir>
 */
public class DecimalEdges {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    try (Database db = f.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      db.command("sql", "CREATE PROPERTY T.k STRING");
      db.command("sql", "CREATE PROPERTY T.d DOUBLE");
      db.command("sql", "CREATE PROPERTY T.d2 DOUBLE");
      db.command("sql", "CREATE PROPERTY T.fl FLOAT");
      db.command("sql", "CREATE PROPERTY T.fl2 FLOAT");
      db.command("sql", "CREATE INDEX ON T (d) NOTUNIQUE");
      db.command("sql", "CREATE INDEX ON T (fl) NOTUNIQUE");
      final double[] ds = { 0.1, 1.0 / 3, Math.PI };
      final float[] fs = { 0.1f, 1.0f / 3, (float) Math.PI };
      db.transaction(() -> {
        for (int i = 0; i < 3; i++)
          db.newDocument("T").set("k", "r" + i, "d", ds[i], "d2", ds[i], "fl", fs[i], "fl2", fs[i]).save();
      });
      for (int i = 0; i < 3; i++) {
        // printf("%.17g") in C rounds the exact binary value; Java's %g pads the shortest form with zeros instead
        final String lit = new BigDecimal(ds[i]).round(new java.math.MathContext(17)).toPlainString();
        final String litF = new BigDecimal(fs[i]).round(new java.math.MathContext(9)).toPlainString();
        final String shortF = Float.toString(fs[i]);
        System.out.printf("RESULT DOUBLE %s (stored %s; printf %%.17g gives %s, parses to the same double: %s)%n", "r" + i, ds[i], lit,
            Double.parseDouble(lit) == ds[i]);
        for (String q : new String[] { "SELECT k FROM T WHERE d = " + lit, "SELECT k FROM T WHERE d2 = " + lit, "SELECT k FROM T WHERE d >= " + lit + " AND d <= " + lit,
            "SELECT k FROM T WHERE d2 >= " + lit + " AND d2 <= " + lit, "SELECT k FROM T WHERE d IN [" + lit + "]" })
          System.out.printf("RESULT   %-75s -> %s%n", q, ks(db, q));
        // 18 significant digits: still the same double, but past what a double carries
        final String lit18 = new BigDecimal(ds[i]).round(new java.math.MathContext(18)).toPlainString();
        for (String q : new String[] { "SELECT k FROM T WHERE d = " + lit18, "SELECT k FROM T WHERE d2 = " + lit18, "SELECT k FROM T WHERE d IN [" + lit18 + "]",
            "SELECT k FROM T WHERE d2 IN [" + lit18 + "]" })
          System.out.printf("RESULT   %-75s -> %s%n", q, ks(db, q));
        for (String q : new String[] { "SELECT k FROM T WHERE d = ?", "SELECT k FROM T WHERE d2 = ?" })
          System.out.printf("RESULT   %-75s -> %s%n", q + " with BigDecimal " + lit, ks(db, q, new BigDecimal(lit)));
        System.out.printf("RESULT FLOAT %s (stored %s; printf %%.9g gives %s, parses to the same float: %s)%n", "r" + i, fs[i], litF,
            Float.parseFloat(litF) == fs[i]);
        for (String q : new String[] { "SELECT k FROM T WHERE fl = " + litF, "SELECT k FROM T WHERE fl2 = " + litF, "SELECT k FROM T WHERE fl = " + shortF,
            "SELECT k FROM T WHERE fl2 = " + shortF, "SELECT k FROM T WHERE fl2 >= " + shortF + " AND fl2 <= " + shortF, "SELECT k FROM T WHERE fl2 IN [" + shortF + "]",
            "SELECT k FROM T WHERE fl2 BETWEEN " + shortF + " AND " + shortF })
          System.out.printf("RESULT   %-75s -> %s%n", q, ks(db, q));
        for (Object prm : new Object[] { fs[i], (double) fs[i], Double.parseDouble(shortF) })
          for (String q : new String[] { "SELECT k FROM T WHERE fl = ?", "SELECT k FROM T WHERE fl2 = ?" })
            System.out.printf("RESULT   %-75s -> %s%n", q + " with " + prm.getClass().getSimpleName() + " " + prm, ks(db, q, prm));
      }
      for (String e : new String[] { "-12345678901234567890.123456789012345678", "1.2345678901234567890123e5", "1e400", "-1e400", "1e-500",
          "0.30000000000000004", "0.10000000000000001", "12345678901234567890.123456789012345678 + 1", "12345678901234567890.123456789012345678 * 2",
          "0.10000000000000001 + 0.2", "0.10000000000000001 = 0.1", "0.10000000000000001 > 0.1", "0x1.8p1", "123456789012345678901234567890" }) {
        try (ResultSet rs = db.query("sql", "SELECT " + e + " AS x")) {
          final Object x = rs.next().getProperty("x");
          System.out.printf("RESULT SELECT %-55s -> %s (%s)%n", e, x, x == null ? "null" : x.getClass().getSimpleName());
        } catch (Exception ex) {
          System.out.printf("RESULT SELECT %-55s -> %s%n", e, ex.getClass().getSimpleName() + ": " + String.valueOf(ex.getMessage()).split("\n")[0]);
        }
      }
    }
  }

  static List<String> ks(Database db, String q, Object... prm) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", q, prm)) {
      while (rs.hasNext())
        out.add(rs.next().getProperty("k"));
    } catch (Exception e) {
      out.add("ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
    }
    return out;
  }
}
