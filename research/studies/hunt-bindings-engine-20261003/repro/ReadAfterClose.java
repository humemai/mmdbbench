import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;
import java.util.concurrent.Callable;

public class ReadAfterClose {
  static void report(final String label, final Callable<Object> read) {
    String r;
    try {
      r = String.valueOf(read.call());
    } catch (Throwable e) {
      r = "throws " + e.getClass().getName() + ": " + e.getMessage();
    }
    System.out.printf("  %-52s -> %s%n", label, r.length() > 110 ? r.substring(0, 110) + "..." : r);
  }

  public static void main(String[] args) throws Exception {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    try (Database db = factory.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE Person");
      db.transaction(() -> {
        for (String name : new String[] { "Ann", "Bob", "Cy" })
          db.command("sql", "INSERT INTO Person SET name = ?", name);
      });
    }

    final Database db = factory.open();
    final Result sorted = db.query("sql", "SELECT FROM Person ORDER BY name").next(); // a record row: a reference to the stored record
    final Result projected = db.query("sql", "SELECT name FROM Person ORDER BY name").next(); // a projection: values copied when the row is made
    final Document ann = db.query("sql", "SELECT FROM Person WHERE name = 'Ann'").next().getElement().get();
    final ResultSet lazy = db.query("sql", "SELECT FROM Person");
    System.out.println("before close:");
    report("sorted row: getProperty(\"name\")", () -> sorted.getProperty("name"));
    report("document: get(\"name\")", () -> ann.get("name"));
    report("document: has(\"name\")", () -> ann.has("name"));
    report("document: getPropertyNames()", () -> ann.getPropertyNames());
    report("document: toMap()", () -> ann.toMap());
    report("document: toJSON()", () -> ann.toJSON());

    db.close();
    System.out.println("after db.close():");
    report("db.query(\"sql\", \"SELECT 1\")", () -> db.query("sql", "SELECT 1"));
    report("sorted row: getProperty(\"name\")", () -> sorted.getProperty("name"));
    report("sorted row: getPropertyNames()", () -> sorted.getPropertyNames());
    report("sorted row: toJSON()", () -> sorted.toJSON());
    report("document: get(\"name\")", () -> ann.get("name"));
    report("document: has(\"name\")", () -> ann.has("name"));
    report("document: getPropertyNames()", () -> ann.getPropertyNames());
    report("document: toMap()", () -> ann.toMap());
    report("document: toJSON()", () -> ann.toJSON());
    report("projected row: getProperty(\"name\") (a copy)", () -> projected.getProperty("name"));
    report("lazy scan: hasNext()", () -> lazy.hasNext());
    report("lazy scan: next().getProperty(\"name\")", () -> lazy.next().getProperty("name"));

    final Database again = factory.open();
    System.out.println("a new handle on the same path:");
    report("SELECT name FROM Person ORDER BY name", () -> again.query("sql", "SELECT name FROM Person ORDER BY name").stream()
        .map(r -> r.getProperty("name")).toList());
    again.close();
  }
}
