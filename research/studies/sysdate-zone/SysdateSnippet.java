import com.arcadedb.database.*;

public class SysdateSnippet {
  public static void main(String[] args) {
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE E");
      db.command("sql", "CREATE PROPERTY E.at DATETIME");
      final long before = System.currentTimeMillis();
      db.transaction(() -> {
        db.command("sql", "INSERT INTO E SET k = 'sysdate', at = sysdate()");
        db.newDocument("E").set("k", "java", "at", new java.util.Date()).save();
      });
      db.query("sql", "SELECT k, at.asLong() AS ms FROM E").stream()
          .forEach(r -> System.out.println("RESULT " + r.getProperty("k") + " " + Math.round((r.<Long>getProperty("ms") - before) / 3_600_000.0) + " h"));
    }
  }
}
