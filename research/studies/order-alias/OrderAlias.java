import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Which SQL spellings of "the k smallest a" read the index on a in order? V(a LONG MANDATORY NOTNULL, b LONG), NOTUNIQUE
 * index on a, N vertices. Prints, per spelling, whether the plan fetches from the index, the p50 over 15 runs after 5,
 * and the returned values.
 *
 *   java OrderAlias <dbDir> <n>
 */
public class OrderAlias {
  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    for (String ddl : new String[] { "CREATE VERTEX TYPE V", "CREATE PROPERTY V.a LONG (mandatory true, notnull true)", "CREATE PROPERTY V.b LONG",
        "CREATE INDEX ON V (a) " + System.getProperty("kind", "NOTUNIQUE") })
      db.command("sql", ddl);
    final Random rnd = new Random(29);
    db.begin();
    for (int i = 0; i < n; i++) {
      db.newVertex("V").set("a", Boolean.getBoolean("distinctA") ? (long) i * 7 % n : (long) rnd.nextInt(1_000_000), "b", (long) rnd.nextInt(1000)).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final String[] qs = { "SELECT FROM V ORDER BY a ASC LIMIT 5", "SELECT a FROM V ORDER BY a ASC LIMIT 5", "SELECT a AS c FROM V ORDER BY a ASC LIMIT 5",
        "SELECT a AS c FROM V ORDER BY c ASC LIMIT 5", "SELECT a, b FROM V ORDER BY a ASC LIMIT 5", "SELECT b FROM V ORDER BY a ASC LIMIT 5",
        "SELECT a FROM V ORDER BY a DESC LIMIT 5", "SELECT a AS c FROM V ORDER BY a DESC LIMIT 5", "SELECT @rid, a FROM V ORDER BY a ASC LIMIT 5",
        "SELECT a FROM V WHERE b > 500 ORDER BY a ASC LIMIT 5", "SELECT a FROM V ORDER BY a ASC SKIP 10 LIMIT 5" };
    final String[] cy = { "MATCH (v:V) RETURN v.a AS c ORDER BY v.a ASC LIMIT 5", "MATCH (v:V) RETURN v.b AS b ORDER BY v.a ASC LIMIT 5",
        "MATCH (v:V) RETURN v.a AS c ORDER BY c ASC LIMIT 5" };
    // -Drange=true: the same spellings with a range on the sort key itself (half the rows match)
    final String[] rq = { "SELECT a FROM V WHERE a > 500000 ORDER BY a ASC LIMIT 5", "SELECT a AS c FROM V WHERE a > 500000 ORDER BY a ASC LIMIT 5",
        "SELECT a AS c FROM V WHERE a > 500000 ORDER BY c ASC LIMIT 5", "SELECT FROM V WHERE a > 500000 ORDER BY a ASC LIMIT 5",
        "SELECT b FROM V WHERE a > 500000 ORDER BY a ASC LIMIT 5", "SELECT a, b FROM V WHERE a > 500000 ORDER BY a ASC LIMIT 5",
        "SELECT a FROM V WHERE a < 500000 ORDER BY a DESC LIMIT 5", "SELECT a AS c FROM V WHERE a < 500000 ORDER BY a DESC LIMIT 5",
        "SELECT a FROM V WHERE a BETWEEN 200000 AND 800000 ORDER BY a ASC LIMIT 5",
        "SELECT a AS c FROM V WHERE a BETWEEN 200000 AND 800000 ORDER BY a ASC LIMIT 5" };
    final String[] rcy = { "MATCH (v:V) WHERE v.a > 500000 RETURN v.a AS c ORDER BY v.a ASC LIMIT 5",
        "MATCH (v:V) WHERE v.a > 500000 RETURN v.b AS b ORDER BY v.a ASC LIMIT 5" };
    final boolean range = Boolean.getBoolean("range");
    final List<String> all = new ArrayList<>(Arrays.asList(range ? rq : qs));
    for (String c : range ? rcy : cy)
      all.add("CYPHER " + c);
    for (String q0 : all) {
      final boolean cypher = q0.startsWith("CYPHER ");
      final String q = cypher ? q0.substring(7) : q0, lang = cypher ? "opencypher" : "sql";
      String plan;
      try (ResultSet rs = db.query(lang, "EXPLAIN " + q)) {
        final Result r = rs.next();
        final Object po = r.getProperty("executionPlanAsString") != null ? r.getProperty("executionPlanAsString") : r.toJSON().toString();
        final String p = po.toString();
        plan = p.contains("FETCH FROM INDEX") || p.toUpperCase().contains("INDEX") ? "index" : "SCAN";
        if (p.contains("ORDER BY") || p.contains("OrderBy") || p.contains("Sort") || p.contains("TopK"))
          plan += "+sort";
      }
      final double[] ms = new double[15];
      List<Object> vals = null;
      for (int i = 0; i < 20; i++) {
        final long t0 = System.nanoTime();
        final List<Object> v = new ArrayList<>();
        try (ResultSet rs = db.query(lang, q)) {
          while (rs.hasNext()) {
            final Result r = rs.next();
            v.add(r.hasProperty("a") ? r.getProperty("a") : r.hasProperty("c") ? r.getProperty("c") : r.getProperty("b"));
          }
        }
        if (i >= 5)
          ms[i - 5] = (System.nanoTime() - t0) / 1e6;
        vals = v;
      }
      Arrays.sort(ms);
      System.out.printf("%nRESULT %-62s %-11s p50 %9.3f ms  %s%n", q0, plan, ms[7], vals);
    }
    db.close();
  }
}
