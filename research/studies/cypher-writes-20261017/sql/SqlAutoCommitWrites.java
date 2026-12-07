// REMOVE WHEN: the Cypher write candidates of 2026-10-17 are filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.util.*;

/** SqlAutoCommitWrites DIR: failing SQL write statements with and without a transaction; prints the rows afterwards. */
public class SqlAutoCommitWrites {
  static String rows(Database db) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "SELECT k, i FROM T ORDER BY k")) { while (rs.hasNext()) { var r = rs.next(); out.add("{k=" + r.getProperty("k") + ", i=" + r.getProperty("i") + "}"); } }
    return out.toString();
  }
  public static void main(String[] a) throws Exception {
    final String[][] cases = {
        { "update-then-error", "INSERT INTO T SET k = 0; INSERT INTO T SET k = 1", "UPDATE T SET i = 10 / (k - 1)" },
        { "delete-then-error", "INSERT INTO T SET k = 0; INSERT INTO T SET k = 1", "DELETE FROM T WHERE 10 / (1 - k) > 0" },
    };
    for (String[] c : cases) for (boolean tx : new boolean[] { true, false }) {
      final DatabaseFactory f = new DatabaseFactory(new File(a[0], c[0] + tx).getPath());
      if (f.exists()) f.open().drop();
      final Database db = f.create();
      db.getSchema().createDocumentType("T");
      db.transaction(() -> { for (String s : c[1].split("; ")) db.command("sql", s); });
      String outcome = "ok";
      try {
        if (tx) db.transaction(() -> db.command("sql", c[2]).close()); else db.command("sql", c[2]).close();
      } catch (Exception e) { outcome = "error " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
      System.out.println("RESULT " + c[0] + " | " + (tx ? "in a transaction" : "no transaction") + " | " + c[2] + " | " + outcome + " | rows " + rows(db));
      db.drop();
    }
    System.exit(0);
  }
}
