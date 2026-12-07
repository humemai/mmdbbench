// Verification of ArcadeData/arcadedb#10684 (fixed by #10806): SQL reads `out` / `in` on an edge as the edge's endpoints.
// Runs the issue's own statements (plus the cases of the fix's contract) against the engine library on the classpath; one CHECK line per expectation, exit 1 on any FAIL.
// Untimed, deterministic. Usage: java Verify10684 DBDIR
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.ArrayList;
import java.util.List;

public class Verify10684 {
  static int fails = 0;
  static Database db;

  static void check(String what, boolean ok, Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok) fails++;
  }

  /** the first column of every row as a string ("null" for null); column named by the query text of the projection. */
  static List<String> col(String q, String name) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        final Object v = r.getProperty(name);
        out.add(String.valueOf(v));
      }
    }
    return out;
  }

  static long n(String q) {
    try (ResultSet rs = db.query("sql", q)) {
      long c = 0;
      while (rs.hasNext()) { rs.next(); c++; }
      return c;
    }
  }

  public static void main(String[] a) {
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists()) f.open().drop();
      db = f.create();
      db.command("sql", "CREATE VERTEX TYPE A");
      db.command("sql", "CREATE VERTEX TYPE B");
      db.command("sql", "CREATE EDGE TYPE E");
      db.command("sql", "CREATE EDGE TYPE E2");
      db.transaction(() -> {
        db.command("sql", "INSERT INTO A SET id = 1");
        db.command("sql", "INSERT INTO B SET name = 'x'");
        db.command("sql", "CREATE EDGE E FROM (SELECT FROM A) TO (SELECT FROM B) SET qty = 7");
        // an edge that carries its own property named out: it must keep winning
        db.command("sql", "CREATE EDGE E2 FROM (SELECT FROM A) TO (SELECT FROM B) SET out = 'mine'");
      });
      final String ridA = col("SELECT @rid AS r FROM A", "r").get(0), ridB = col("SELECT @rid AS r FROM B", "r").get(0);
      System.out.println("INFO A=" + ridA + " B=" + ridB);

      // the issue's table
      check("SELECT out.id FROM E -> 1", col("SELECT out.id FROM E", "out.id").equals(List.of("1")), col("SELECT out.id FROM E", "out.id"));
      check("SELECT in.name FROM E -> x", col("SELECT in.name FROM E", "in.name").equals(List.of("x")), col("SELECT in.name FROM E", "in.name"));
      check("SELECT out FROM E -> the RID of A", col("SELECT out FROM E", "out").equals(List.of(ridA)), col("SELECT out FROM E", "out"));
      check("SELECT in FROM E -> the RID of B", col("SELECT in FROM E", "in").equals(List.of(ridB)), col("SELECT in FROM E", "in"));
      check("SELECT @out.id FROM E -> 1 (unchanged)", col("SELECT @out.id FROM E", "@out.id").equals(List.of("1")), col("SELECT @out.id FROM E", "@out.id"));
      check("SELECT outV().id FROM E -> 1 (unchanged)", col("SELECT outV().id FROM E", "outV().id").equals(List.of("1")), col("SELECT outV().id FROM E", "outV().id"));
      // filters, ordering, grouping
      check("WHERE out.id = 1 AND in.name = 'x' matches the edge", n("SELECT FROM E WHERE out.id = 1 AND in.name = 'x'") == 1, n("SELECT FROM E WHERE out.id = 1 AND in.name = 'x'"));
      check("WHERE out = " + ridA + " matches the edge", n("SELECT FROM E WHERE out = " + ridA) == 1, n("SELECT FROM E WHERE out = " + ridA));
      check("WHERE out IS NULL matches no edge", n("SELECT FROM E WHERE out IS NULL") == 0, n("SELECT FROM E WHERE out IS NULL"));
      check("ORDER BY out runs and keeps the edge", n("SELECT FROM E ORDER BY out") == 1, n("SELECT FROM E ORDER BY out"));
      check("GROUP BY in.name groups on x", col("SELECT in.name AS g, count(*) AS c FROM E GROUP BY in.name", "g").equals(List.of("x")), col("SELECT in.name AS g, count(*) AS c FROM E GROUP BY in.name", "g"));
      check("through a traversal: SELECT expand(outE()).in.name FROM A", col("SELECT outE('E').in.name AS n FROM A", "n").toString().contains("x"), col("SELECT outE('E').in.name AS n FROM A", "n"));
      // precedence: a record property named out wins
      check("an edge property named out wins (E2: 'mine')", col("SELECT out FROM E2", "out").equals(List.of("mine")), col("SELECT out FROM E2", "out"));
      // vertices are unchanged: no property named out / in, still null
      check("SELECT out FROM A stays null (a vertex)", col("SELECT out FROM A", "out").equals(List.of("null")), col("SELECT out FROM A", "out"));
      db.close();
    }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    System.exit(fails == 0 ? 0 : 1);
  }
}
