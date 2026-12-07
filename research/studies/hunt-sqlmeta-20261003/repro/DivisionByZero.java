import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.math.BigDecimal;
import java.util.*;

public class DivisionByZero {
  static Database db;

  static void run(String sql) {
    try (ResultSet rs = db.query("sql", sql)) {
      final Result r = rs.next();
      final Object v = r.getProperty("r");
      System.out.printf("  %-28s -> %s%s%n", sql, v, v == null ? "" : " (" + v.getClass().getSimpleName() + ")");
    } catch (Exception e) {
      Throwable c = e;
      while (c.getCause() != null) c = c.getCause();
      System.out.printf("  %-28s -> %s: %s%n", sql, e.getClass().getSimpleName(), c.getMessage());
    }
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db = new DatabaseFactory(args[0]).create();
    db.command("sql", "CREATE DOCUMENT TYPE T").close();
    db.command("sql", "CREATE PROPERTY T.i INTEGER").close();
    db.command("sql", "CREATE PROPERTY T.l LONG").close();
    db.command("sql", "CREATE PROPERTY T.d DOUBLE").close();
    db.command("sql", "CREATE PROPERTY T.m DECIMAL").close();
    db.transaction(() -> db.newDocument("T").set("i", 7, "l", 7L, "d", 7.0, "m", new BigDecimal("7")).save());
    for (String e : new String[] { "i / 0", "l / 0", "d / 0", "m / 0", "i % 0", "l % 0", "d % 0", "m % 0", "7 / 0", "7 % 0", "7.0 / 0", "0.0 / 0" })
      run("SELECT " + e + " AS r FROM T");
    run("SELECT 7 / 0 AS r");
    db.close();
  }
}
