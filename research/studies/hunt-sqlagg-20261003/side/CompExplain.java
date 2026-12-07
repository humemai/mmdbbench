import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class CompExplain {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE Composite");
    db.command("sql", "CREATE PROPERTY Composite.a INTEGER");
    db.command("sql", "CREATE PROPERTY Composite.b INTEGER");
    db.command("sql", "CREATE PROPERTY Composite.name STRING");
    db.command("sql", "CREATE INDEX ON Composite (a, b) NOTUNIQUE");
    db.transaction(() -> db.newDocument("Composite").set("name", "r1", "a", 1, "b", 1).save());
    for (String q : new String[] { "SELECT name, a FROM Composite ORDER BY a", "SELECT name FROM Composite ORDER BY a", "SELECT name FROM Composite ORDER BY a, b" }) {
      ResultSet rs = db.query("sql", "EXPLAIN " + q);
      String plan = rs.next().getProperty("executionPlanAsString");
      System.out.println("== " + q + "\n" + plan);
    }
    db.close();
  }
}
