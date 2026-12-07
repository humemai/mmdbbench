import com.arcadedb.database.*;

public class CreatePropertyTypeCheck {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      final String[][] cases = { { "INTEGER", "'abc'" }, { "INTEGER", "true" }, { "DATETIME", "'not a date'" } };
      int i = 0;
      for (String[] c : cases) {
        final String t = "T" + (i++);
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.transaction(() -> db.command("sql", "INSERT INTO " + t + " SET v = " + c[1]).close());
        db.command("sql", "CREATE PROPERTY " + t + ".v " + c[0]);
        final Object v = db.query("sql", "SELECT v FROM " + t).next().getProperty("v");
        System.out.println("v = " + c[1] + ", then CREATE PROPERTY " + t + ".v " + c[0] + " -> accepted; v reads " + v.getClass().getSimpleName() + " " + v);
        final Object scan = db.query("sql", "SELECT count(*) AS c FROM " + t + " WHERE v = " + c[1]).next().getProperty("c");
        try {
          db.command("sql", "CREATE INDEX ON " + t + " (v) NOTUNIQUE");
          System.out.println("  WHERE v = " + c[1] + ": " + scan + " row without an index; CREATE INDEX accepted, then " + db.query("sql",
              "SELECT count(*) AS c FROM " + t + " WHERE v = " + c[1]).next().getProperty("c") + " rows");
        } catch (Exception e) {
          Throwable r = e;
          while (r.getCause() != null && r.getCause() != r)
            r = r.getCause();
          System.out.println("  WHERE v = " + c[1] + ": " + scan + " row without an index; CREATE INDEX refused: " + e.getClass().getSimpleName()
              + ", caused by " + r.getClass().getSimpleName() + ": " + r.getMessage());
        }
      }
    }
  }
}
