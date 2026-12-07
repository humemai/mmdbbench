import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

public class DecimalIndexRun {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    for (String type : List.of("Indexed", "Plain")) {
      db.command("sql", "CREATE DOCUMENT TYPE " + type);
      db.command("sql", "CREATE PROPERTY " + type + ".name STRING");
      db.command("sql", "CREATE PROPERTY " + type + ".amount DECIMAL");
    }
    db.command("sql", "CREATE INDEX ON Indexed (amount) NOTUNIQUE");

    List<RID> inserted = new ArrayList<>();
    for (String type : List.of("Indexed", "Plain")) {
      // two transactions; 5.00 and 5 are the same number written with a different scale
      db.transaction(() -> {
        inserted.add(db.newDocument(type).set("name", "apple", "amount", new BigDecimal("5.00")).save().getIdentity());
        db.newDocument(type).set("name", "pear", "amount", new BigDecimal("4.00")).save();
      });
      db.transaction(() -> {
        inserted.add(db.newDocument(type).set("name", "plum", "amount", new BigDecimal("5")).save().getIdentity());
        db.newDocument(type).set("name", "fig", "amount", new BigDecimal("6")).save();
      });
    }
    System.out.println("records with amount 5: " + inserted);

    for (String type : List.of("Plain", "Indexed")) {
      run(db, "SELECT count(*) AS c FROM " + type + " WHERE amount = 5");
      run(db, "SELECT name FROM " + type + " WHERE amount = 5");
    }

    List<String> entries = new ArrayList<>();
    IndexCursor cursor = db.getSchema().getIndexByName("Indexed[amount]").get(new Object[] { new BigDecimal("5") });
    while (cursor.hasNext())
      entries.add(cursor.next().getIdentity().toString());
    System.out.println("Indexed[amount].get(5) -> " + entries);

    // the other order: 5 first, then 5.00
    db.command("sql", "CREATE DOCUMENT TYPE B");
    db.command("sql", "CREATE PROPERTY B.name STRING");
    db.command("sql", "CREATE PROPERTY B.amount DECIMAL");
    db.command("sql", "CREATE INDEX ON B (amount) NOTUNIQUE");
    db.transaction(() -> db.newDocument("B").set("name", "kiwi", "amount", new BigDecimal("5")).save());
    db.transaction(() -> db.newDocument("B").set("name", "lime", "amount", new BigDecimal("5.00")).save());
    run(db, "SELECT name FROM B WHERE amount = 5");
    try {
      db.transaction(() -> db.command("sql", "DELETE FROM B WHERE name = 'lime'"));
      System.out.println("DELETE FROM B WHERE name = 'lime' -> committed");
    } catch (Exception e) {
      Throwable cause = e;
      while (cause.getCause() != null)
        cause = cause.getCause();
      System.out.println("DELETE FROM B WHERE name = 'lime' -> " + e.getClass().getSimpleName() + ", caused by " + cause);
    }
    run(db, "SELECT name FROM B");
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
