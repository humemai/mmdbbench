import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Arrays;
import java.util.Random;

/**
 * DRAFT, not posted. Index-answered aggregates with a range predicate (SQL min/max, SQL ORDER BY ... LIMIT 1, openCypher min/max),
 * time per call by call window, so a warm-up difference and a lasting per-call cost can be told apart.
 * V(a LONG, NOTUNIQUE index), N vertices, a = Random(31).nextInt(1,000,000). For each query: the plan, the answer checked against the
 * same query on a + 0 (no index), then CALLS calls, median microseconds per call in the windows 1-20, 21-100, 101-1000 and 1001-CALLS.
 *
 *   java -cp "lib/*" RangeAggWarmup.java <dbDir on a real filesystem> [N=1000000] [CALLS=5000] [ONLY=all|query number]
 */
public class RangeAggWarmup {
  static final String[][] QS = { // label, language, query, check query (no index)
      { "sql min(a) where a > 500000", "sql", "SELECT min(a) AS c FROM V WHERE a > 500000", "SELECT min(a + 0) AS c FROM V WHERE a + 0 > 500000" },
      { "sql max(a) where a < 500000", "sql", "SELECT max(a) AS c FROM V WHERE a < 500000", "SELECT max(a + 0) AS c FROM V WHERE a + 0 < 500000" },
      { "sql a where a > 500000 order by a limit 1", "sql", "SELECT a AS c FROM V WHERE a > 500000 ORDER BY a LIMIT 1",
          "SELECT min(a + 0) AS c FROM V WHERE a + 0 > 500000" },
      { "cypher min(v.a) where v.a > 500000", "opencypher", "MATCH (v:V) WHERE v.a > 500000 RETURN min(v.a) AS c",
          "MATCH (v:V) WHERE v.a + 0 > 500000 RETURN min(v.a + 0) AS c" },
      { "cypher max(v.a) where v.a < 500000", "opencypher", "MATCH (v:V) WHERE v.a < 500000 RETURN max(v.a) AS c",
          "MATCH (v:V) WHERE v.a + 0 < 500000 RETURN max(v.a + 0) AS c" },
      { "cypher min(v.a), no predicate", "opencypher", "MATCH (v:V) RETURN min(v.a) AS c", "MATCH (v:V) RETURN min(v.a + 0) AS c" },
      { "control: sql min(a), no predicate", "sql", "SELECT min(a) AS c FROM V", "SELECT min(a + 0) AS c FROM V" } };
  static final int[] WINDOW_END = { 20, 100, 1000, Integer.MAX_VALUE };

  public static void main(final String[] args) {
    final int n = args.length > 1 ? Integer.parseInt(args[1]) : 1_000_000;
    final int calls = args.length > 2 ? Integer.parseInt(args[2]) : 5_000;
    final String only = args.length > 3 ? args[3] : "all";
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", calls=" + calls + ", only=" + only);
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    final Database db = factory.create();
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
    for (int q = 0; q < QS.length; q++) {
      if (!only.equals("all") && !only.equals(String.valueOf(q)))
        continue;
      final String label = QS[q][0], lang = QS[q][1], query = QS[q][2];
      System.out.println("plan " + label + ": " + plan(db, lang, query));
      final Object want = one(db, lang, QS[q][3]);
      final double[] us = new double[calls];
      Object got = null;
      for (int i = 0; i < calls; i++) {
        final long t0 = System.nanoTime();
        got = one(db, lang, query);
        us[i] = (System.nanoTime() - t0) / 1e3;
      }
      final boolean ok = String.valueOf(want).equals(String.valueOf(got));
      final StringBuilder sb = new StringBuilder();
      int from = 0;
      for (final int end : WINDOW_END) {
        final int to = Math.min(end, calls);
        if (to <= from)
          break;
        final double[] w = Arrays.copyOfRange(us, from, to);
        Arrays.sort(w);
        sb.append(String.format(" | calls %d-%d median %.2f us", from + 1, to, w[w.length / 2]));
        from = to;
      }
      System.out.printf("RESULT %-44s answer %s check %s %s%s%n", label, got, want, ok ? "ok" : "DIFFERS", sb);
    }
    db.close();
  }

  static Object one(final Database db, final String lang, final String query) {
    try (final ResultSet rs = db.query(lang, query)) {
      if (!rs.hasNext())
        return null;
      final Result r = rs.next();
      final Object v = r.getProperty("c");
      return v instanceof Number ? ((Number) v).longValue() : v;
    }
  }

  static String plan(final Database db, final String lang, final String query) {
    try (final ResultSet rs = db.query(lang, "EXPLAIN " + query)) {
      final Object p = rs.next().getProperty("executionPlanAsString");
      return String.valueOf(p).replace("\n", " | ").replaceAll("\\s+", " ");
    }
  }
}
