import com.arcadedb.database.*;
import java.util.*;

public class ListSnippet {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      db.command("sql", "CREATE PROPERTY T.a LIST OF DOUBLE");
      db.command("sql", "CREATE PROPERTY T.b LIST OF DOUBLE");
      db.command("sql", "CREATE INDEX ON T (a BY ITEM) NOTUNIQUE");
      db.transaction(() -> db.newDocument("T").set("a", new ArrayList<>(List.of(7.0, 8.5)), "b", new ArrayList<>(List.of(7.0, 8.5))).save());
      p(db.query("sql", "SELECT FROM T WHERE a CONTAINS 7").stream().count()); // indexed
      p(db.query("sql", "SELECT FROM T WHERE b CONTAINS 7").stream().count()); // not indexed
      p(db.query("sql", "SELECT FROM T WHERE a CONTAINS 7.0").stream().count()); // indexed, same type
      p(db.query("sql", "SELECT FROM T WHERE a CONTAINS ?", 7L).stream().count()); // indexed, a Long parameter
    }
  }

  static void p(long n) {
    System.out.println("RESULT " + n);
  }
}
