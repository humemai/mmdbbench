import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** SQL: the lexer defines hexadecimal and octal integer literals, the AST builder converts them with Integer.parseInt / Long.parseLong in radix 10. */
public class HexLiteral {
  static Database db;

  static void run(String lang, String q) {
    String out;
    try (ResultSet rs = db.query(lang, q)) { out = rs.hasNext() ? rs.next().toJSON().toString() : "(no row)"; }
    catch (Throwable t) { out = t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0]; }
    System.out.println(lang + " | " + q + "\n      -> " + out);
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    run("sql", "SELECT 255 AS r");
    run("sql", "SELECT 0xFF AS r");
    run("sql", "SELECT 0XFFL AS r");
    run("sql", "SELECT 0x10 + 1 AS r");
    run("sql", "SELECT 010 AS r");
    run("sql", "SELECT 0 AS r");
    run("opencypher", "RETURN 255 AS r");
    run("opencypher", "RETURN 0xFF AS r");
    run("opencypher", "RETURN 0x10 + 1 AS r");
    run("opencypher", "RETURN 0o17 AS r");
    db.close();
  }
}
