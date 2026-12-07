import com.arcadedb.database.*;

public class FloatSignedZeroDelete {
  static void run(Database db, String type, String propType, boolean index) {
    db.command("sql", "CREATE DOCUMENT TYPE " + type).close();
    db.command("sql", "CREATE PROPERTY " + type + ".x " + propType).close();
    if (index) db.command("sql", "CREATE INDEX ON " + type + " (x) NOTUNIQUE").close();
    db.transaction(() -> {
      if (propType.equals("FLOAT")) { db.newDocument(type).set("x", 0f).save(); db.newDocument(type).set("x", -0f).save(); }
      else { db.newDocument(type).set("x", 0.0).save(); db.newDocument(type).set("x", -0.0).save(); }
    });
    String result;
    StackTraceElement[] top = null;
    try {
      db.transaction(() -> db.command("sql", "DELETE FROM " + type).close());
      result = "ok";
    } catch (Exception e) {
      Throwable c = e;
      while (c.getCause() != null) c = c.getCause();
      result = e.getClass().getSimpleName() + " caused by " + c;
      top = c.getStackTrace();
    }
    long left;
    try (var rs = db.query("sql", "SELECT count(*) AS n FROM " + type)) { left = ((Number) rs.next().getProperty("n")).longValue(); }
    System.out.printf("  %-6s %-8s %-9s DELETE FROM %s: %s; records left: %d%n", propType, "0 and -0", index ? "indexed" : "no index", type, result, left);
    if (top != null) for (int i = 0; i < 3; i++) System.out.println("      at " + top[i]);
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      run(db, "FI", "FLOAT", true);
      run(db, "DI", "DOUBLE", true);
      run(db, "FN", "FLOAT", false);
    }
  }
}
