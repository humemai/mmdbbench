import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** SQL: a positional parameter that is a Map is lost when it is the only parameter of a SELECT (it is taken for the named-parameter map). */
public class SoleMapParam {
  static Database db;

  static String run(boolean command, String sql, Object... args) {
    try {
      if (command) db.begin();
      try (ResultSet rs = command ? db.command("sql", sql, args) : db.query("sql", sql, args)) {
        List<String> rows = new ArrayList<>();
        while (rs.hasNext()) { Result r = rs.next(); rows.add(r.toJSON().toString()); }
        if (command) db.commit();
        return rows.toString();
      }
    } catch (Throwable t) { if (db.isTransactionActive()) db.rollback(); return "EXC " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0]; }
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.command("sql", "CREATE PROPERTY T.id INTEGER");
    db.transaction(() -> db.command("sql", "INSERT INTO T SET id = 1, m = {'a': 1}").close());
    Map<String, Object> m = Map.of("a", 1);
    System.out.println("1  SELECT ? AS v, one Map argument          -> " + run(false, "SELECT ? AS v", m));
    System.out.println("2  SELECT ?, ? AS v, Map as second argument -> " + run(false, "SELECT ? AS x, ? AS v", 5, m));
    System.out.println("3  SELECT :p AS v, same Map as named param  -> " + run(false, "SELECT :p AS v", Map.of("p", m)));
    System.out.println("4  SELECT FROM T WHERE m = ?, one Map arg   -> " + run(false, "SELECT id FROM T WHERE m = ?", m));
    System.out.println("5  SELECT FROM T WHERE m = ?, with id first -> " + run(false, "SELECT id FROM T WHERE id = ? AND m = ?", 1, m));
    System.out.println("6  SELECT ? AS v, Map {\"0\": \"x\"}            -> " + run(false, "SELECT ? AS v", Map.of("0", "x")));
    System.out.println("7  INSERT ... SET m = ?, one Map argument   -> " + run(true, "INSERT INTO T SET id = 2, m = ?", m));
    System.out.println("8  rows stored by 7 (id 2)                  -> " + run(false, "SELECT id, m FROM T WHERE id = 2"));
    System.out.println("9  UPDATE T SET m = ? WHERE id = 1          -> " + run(true, "UPDATE T SET m = ? WHERE id = 1", Map.of("b", 2)));
    System.out.println("10 rows stored by 9 (id 1)                  -> " + run(false, "SELECT id, m FROM T WHERE id = 1"));
    db.close();
  }
}
