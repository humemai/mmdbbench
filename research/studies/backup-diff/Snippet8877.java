import com.arcadedb.database.*;

public class Snippet8877 {
  public static void main(String[] args) {
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      db.command("sql", "CREATE PROPERTY T.d DOUBLE");
      db.command("sql", "CREATE PROPERTY T.d2 DOUBLE");
      db.command("sql", "CREATE INDEX ON T (d) NOTUNIQUE");
      db.transaction(() -> db.newDocument("T").set("d", 0.1, "d2", 0.1).save());
      System.out.println("RESULT " + db.query("sql", "SELECT FROM T WHERE d = 0.10000000000000001").stream().count());  // indexed
      System.out.println("RESULT " + db.query("sql", "SELECT FROM T WHERE d2 = 0.10000000000000001").stream().count()); // not indexed
    }
  }
}
