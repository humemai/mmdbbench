// Verification of ArcadeData/arcadedb#10683 (fixed by #10716): openCypher CREATE and MERGE with a dynamic label give the node that label.
// Runs the statements of the issue against an engine library on the classpath; prints one CHECK line per expectation and exits 1 on any FAIL.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.Map;

public class Verify10683 {
  static int fails = 0;

  static void check(String what, boolean ok, Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok) fails++;
  }

  static long count(Database db, String q) {
    try (ResultSet rs = db.query("opencypher", q)) {
      return ((Number) rs.next().getProperty("c")).longValue();
    }
  }

  public static void main(String[] a) {
    final String path = a[0];
    try (DatabaseFactory f = new DatabaseFactory(path)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        db.transaction(() -> db.command("opencypher", "CREATE (n:$($label) {name: 'a'})", Map.of("label", "Person")));
        check("CREATE (n:$($label)) makes a Person", count(db, "MATCH (n:Person) RETURN count(n) AS c") == 1, count(db, "MATCH (n:Person) RETURN count(n) AS c"));
        db.transaction(() -> db.command("opencypher", "MERGE (n:$($label) {name: 'b'})", Map.of("label", "Person")));
        db.transaction(() -> db.command("opencypher", "MERGE (n:$($label) {name: 'b'})", Map.of("label", "Person")));
        check("MERGE (n:$($label) {...}) twice makes one node with the label", count(db, "MATCH (n:Person {name: 'b'}) RETURN count(n) AS c") == 1, count(db, "MATCH (n:Person {name: 'b'}) RETURN count(n) AS c"));
        long unlabeled = db.getSchema().existsType("~NO_LABEL~") ? db.countType("~NO_LABEL~", true) : 0;
        check("no node ends up in the unlabeled type", unlabeled == 0, unlabeled);
        check("all nodes counted", count(db, "MATCH (n) RETURN count(n) AS c") == 2, count(db, "MATCH (n) RETURN count(n) AS c"));
      }
    }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version"));
    System.exit(fails == 0 ? 0 : 1);
  }
}
