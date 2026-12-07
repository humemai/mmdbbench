import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.io.File;
import java.util.*;

/** A list carried as a grouping key through WITH: per-row cost grows with the list's length. args: <dir> */
public class ListGroupingKey {
  static final String LIST = "MATCH (a:A) WITH collect(a) AS r1 MATCH (b:A) WITH r1, collect(DISTINCT b) AS r2 RETURN size(r1) AS s1, size(r2) AS s2";
  static final String SCALAR = "MATCH (a:A) WITH count(a) AS c1 MATCH (b:A) WITH c1, collect(DISTINCT b) AS r2 RETURN c1 AS s1, size(r2) AS s2";
  static final String NONE = "MATCH (a:A) WITH collect(a) AS r1 MATCH (b:A) WITH collect(DISTINCT b) AS r2 RETURN size(r2) AS s2";
  static String run(Database db, String q) {
    try (ResultSet rs = db.query("opencypher", q)) { Result r = rs.next(); return r.toJSON().toString(); }
  }
  static double p50(Database db, String q, int reps) {
    double[] t = new double[reps];
    for (int i = 0; i < reps; i++) { long s = System.nanoTime(); run(db, q); t[i] = (System.nanoTime() - s) / 1e6; }
    Arrays.sort(t); return t[reps / 2];
  }
  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    for (int n : new int[] { 1000, 2000, 4000, 8000 }) {
      final File dir = new File(a[0], "db" + n);
      final Database db = new DatabaseFactory(dir.getPath()).create();
      db.command("sql", "CREATE VERTEX TYPE A");
      db.transaction(() -> { for (int i = 0; i < n; i++) db.newVertex("A").set("i", i).save(); });
      for (String[] q : new String[][] { { "list", LIST }, { "scalar", SCALAR }, { "none", NONE } }) {
        for (int w = 0; w < 3; w++) run(db, q[1]);
        System.out.printf("RESULT n=%d %-6s p50 %10.2f ms  answer %s%n", n, q[0], p50(db, q[1], 5), run(db, q[1]));
      }
      db.drop();
    }
  }
}
