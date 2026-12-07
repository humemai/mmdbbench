import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Map;

public class SqlNotEqualNull {
  static String ids(Database db, String sql, Object... params) {
    StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.query("sql", sql, params)) {
      while (rs.hasNext()) sb.append(rs.next().<Object>getProperty("id")).append(' ');
    }
    return sb.toString().trim();
  }

  public static void main(String[] args) throws Exception {
    System.out.println("ArcadeDB " + Constants.getRawVersion() + " (" + Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
    try (DatabaseFactory f = new DatabaseFactory(args[0] + "/sqlne")) {
      Database db = f.create();
      db.getSchema().createDocumentType("T");
      db.transaction(() -> {
        db.command("sql", "INSERT INTO T SET id = 1, age = 30");
        db.command("sql", "INSERT INTO T SET id = 2, age = 25");
        db.command("sql", "INSERT INTO T SET id = 3, age = null");
        db.command("sql", "INSERT INTO T SET id = 4");
      });
      System.out.println("WHERE age <> 30            -> id " + ids(db, "SELECT FROM T WHERE age <> 30 ORDER BY id"));
      System.out.println("WHERE age <> :p (p = 30)   -> id " + ids(db, "SELECT FROM T WHERE age <> :p ORDER BY id", Map.of("p", 30)));
      System.out.println("WHERE NOT (age > 26)       -> id " + ids(db, "SELECT FROM T WHERE NOT (age > 26) ORDER BY id"));
      System.out.println("WHERE age NOT IN [25]      -> id " + ids(db, "SELECT FROM T WHERE age NOT IN [25] ORDER BY id"));
      System.out.println("WHERE NOT (age = 30)       -> id " + ids(db, "SELECT FROM T WHERE NOT (age = 30) ORDER BY id"));
      db.close();
    }
  }
}
