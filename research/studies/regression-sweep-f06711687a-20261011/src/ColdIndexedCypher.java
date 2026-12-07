import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

/**
 * ColdIndexedCypher DBDIR [N=100000]: the first 20 calls of index-answered Cypher queries in a fresh JVM (2026-10-10, minimal repro for the +8 to +12 percent that
 * MinMaxSql showed from fe9fbc3f63 on). V(a LONG, NOTUNIQUE index), N vertices. Per query: 20 calls of the same statement text; the figure is the median of calls 6 to
 * 20 in microseconds (calls 1 to 5 are listed too). One JVM per sample; a build is judged over many JVMs. Run it 16+ times per build and compare the medians.
 */
public class ColdIndexedCypher {
  public static void main(final String[] args) {
    final int n = args.length > 1 ? Integer.parseInt(args[1]) : 100_000;
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", n=" + n);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.a LONG");
    db.command("sql", "CREATE INDEX ON V (a) NOTUNIQUE");
    final Random rnd = new Random(31);
    db.begin();
    for (int i = 0; i < n; i++) {
      db.newVertex("V").set("a", (long) rnd.nextInt(1_000_000)).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final String[][] qs = {
        { "cypher count a = 777", "opencypher", "MATCH (v:V) WHERE v.a = 777 RETURN count(*) AS c" },
        { "cypher max(a)", "opencypher", "MATCH (v:V) RETURN max(v.a) AS c" },
        { "cypher min(a) a > 500000", "opencypher", "MATCH (v:V) WHERE v.a > 500000 RETURN min(v.a) AS c" },
        { "cypher order by limit", "opencypher", "MATCH (v:V) WHERE v.a > 500000 RETURN v.a AS c ORDER BY v.a ASC LIMIT 1" },
        { "sql count a = 777", "sql", "SELECT count(*) AS c FROM V WHERE a = 777" } };
    for (final String[] q : qs) {
      final double[] us = new double[20];
      for (int k = 0; k < 20; k++) {
        final long t0 = System.nanoTime();
        try (ResultSet rs = db.query(q[1], q[2])) {
          rs.next();
        }
        us[k] = (System.nanoTime() - t0) / 1e3;
      }
      final double[] tail = Arrays.copyOfRange(us, 5, 20);
      Arrays.sort(tail);
      System.out.printf("RESULT %-26s calls 6-20 p50 %8.1f us (call 1 %.0f us, call 2 %.0f us, call 5 %.0f us)%n", q[0], tail[7], us[0], us[1], us[4]);
    }
    db.close();
    System.exit(0);
  }
}
