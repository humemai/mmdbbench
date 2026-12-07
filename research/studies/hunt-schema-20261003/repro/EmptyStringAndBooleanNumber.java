import com.arcadedb.database.*;

public class EmptyStringAndBooleanNumber {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      final String[] types = { "BYTE", "SHORT", "INTEGER", "LONG", "FLOAT", "DOUBLE", "DECIMAL", "BOOLEAN" };
      for (String t : types)
        db.command("sql", "CREATE PROPERTY T." + t.toLowerCase() + " " + t);
      System.out.println("INSERT INTO T SET <property> = '':");
      for (String t : types)
        System.out.println("  " + t + ": " + write(db, "INSERT INTO T SET " + t.toLowerCase() + " = ''", t.toLowerCase()));
      System.out.println("INSERT INTO T SET boolean = <number>:");
      for (String n : new String[] { "1", "2", "0.5", "-0.5", "4294967296", "1e10" })
        System.out.println("  " + n + ": " + write(db, "INSERT INTO T SET boolean = " + n, "boolean"));
      System.out.println("SELECT count(*) FROM T WHERE boolean = 0.5 -> " + db.query("sql", "SELECT count(*) AS c FROM T WHERE boolean = 0.5").next()
          .getProperty("c"));
      System.out.println("SELECT count(*) FROM T WHERE boolean = false -> " + db.query("sql", "SELECT count(*) AS c FROM T WHERE boolean = false")
          .next().getProperty("c"));
    }
  }

  static String write(Database db, String sql, String prop) {
    try {
      final Object[] v = new Object[1];
      db.transaction(() -> v[0] = db.command("sql", sql).next().getElement().get().get(prop));
      return "stored " + (v[0] == null ? "null" : v[0].getClass().getSimpleName() + " " + v[0]);
    } catch (Exception e) {
      return "refused";
    }
  }
}
