import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

public class LazyAfterClose {
  public static void main(String[] args) throws Exception {
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    try (Database db = factory.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE Person");
      db.transaction(() -> { for (String n : new String[] { "Ann", "Bob" }) db.command("sql", "INSERT INTO Person SET name = ?", n); });
    }
    final Database db = factory.open();
    final ResultSet lazy = db.query("sql", "SELECT FROM Person");
    db.close();
    try {
      Result r = lazy.next();
      System.out.println("next() ok: " + r.getIdentity() + " isElement=" + r.isElement());
      System.out.println("getProperty -> " + r.getProperty("name"));
    } catch (Throwable e) { e.printStackTrace(System.out); }
  }
}
