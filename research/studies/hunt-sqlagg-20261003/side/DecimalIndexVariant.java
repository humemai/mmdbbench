import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

public class DecimalIndexVariant {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    for (String type : List.of("Plain", "A", "B")) {
      db.command("sql", "CREATE DOCUMENT TYPE " + type);
      db.command("sql", "CREATE PROPERTY " + type + ".name STRING");
      db.command("sql", "CREATE PROPERTY " + type + ".amount DECIMAL");
    }
    db.command("sql", "CREATE INDEX ON A (amount) NOTUNIQUE");
    db.command("sql", "CREATE INDEX ON B (amount) NOTUNIQUE");
    for (String type : List.of("Plain", "A")) {
      db.transaction(() -> {
        db.newDocument(type).set("name", "apple", "amount", new BigDecimal("5.00")).save();
        db.newDocument(type).set("name", "pear", "amount", new BigDecimal("4.00")).save();
      });
      db.transaction(() -> {
        db.newDocument(type).set("name", "plum", "amount", new BigDecimal("5")).save();
        db.newDocument(type).set("name", "fig", "amount", new BigDecimal("6")).save();
      });
    }
    db.transaction(() -> db.newDocument("B").set("name", "kiwi", "amount", new BigDecimal("5")).save());
    db.transaction(() -> db.newDocument("B").set("name", "lime", "amount", new BigDecimal("5.00")).save());
    for (String type : List.of("Plain", "A", "B")) {
      run(db, "SELECT count(*) AS c FROM " + type + " WHERE amount = 5");
      run(db, "SELECT name FROM " + type + " WHERE amount = 5");
    }
    List<String> entries = new ArrayList<>();
    IndexCursor cursor = db.getSchema().getIndexByName("A[amount]").get(new Object[] { new BigDecimal("5") });
    while (cursor.hasNext())
      entries.add(cursor.next().getIdentity().toString());
    System.out.println("A[amount].get(5) -> " + entries);
    List<String> rids = new ArrayList<>();
    db.query("sql", "SELECT FROM A").forEachRemaining(r -> rids.add(r.getIdentity().get() + " " + r.getProperty("name") + "=" + r.<Object>getProperty("amount")));
    System.out.println("A records: " + rids);
    db.close();
  }

  static void run(Database db, String sql) {
    try (ResultSet rs = db.query("sql", sql)) {
      List<String> rows = new ArrayList<>();
      while (rs.hasNext()) {
        Result r = rs.next();
        rows.add(String.valueOf(r.hasProperty("c") ? r.<Object>getProperty("c") : r.<Object>getProperty("name")));
      }
      System.out.println(sql + " -> " + rows);
    } catch (Exception e) {
      System.out.println(sql + " -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }
}
