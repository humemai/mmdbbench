import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

public class CreatePropertyMandatoryOrderBy {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      // two types with the same five records; the fifth has no v
      for (String t : new String[] { "A", "C" }) {
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.transaction(() -> {
          for (int k = 1; k <= 4; k++)
            db.newDocument(t).set("id", k, "v", k * 10).save();
          db.newDocument(t).set("id", 5).save();
        });
      }
      db.command("sql", "CREATE PROPERTY A.v INTEGER");
      try {
        db.command("sql", "ALTER PROPERTY A.v MANDATORY true");
        System.out.println("ALTER PROPERTY A.v MANDATORY true -> accepted");
      } catch (Exception e) {
        System.out.println("ALTER PROPERTY A.v MANDATORY true -> refused: " + e.getMessage());
      }
      db.command("sql", "CREATE PROPERTY C.v INTEGER (mandatory true, notnull true)");
      System.out.println("CREATE PROPERTY C.v INTEGER (mandatory true, notnull true) -> accepted");
      db.command("sql", "CREATE INDEX ON C (v) NOTUNIQUE");
      System.out.println("SELECT count(*) FROM C           -> " + db.query("sql", "SELECT count(*) AS c FROM C").next().getProperty("c"));
      System.out.println("SELECT id FROM C ORDER BY v      -> " + ids(db, "SELECT id FROM C ORDER BY v"));
      System.out.println("SELECT id FROM C ORDER BY v DESC -> " + ids(db, "SELECT id FROM C ORDER BY v DESC"));
      System.out.println("SELECT id, v FROM C ORDER BY v   -> " + ids(db, "SELECT id, v FROM C ORDER BY v"));
      System.out.println("SELECT id FROM C ORDER BY id     -> " + ids(db, "SELECT id FROM C ORDER BY id"));
    }
  }

  static List<Object> ids(Database db, String sql) {
    final List<Object> l = new ArrayList<>();
    try (ResultSet rs = db.query("sql", sql)) {
      rs.forEachRemaining(r -> l.add(r.getProperty("id")));
    }
    return l;
  }
}
