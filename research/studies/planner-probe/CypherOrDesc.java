import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Three openCypher shapes, each against its SQL form and its Cypher workaround, answers checked in Java:
 *
 *   1. ORDER BY an indexed property LIMIT 10 over a whole label. openCypher sorts null last ascending and first
 *      descending, so over a nullable property the null-keyed vertices must be found first (a scan is correct there).
 *      Type D: x nullable, 1% nulls, NOTUNIQUE index. Type E: x NOTNULL, NOTUNIQUE index, no nulls possible.
 *      Type I: D's values, the index created with NULL_STRATEGY INDEX (the null keys are in the index).
 *   2. An OR of equalities on indexed properties: x = v1 OR x = v2 (one index), x = v1 OR s = s1 (two indexes).
 *   3. A filter on an unindexed property (E.grp), so both languages scan: how many cores each scan uses.
 *
 * N vertices per type. Each query: 2 warm-up + 7 timed runs, p50, the answer, and the plan's first operator lines.
 *
 *   java CypherOrDesc <dbDir> <n>
 */
public class CypherOrDesc {
  public static void main(String[] args) {
    final String dir = args[0];
    final int n = Integer.parseInt(args[1]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n + " per type");
    final DatabaseFactory f = new DatabaseFactory(dir);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE D");
    db.command("sql", "CREATE PROPERTY D.id LONG");
    db.command("sql", "CREATE PROPERTY D.x INTEGER");
    db.command("sql", "CREATE VERTEX TYPE I");
    db.command("sql", "CREATE PROPERTY I.id LONG");
    db.command("sql", "CREATE PROPERTY I.x INTEGER");
    db.command("sql", "CREATE VERTEX TYPE E");
    db.command("sql", "CREATE PROPERTY E.id LONG");
    db.command("sql", "CREATE PROPERTY E.x INTEGER (notnull true)");
    db.command("sql", "CREATE PROPERTY E.s STRING (notnull true)");
    db.command("sql", "CREATE PROPERTY E.grp INTEGER");
    final Random rnd = new Random(7);
    final Integer[] dx = new Integer[n];
    final int[] ex = new int[n];
    final String[] es = new String[n];
    final int[] eg = new int[n];
    db.begin();
    for (int i = 0; i < n; i++) {
      dx[i] = rnd.nextInt(100) == 0 ? null : rnd.nextInt(10_000_000);
      ex[i] = rnd.nextInt(10_000_000);
      es[i] = String.format("%08x", rnd.nextInt());
      eg[i] = rnd.nextInt(100);
      final MutableVertex d = db.newVertex("D").set("id", (long) i);
      if (dx[i] != null)
        d.set("x", dx[i]);
      d.save();
      final MutableVertex iv = db.newVertex("I").set("id", (long) i);
      if (dx[i] != null)
        iv.set("x", dx[i]);
      iv.save();
      db.newVertex("E").set("id", (long) i).set("x", ex[i]).set("s", es[i]).set("grp", eg[i]).save();
      if ((i + 1) % 20_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.command("sql", "CREATE INDEX ON D (x) NOTUNIQUE");
    db.command("sql", "CREATE INDEX ON I (x) NOTUNIQUE NULL_STRATEGY INDEX");
    db.command("sql", "CREATE INDEX ON E (x) NOTUNIQUE");
    db.command("sql", "CREATE INDEX ON E (s) NOTUNIQUE");

    final int[] eSorted = ex.clone();
    Arrays.sort(eSorted);
    final int[] dSorted = Arrays.stream(dx).filter(Objects::nonNull).mapToInt(Integer::intValue).sorted().toArray();
    final String dAsc = top(dSorted, true), dDesc = top(dSorted, false), eAsc = top(eSorted, true), eDesc = top(eSorted, false);
    final String nulls10 = "[null, null, null, null, null, null, null, null, null, null]";
    final int v1 = ex[17], v2 = ex[4242];
    final String s1 = es[99];
    final long or1 = Arrays.stream(ex).filter(v -> v == v1 || v == v2).count();
    long or2c = 0;
    for (int i = 0; i < n; i++)
      if (ex[i] == v1 || es[i].equals(s1))
        or2c++;
    final long or2 = or2c;
    final long grp5 = Arrays.stream(eg).filter(v -> v == 5).count();

    final Object[][] qs = {
        // 1. ORDER BY ... LIMIT 10 over a whole label
        { "opencypher", "D (nullable) ORDER BY x ASC LIMIT 10", "MATCH (d:D) RETURN d.x AS x ORDER BY d.x LIMIT 10", dAsc },
        { "opencypher", "D (nullable) ORDER BY x DESC LIMIT 10", "MATCH (d:D) RETURN d.x AS x ORDER BY d.x DESC LIMIT 10", nulls10 },
        { "opencypher", "D WHERE x IS NOT NULL ... ASC LIMIT 10", "MATCH (d:D) WHERE d.x IS NOT NULL RETURN d.x AS x ORDER BY d.x LIMIT 10", dAsc },
        { "opencypher", "D WHERE x IS NOT NULL ... DESC LIMIT 10", "MATCH (d:D) WHERE d.x IS NOT NULL RETURN d.x AS x ORDER BY d.x DESC LIMIT 10", dDesc },
        { "opencypher", "D WHERE x >= 0 ... DESC LIMIT 10", "MATCH (d:D) WHERE d.x >= 0 RETURN d.x AS x ORDER BY d.x DESC LIMIT 10", dDesc },
        { "opencypher", "E (NOTNULL) ORDER BY x ASC LIMIT 10", "MATCH (e:E) RETURN e.x AS x ORDER BY e.x LIMIT 10", eAsc },
        { "opencypher", "E (NOTNULL) ORDER BY x DESC LIMIT 10", "MATCH (e:E) RETURN e.x AS x ORDER BY e.x DESC LIMIT 10", eDesc },
        { "opencypher", "I (NULL_STRATEGY INDEX) ORDER BY x ASC LIMIT 10", "MATCH (i:I) RETURN i.x AS x ORDER BY i.x LIMIT 10", dAsc },
        { "opencypher", "I (NULL_STRATEGY INDEX) ORDER BY x DESC LIMIT 10", "MATCH (i:I) RETURN i.x AS x ORDER BY i.x DESC LIMIT 10", nulls10 },
        { "sql", "SQL I (NULL_STRATEGY INDEX) ORDER BY x ASC LIMIT 10", "SELECT x FROM I ORDER BY x LIMIT 10", nulls10 },
        { "sql", "SQL I (NULL_STRATEGY INDEX) ORDER BY x DESC LIMIT 10", "SELECT x FROM I ORDER BY x DESC LIMIT 10", dDesc },
        { "sql", "SQL D (nullable) ORDER BY x ASC LIMIT 10", "SELECT x FROM D ORDER BY x LIMIT 10", nulls10 },
        { "sql", "SQL D (nullable) ORDER BY x DESC LIMIT 10", "SELECT x FROM D ORDER BY x DESC LIMIT 10", dDesc },
        { "sql", "SQL E (NOTNULL) ORDER BY x ASC LIMIT 10", "SELECT x FROM E ORDER BY x LIMIT 10", eAsc },
        { "sql", "SQL E (NOTNULL) ORDER BY x DESC LIMIT 10", "SELECT x FROM E ORDER BY x DESC LIMIT 10", eDesc },
        // 2. OR of equalities on indexed properties
        { "opencypher", "E x = v1 OR x = v2", "MATCH (e:E) WHERE e.x = " + v1 + " OR e.x = " + v2 + " RETURN count(*) AS n", or1 },
        { "opencypher", "E x = v1 OR x = v2, rows", "MATCH (e:E) WHERE e.x = " + v1 + " OR e.x = " + v2 + " RETURN e.id AS id", or1 + " rows" },
        { "opencypher", "E x = $p OR x = $q", "MATCH (e:E) WHERE e.x = $p OR e.x = $q RETURN count(*) AS n", or1 },
        { "opencypher", "E x IN [v1, v2] (workaround)", "MATCH (e:E) WHERE e.x IN [" + v1 + ", " + v2 + "] RETURN count(*) AS n", or1 },
        { "opencypher", "E x = v1 OR s = s1", "MATCH (e:E) WHERE e.x = " + v1 + " OR e.s = '" + s1 + "' RETURN count(*) AS n", or2 },
        { "opencypher", "E x = v1 OR s = s1, UNION (workaround)", "MATCH (e:E) WHERE e.x = " + v1 + " RETURN e.id AS id UNION MATCH (e:E) WHERE e.s = '"
            + s1 + "' RETURN e.id AS id", or2 + " rows" },
        { "sql", "SQL x = v1 OR x = v2", "SELECT count(*) AS n FROM E WHERE x = " + v1 + " OR x = " + v2, or1 },
        { "sql", "SQL x = v1 OR s = s1", "SELECT count(*) AS n FROM E WHERE x = " + v1 + " OR s = '" + s1 + "'", or2 },
        // 3. control: the same unindexed filter, no index anywhere, both languages
        { "opencypher", "E grp = 5 (no index)", "MATCH (e:E) WHERE e.grp = 5 RETURN count(*) AS n", grp5 },
        { "sql", "SQL E grp = 5 (no index)", "SELECT count(*) AS n FROM E WHERE grp = 5", grp5 },
        { "opencypher", "E grp = 5 (no index), rows", "MATCH (e:E) WHERE e.grp = 5 RETURN e.id AS id", grp5 + " rows" },
        { "sql", "SQL E grp = 5 (no index), rows", "SELECT id FROM E WHERE grp = 5", grp5 + " rows" },
    };
    final Map<String, Object> params = Map.of("p", v1, "q", v2);
    for (Object[] q : qs) {
      final String lang = (String) q[0], label = (String) q[1], text = (String) q[2];
      final String expected = String.valueOf(q[3]);
      final double[] ms = new double[7];
      String answer = "";
      try {
        for (int it = -2; it < 7; it++) {
          final long t0 = System.nanoTime();
          final List<Object> got = new ArrayList<>();
          try (ResultSet rs = text.contains("$p") ? db.query(lang, text, params) : db.query(lang, text)) {
            while (rs.hasNext()) {
              final Result r = rs.next();
              got.add(r.getPropertyNames().size() == 1 ? r.getProperty(r.getPropertyNames().iterator().next()) : r.toMap());
            }
          }
          if (it >= 0)
            ms[it] = (System.nanoTime() - t0) / 1e6;
          answer = label.endsWith("LIMIT 10") ? String.valueOf(got) : expected.endsWith(" rows") ? got.size() + " rows" : String.valueOf(got.get(0));
        }
      } catch (Exception e) {
        answer = "ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
      }
      final double[] sorted = ms.clone();
      Arrays.sort(sorted);
      System.out.printf("%nRESULT %-50s p50 %9.2f ms  %s | %s%n", label, sorted[3], answer.equals(expected) ? "answer ok" : "WRONG " + answer + " expected " + expected,
          plan(db, lang, text));
    }
    db.close();
  }

  static String top(int[] sorted, boolean asc) {
    final List<Integer> l = new ArrayList<>();
    for (int k = 0; k < 10; k++)
      l.add(asc ? sorted[k] : sorted[sorted.length - 1 - k]);
    return l.toString();
  }

  static String plan(Database db, String lang, String text) {
    try (ResultSet rs = text.contains("$p") ? db.query(lang, "EXPLAIN " + text, Map.of("p", 1, "q", 2)) : db.query(lang, "EXPLAIN " + text)) {
      final Result r = rs.next();
      Object p = r.getProperty("executionPlanAsString");
      if (p == null)
        p = r.getProperty("executionPlan");
      final StringBuilder sb = new StringBuilder();
      int k = 0;
      for (String line : String.valueOf(p).split("\n")) {
        final String t = line.trim();
        if (t.startsWith("+ ") || t.startsWith("FETCH") || t.contains("INDEX") || t.contains("ORDER") || t.contains("Scan")
            || t.contains("Seek") || t.contains("Sort") || t.contains("Limit") || t.contains("UNION") || t.contains("Union")) {
          sb.append(t.startsWith("+ ") ? t.substring(2) : t).append(" / ");
          if (++k == 3)
            break;
        }
      }
      return sb.toString().replaceAll("\\s+", " ");
    } catch (Exception e) {
      return "no plan: " + e.getClass().getSimpleName();
    }
  }
}
