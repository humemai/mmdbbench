import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * A FLOAT property read back and looked up by the value read: f is indexed, g is the same property without an index,
 * both holding the same float. The lookup value is Document.getDouble(), the float widened to double ((double) f, what
 * Number.doubleValue() and an embedded client that widens a float give back), the float itself, its shortest decimal as
 * a double, and the 9-significant-digit literal printf("%.9g") gives. Every operand here converts to the stored float.
 *
 *   java FloatScan <dbDir>
 */
public class FloatScan {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    try (Database db = factory.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      db.command("sql", "CREATE PROPERTY T.k INTEGER");
      db.command("sql", "CREATE PROPERTY T.f FLOAT");
      db.command("sql", "CREATE PROPERTY T.g FLOAT");
      db.command("sql", "CREATE INDEX ON T (f) NOTUNIQUE");
      final float[] values = { 0.1f, 1.0f / 3, 3.14159f, 2.5f, 16777217.0f, 1.0e-3f };
      db.transaction(() -> {
        for (int i = 0; i < values.length; i++)
          db.newDocument("T").set("k", i, "f", values[i], "g", values[i]).save();
      });
      int scanMisses = 0, total = 0;
      try (ResultSet rows = db.query("sql", "SELECT FROM T ORDER BY k")) {
        while (rows.hasNext()) {
          final Document doc = rows.next().getElement().get();
          final int k = doc.getInteger("k");
          final float stored = doc.getFloat("g");
          final double asDouble = doc.getDouble("g");
          System.out.printf("RESULT k=%d stored %sf, getDouble() %s%n", k, stored, asDouble);
          final Object[][] operands = { { "getDouble() as a parameter", asDouble }, { "(double) f as a parameter", (double) stored },
              { "the Float as a parameter", stored },
              { "Double.valueOf(Float.toString(f)) as a parameter", Double.valueOf(Float.toString(stored)) } };
          for (Object[] op : operands) {
            final int idx = count(db, "SELECT FROM T WHERE f = ? AND k = ?", op[1], k), scan = count(db, "SELECT FROM T WHERE g = ? AND k = ?", op[1], k);
            total++;
            if (idx != scan)
              scanMisses++;
            System.out.printf("RESULT   %-50s indexed f: %d, unindexed g: %d%s%n", op[0], idx, scan, idx != scan ? "   <-- differ" : "");
          }
          final String lit = new java.math.BigDecimal(stored).round(new java.math.MathContext(9)).toPlainString();
          final int idx = count(db, "SELECT FROM T WHERE f = " + lit + " AND k = ?", k), scan = count(db, "SELECT FROM T WHERE g = " + lit + " AND k = ?", k);
          total++;
          if (idx != scan)
            scanMisses++;
          System.out.printf("RESULT   %-50s indexed f: %d, unindexed g: %d%s%n", "literal " + lit + " (9 digits)", idx, scan, idx != scan ? "   <-- differ" : "");
        }
      }
      System.out.printf("RESULT %d of %d lookups answer differently with and without the index%n", scanMisses, total);
    }
  }

  static int count(Database db, String q, Object... args) {
    int n = 0;
    try (ResultSet rs = db.query("sql", q, args)) {
      while (rs.hasNext()) {
        rs.next();
        n++;
      }
    }
    return n;
  }
}
