import com.arcadedb.database.*;
public class ProbeAlterNotNull {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getBuildNumber());
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      db.command("sql", "CREATE PROPERTY T.v INTEGER");
      db.transaction(() -> { db.newDocument("T").set("v", 1).save(); db.newDocument("T").set("v", null).save(); });
      try { db.command("sql", "ALTER PROPERTY T.v NOTNULL true"); System.out.println("ALTER NOTNULL over a stored null -> accepted"); }
      catch (Exception e) { System.out.println("ALTER NOTNULL over a stored null -> refused: " + e.getMessage()); }
      db.command("sql", "CREATE DOCUMENT TYPE U");
      db.transaction(() -> { db.newDocument("U").set("v", 1).save(); db.newDocument("U").set("v", null).save(); });
      try { db.command("sql", "CREATE PROPERTY U.v INTEGER (notnull true)"); System.out.println("CREATE PROPERTY (notnull true) over a stored null -> accepted"); }
      catch (Exception e) { System.out.println("CREATE PROPERTY (notnull true) over a stored null -> refused: " + e.getMessage()); }
    }
  }
}
