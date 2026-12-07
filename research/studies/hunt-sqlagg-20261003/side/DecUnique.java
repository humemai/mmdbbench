import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

public class DecUnique {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE U");
    db.command("sql", "CREATE PROPERTY U.amount DECIMAL");
    db.command("sql", "CREATE INDEX ON U (amount) UNIQUE");
    for (String v : new String[] { "5.00", "5", "5.0" }) {
      try {
        db.transaction(() -> db.newDocument("U").set("amount", new BigDecimal(v)).save());
        System.out.println("insert " + v + " -> ok");
      } catch (Exception e) {
        System.out.println("insert " + v + " -> " + e.getClass().getSimpleName());
      }
    }
    System.out.println("count = " + db.query("sql", "SELECT count(*) AS c FROM U").next().<Object>getProperty("c"));
    // delete then lookups on a NOTUNIQUE run
    db.command("sql", "CREATE DOCUMENT TYPE N");
    db.command("sql", "CREATE PROPERTY N.amount DECIMAL");
    db.command("sql", "CREATE INDEX ON N (amount) NOTUNIQUE");
    for (String v : new String[] { "5.00", "5", "5.0" })
      db.transaction(() -> db.newDocument("N").set("amount", new BigDecimal(v)).save());
    try {
      db.transaction(() -> db.command("sql", "DELETE FROM N WHERE amount = 5.0"));
      System.out.println("delete -> ok");
    } catch (Exception e) {
      System.out.println("delete -> " + e);
    }
    List<String> left = new ArrayList<>();
    db.query("sql", "SELECT amount FROM N").forEachRemaining(r -> left.add(String.valueOf(r.<Object>getProperty("amount"))));
    System.out.println("left (scan) = " + left);
    try {
      System.out.println("count where amount = 5 = " + db.query("sql", "SELECT count(*) AS c FROM N WHERE amount = 5").next().<Object>getProperty("c"));
    } catch (Exception e) {
      System.out.println("count where amount = 5 -> " + e);
    }
    db.close();
  }
}
