import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.*;
import java.util.*;

/**
 * The same equality lookup with and without an index. Type T has a FLOAT pair (f indexed, g not) and a DOUBLE pair
 * (d indexed, e not); each record holds the same value in both members of a pair. Every operand below converts to the
 * stored value under Type.convert (what the index does to its key), so each lookup should find exactly its record.
 * SQL and Cypher, literals and parameters.
 *
 *   java IndexScanNumbers <dbDir>
 */
public class IndexScanNumbers {
  static int differ = 0, total = 0;

  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    try (Database db = factory.create()) {
      db.command("sql", "CREATE VERTEX TYPE T");
      db.command("sql", "CREATE PROPERTY T.k INTEGER");
      db.command("sql", "CREATE PROPERTY T.f FLOAT");
      db.command("sql", "CREATE PROPERTY T.g FLOAT");
      db.command("sql", "CREATE PROPERTY T.d DOUBLE");
      db.command("sql", "CREATE PROPERTY T.e DOUBLE");
      db.command("sql", "CREATE INDEX ON T (f) NOTUNIQUE");
      db.command("sql", "CREATE INDEX ON T (d) NOTUNIQUE");
      final float[] fs = { 0.1f, 1.0f / 3, 3.14159f, 0.001f };
      final double[] ds = { 0.1, 1.0 / 3, Math.PI, 0.001 };
      db.transaction(() -> {
        for (int i = 0; i < fs.length; i++)
          db.newVertex("T").set("k", i, "f", fs[i], "g", fs[i], "d", ds[i], "e", ds[i]).save();
      });
      for (int i = 0; i < fs.length; i++) {
        final float f = fs[i];
        final String nine = new BigDecimal(f).round(new MathContext(9)).toPlainString();
        System.out.printf("RESULT FLOAT %sf (k=%d)%n", f, i);
        check(db, i, "f", "g", "parameter (double) f = " + (double) f, null, (double) f);
        check(db, i, "f", "g", "parameter Float " + f, null, f);
        check(db, i, "f", "g", "literal " + nine + " (printf %.9g)", nine, null);
        check(db, i, "f", "g", "literal " + f, Float.toString(f), null);
        final double d = ds[i];
        final String seventeen = new BigDecimal(d).round(new MathContext(17)).toPlainString();
        System.out.printf("RESULT DOUBLE %s (k=%d)%n", d, i);
        check(db, i, "d", "e", "parameter new BigDecimal(\"" + seventeen + "\")", null, new BigDecimal(seventeen));
        check(db, i, "d", "e", "parameter new BigDecimal(d) (exact)", null, new BigDecimal(d));
        check(db, i, "d", "e", "parameter Double " + d, null, d);
      }
      System.out.printf("RESULT %d of %d lookups answer differently with and without the index%n", differ, total);
    }
  }

  static void check(Database db, int k, String indexed, String plain, String label, String literal, Object param) {
    final String rhs = literal != null ? literal : "?";
    final int si = count(db, "sql", "SELECT FROM T WHERE " + indexed + " = " + rhs + " AND k = " + k, param);
    final int sp = count(db, "sql", "SELECT FROM T WHERE " + plain + " = " + rhs + " AND k = " + k, param);
    final String crhs = literal != null ? literal : "$p";
    final int ci = count(db, "opencypher", "MATCH (n:T) WHERE n." + indexed + " = " + crhs + " AND n.k = " + k + " RETURN n", param);
    final int cp = count(db, "opencypher", "MATCH (n:T) WHERE n." + plain + " = " + crhs + " AND n.k = " + k + " RETURN n", param);
    total += 2;
    if (si != sp)
      differ++;
    if (ci != cp)
      differ++;
    System.out.printf("RESULT   %-52s SQL indexed %d, not %d%s | Cypher indexed %d, not %d%s%n", label, si, sp, si != sp ? " <-- differ" : "           ", ci, cp,
        ci != cp ? " <-- differ" : "");
  }

  static int count(Database db, String lang, String q, Object param) {
    int n = 0;
    try (ResultSet rs = param == null ? db.query(lang, q) : lang.equals("sql") ? db.query(lang, q, param) : db.query(lang, q, Map.of("p", param))) {
      while (rs.hasNext()) {
        rs.next();
        n++;
      }
    } catch (Exception e) {
      return -1;
    }
    return n;
  }
}
