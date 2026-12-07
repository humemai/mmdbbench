import com.arcadedb.database.*;
import java.util.Map;

public class SnippetFloat {
  public static void main(String[] args) {
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE T");
      db.command("sql", "CREATE PROPERTY T.f FLOAT");
      db.command("sql", "CREATE PROPERTY T.g FLOAT");
      db.command("sql", "CREATE INDEX ON T (f) NOTUNIQUE");
      db.transaction(() -> db.newVertex("T").set("f", 0.1f, "g", 0.1f).save());
      final double readBack = 0.1f; // 0.10000000149011612, what (double) f and Number.doubleValue() give
      System.out.println("RESULT " + db.query("sql", "SELECT FROM T WHERE f = ?", readBack).stream().count()); // indexed
      System.out.println("RESULT " + db.query("sql", "SELECT FROM T WHERE g = ?", readBack).stream().count()); // not indexed
      System.out.println("RESULT " + db.query("opencypher", "MATCH (n:T) WHERE n.g = $p RETURN n", Map.of("p", readBack)).stream().count());
      System.out.println("RESULT " + db.query("sql", "SELECT FROM T WHERE g = 0.100000001").stream().count()); // printf("%.9g") of 0.1f
    }
  }
}
