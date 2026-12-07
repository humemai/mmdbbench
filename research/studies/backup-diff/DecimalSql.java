import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

/**
 * A DECIMAL property written four ways (SQL with a BigDecimal parameter, SQL with a numeric literal, SQL with a string,
 * the document API), read back, and looked up by the exact value as a parameter and as a literal.
 *
 *   java DecimalSql <dbDir>
 */
public class DecimalSql {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    try (Database db = f.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      db.command("sql", "CREATE PROPERTY T.k STRING");
      db.command("sql", "CREATE PROPERTY T.dec DECIMAL");
      final BigDecimal v = new BigDecimal("12345678901234567890.123456789012345678");
      db.transaction(() -> {
        db.command("sql", "INSERT INTO T SET k = 'sql parameter', dec = ?", v);
        db.command("sql", "INSERT INTO T SET k = 'sql literal', dec = 12345678901234567890.123456789012345678");
        db.command("sql", "INSERT INTO T SET k = 'sql string', dec = '12345678901234567890.123456789012345678'");
        db.newDocument("T").set("k", "document api", "dec", v).save();
        db.command("sql", "INSERT INTO T SET k = 'sql small parameter', dec = ?", new BigDecimal("0.1"));
        db.command("sql", "INSERT INTO T SET k = 'sql small literal', dec = 0.1");
      });
      try (ResultSet rs = db.query("sql", "SELECT k, dec FROM T")) {
        while (rs.hasNext()) {
          final Result r = rs.next();
          final Object d = r.getProperty("dec");
          System.out.printf("RESULT %-20s stored %s (%s)%n", r.<String>getProperty("k"), d, d.getClass().getSimpleName());
        }
      }
      for (String q : new String[] { "SELECT k FROM T WHERE dec = ?", "SELECT k FROM T WHERE dec = 12345678901234567890.123456789012345678",
          "SELECT k FROM T WHERE dec = '12345678901234567890.123456789012345678'" }) {
        final List<String> ks = new ArrayList<>();
        try (ResultSet rs = q.contains("?") ? db.query("sql", q, v) : db.query("sql", q)) {
          while (rs.hasNext())
            ks.add(rs.next().getProperty("k"));
        }
        System.out.printf("RESULT %-70s -> %s%n", q.replace("?", "? (the exact BigDecimal)"), ks);
      }
    }
  }
}
