import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class NullComparisons {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE T");
    db.command("sql", "CREATE PROPERTY T.k INTEGER");
    db.transaction(() -> {
      db.newVertex("T").set("name", "one", "k", 1).save();
      db.newVertex("T").set("name", "five", "k", 5).save();
      db.newVertex("T").set("name", "null", "k", null).save();
      db.newVertex("T").set("name", "missing").save();
    });
    for (String where : new String[] { "k <> 5", "k != 5", "NOT (k = 5)", "k NOT IN [5]", "NOT (k IN [5])", "NOT (k > 2)",
        "NOT (k BETWEEN 4 AND 6)", "k = null", "k <> null", "k >= nothing", "k <= nothing" })
      run(db, "sql", "SELECT name FROM T WHERE " + where + " ORDER BY name");
    run(db, "sql", "SELECT name, CASE WHEN k <> 5 THEN 'yes' ELSE 'no' END AS ne FROM T ORDER BY name");
    for (String where : new String[] { "n.k <> 5", "NOT (n.k = 5)", "NOT (n.k > 2)" })
      run(db, "opencypher", "MATCH (n:T) WHERE " + where + " RETURN n.name AS name ORDER BY name");
    db.close();
  }

  static void run(Database db, String language, String query) {
    List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query(language, query)) {
      while (rs.hasNext()) {
        Result r = rs.next();
        rows.add(r.hasProperty("ne") ? r.getProperty("name") + ":" + r.getProperty("ne") : String.valueOf(r.<Object>getProperty("name")));
      }
      System.out.println(language + ": " + query + " -> " + rows);
    } catch (Exception e) {
      System.out.println(language + ": " + query + " -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }
}
