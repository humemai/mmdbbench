import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

public class CreatePropertyOverExistingRecords {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      // 1. existence constraints: five records, the fifth without v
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
      } catch (Exception e) {
        System.out.println("ALTER PROPERTY A.v MANDATORY true -> refused: " + e.getMessage());
      }
      db.command("sql", "CREATE PROPERTY C.v INTEGER (mandatory true, notnull true)");
      db.command("sql", "CREATE INDEX ON C (v) NOTUNIQUE");
      System.out.println("CREATE PROPERTY C.v INTEGER (mandatory true, notnull true) -> accepted");
      System.out.println("SELECT count(*) FROM C           -> " + db.query("sql", "SELECT count(*) AS c FROM C").next().getProperty("c"));
      System.out.println("SELECT id FROM C ORDER BY v      -> " + ids(db, "SELECT id FROM C ORDER BY v"));
      System.out.println("SELECT id FROM C ORDER BY v DESC -> " + ids(db, "SELECT id FROM C ORDER BY v DESC"));

      // 2. values of another type already in the property
      final String[][] cases = { { "INTEGER", "'abc'" }, { "INTEGER", "true" }, { "DATETIME", "'not a date'" } };
      int i = 0;
      for (String[] c : cases) {
        final String t = "T" + (i++);
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.transaction(() -> db.command("sql", "INSERT INTO " + t + " SET v = " + c[1]).close());
        db.command("sql", "CREATE PROPERTY " + t + ".v " + c[0]);
        final Object v = db.query("sql", "SELECT v FROM " + t).next().getProperty("v");
        final Object scan = db.query("sql", "SELECT count(*) AS c FROM " + t + " WHERE v = " + c[1]).next().getProperty("c");
        String idx;
        try {
          db.command("sql", "CREATE INDEX ON " + t + " (v) NOTUNIQUE");
          idx = "WHERE v = " + c[1] + " finds " + scan + " row(s) without an index; CREATE INDEX accepted, then the same WHERE finds "
              + db.query("sql", "SELECT count(*) AS c FROM " + t + " WHERE v = " + c[1]).next().getProperty("c");
        } catch (Exception e) {
          idx = "WHERE v = " + c[1] + " finds " + scan + " row(s) without an index; CREATE INDEX refused: " + e.getClass().getSimpleName();
        }
        System.out.println("v = " + c[1] + ", then CREATE PROPERTY " + t + ".v " + c[0] + " -> accepted, v reads " + v.getClass().getSimpleName() + " "
            + v + "; " + idx);
      }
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
