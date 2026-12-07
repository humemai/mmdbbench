import com.arcadedb.database.*;

public class ConstraintOverViolatingRecords {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      // openCypher existence constraints over a node that lacks the property
      for (String kind : new String[] { "IS NOT NULL", "IS NODE KEY" }) {
        final String label = kind.equals("IS NOT NULL") ? "P" : "Q";
        db.transaction(() -> db.command("opencypher", "CREATE (:" + label + " {id: 1, name: 'a'}), (:" + label + " {id: 2})"));
        run(db, "opencypher", "CREATE CONSTRAINT FOR (n:" + label + ") REQUIRE n.name " + kind);
        run(db, "opencypher", "MATCH (n:" + label + " {id: 2}) SET n.note = 'x'");
      }
      // SQL ALTER PROPERTY value constraints over a record that violates them
      final String[][] cases = { { "INTEGER", "5", "MIN 10" }, { "INTEGER", "25", "MAX 20" }, { "STRING", "'ABC'", "REGEXP '[a-z]+'" } };
      int i = 0;
      for (String[] c : cases) {
        final String t = "T" + (i++);
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".v " + c[0]);
        db.transaction(() -> db.command("sql", "INSERT INTO " + t + " SET id = 1, v = " + c[1]).close());
        run(db, "sql", "ALTER PROPERTY " + t + ".v " + c[2]);
        run(db, "sql", "UPDATE " + t + " SET note = 'x' WHERE id = 1");
      }
      // SQL CREATE PROPERTY with NOTNULL over a record that holds a null
      db.command("sql", "CREATE DOCUMENT TYPE N");
      db.transaction(() -> db.command("sql", "INSERT INTO N SET id = 1, v = null").close());
      run(db, "sql", "CREATE PROPERTY N.v INTEGER (notnull true)");
      run(db, "sql", "UPDATE N SET note = 'x' WHERE id = 1");
      // for comparison: the existence constraint through SQL ALTER PROPERTY
      db.command("sql", "CREATE DOCUMENT TYPE M");
      db.command("sql", "CREATE PROPERTY M.name STRING");
      db.transaction(() -> db.command("sql", "INSERT INTO M SET id = 1").close());
      run(db, "sql", "ALTER PROPERTY M.name MANDATORY true");
    }
  }

  static void run(Database db, String lang, String cmd) {
    try {
      db.transaction(() -> db.command(lang, cmd).close());
      System.out.println(cmd + " -> accepted");
    } catch (Exception e) {
      Throwable r = e;
      while (r.getCause() != null && r.getCause() != r)
        r = r.getCause();
      System.out.println(cmd + " -> refused: " + r.getMessage());
    }
  }
}
