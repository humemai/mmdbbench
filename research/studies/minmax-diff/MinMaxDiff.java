import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Differential for PR #8831 (#8812): a min/max over an index range must equal the min/max of the rows the same WHERE
 * returns. Each case runs the aggregate (A) and the plain fetch with the same WHERE (B, reduced on the client), in SQL and
 * openCypher, over the shapes the rewrite has to get right: polymorphic types, a property with a plain and a
 * case-insensitive index, a case-insensitive index alone, a hash index, NULL_STRATEGY INDEX, unique, double, fractional
 * and wrong-typed bounds, empty and repeated ranges, reversed comparisons, inline properties, parameters reused across
 * values (plan cache), deleted records, and uncommitted inserts, deletes and updates in a transaction.
 *
 *   java MinMaxDiff <dbDir>
 */
public class MinMaxDiff {
  static Database db;
  static int cases = 0, diffs = 0, nullRows = 0;

  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    for (String ddl : new String[] { "CREATE VERTEX TYPE P", "CREATE VERTEX TYPE Q EXTENDS P", "CREATE PROPERTY P.a LONG", "CREATE PROPERTY P.u LONG",
        "CREATE PROPERTY P.d DOUBLE", "CREATE PROPERTY P.s STRING", "CREATE PROPERTY P.c STRING", "CREATE PROPERTY P.h LONG",
        "CREATE PROPERTY P.n LONG", "CREATE PROPERTY P.g LONG", "CREATE INDEX ON P (a) NOTUNIQUE", "CREATE INDEX ON P (u) UNIQUE",
        "CREATE INDEX ON P (d) NOTUNIQUE", "CREATE INDEX ON P (s) NOTUNIQUE", "CREATE INDEX ON P (s COLLATE ci) NOTUNIQUE",
        "CREATE INDEX ON P (c COLLATE ci) NOTUNIQUE", "CREATE INDEX ON P (h) NOTUNIQUE_HASH",
        "CREATE INDEX ON P (n) NOTUNIQUE NULL_STRATEGY INDEX" })
      try {
        db.command("sql", ddl);
      } catch (Exception e) {
        System.out.println("RESULT DDL failed: " + ddl + " : " + e.getMessage());
      }
    final StringBuilder idx = new StringBuilder();
    for (var i : db.getSchema().getType("P").getAllIndexes(true))
      idx.append(i.getName()).append(' ');
    System.out.println("RESULT indexes on P: " + idx);

    final Random r = new Random(8831);
    db.begin();
    for (int i = 0; i < 20_000; i++) {
      final boolean q = i >= 18_000;
      final MutableVertex v = db.newVertex(q ? "Q" : "P");
      if (r.nextInt(20) != 0)
        v.set("a", q ? (long) (-5000 + r.nextInt(4000)) : (long) r.nextInt(100_000));
      v.set("u", (long) i * 3, "d", (r.nextDouble() - 0.5) * 100, "s", str(r), "c", str(r), "h", (long) r.nextInt(1_000_000), "g", (long) r.nextInt(2));
      if (r.nextInt(10) != 0)
        v.set("n", (long) r.nextInt(100));
      v.save();
      if (i % 5000 == 4999) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.transaction(() -> db.command("sql", "DELETE FROM P WHERE a > 99900"));

    final String[] ranges = { "a > 500", "a >= 500", "a < 500", "a <= 500", "a BETWEEN 10 AND 20", "a > 99999999", "a > 5.5", "a < 5.5",
        "a > '7'", "a > 500 AND a < 400", "a > 500 AND a > 700", "a >= 777 AND a <= 777", "a > -10000", "a < -2000", "a > 99800",
        "u > 100", "u < 100", "d > 0", "d < 0.5", "s > 'b'", "s < 'B'", "s >= 'a5'", "s > 'Z'", "c > 'b'", "c < 'B'", "h > 100000",
        "n < 50", "n <= 0", "n > 50", "a > null", "a < null", "n < null", "a > 500 AND g = 1", "a > 500 OR a < 10" };
    for (String w : ranges)
      for (String fn : new String[] { "min", "max" })
        for (String from : new String[] { "P", "Q" }) {
          final String p = w.split(" ")[0];
          sql(fn + "(" + p + ")", from, w, p, null);
          cypher(fn, from, w, p, null, "");
        }
    // aliases and spellings
    sql("min(a) AS m", "P", "a > 500", "a", null);
    sql("MIN(a)", "P", "a > 500", "a", null);
    sql("max(a) AS a", "P", "a < 500", "a", null);
    // reversed comparisons, inline properties (Cypher)
    cypher("min", "P", "500 < a", "a", null, "");
    cypher("max", "P", "500 >= a", "a", null, "");
    cypher("min", "P", "a > 500", "a", null, " {g: 1}");
    cypher("max", "P", "a < 500", "a", null, " {g: 1}");
    // the ordered fetch the SQL rewrite delegates to: first row of ORDER BY ... LIMIT 1 vs the reduced rows
    for (String w : new String[] { "n < 50", "n <= 0", "n > 50", "a < 500", "a > 500", "s > 'b'", "s < 'B'" })
      for (String dir : new String[] { "ASC", "DESC" }) {
        final String p = w.split(" ")[0];
        report("sql", "SELECT " + p + " AS v FROM P WHERE " + w + " ORDER BY " + p + " " + dir + " LIMIT 1", null,
            run("sql", "SELECT " + p + " AS v FROM P WHERE " + w + " ORDER BY " + p + " " + dir + " LIMIT 1", null, null),
            reduce(run("sql", "SELECT " + p + " AS v FROM P WHERE " + w, null, null), dir.equals("DESC")));
      }
    // parameters, the same statement text across values (plan cache)
    for (Object x : new Object[] { 500L, 99999999L, "7", 5.5, 500L, -10000L, 500L }) {
      sql("min(a)", "P", "a > ?", "a", x);
      sql("max(a)", "P", "a < :x", "a", x);
      cypher("min", "P", "a > $x", "a", x, "");
      cypher("max", "P", "a < $x", "a", x, "");
    }
    // uncommitted changes in a transaction
    db.begin();
    db.newVertex("P").set("a", -500L).save();
    String[] inTx = { "a > -1000", "a < 0" };
    for (String w : inTx)
      for (String fn : new String[] { "min", "max" }) {
        sql(fn + "(a)", "P", w, "a", null);
        cypher(fn, "P", w, "a", null, "");
      }
    try (ResultSet rs = db.query("sql", "SELECT FROM P WHERE a < 50000 ORDER BY a DESC LIMIT 1")) {
      rs.next().getRecord().get().delete();
    }
    try (ResultSet rs = db.query("sql", "SELECT FROM P WHERE a > 1000 ORDER BY a ASC LIMIT 1")) {
      rs.next().getRecord().get().asVertex().modify().set("a", 2_000_000L).save();
    }
    for (String w : new String[] { "a < 50000", "a > 1000", "a >= 1000000" })
      for (String fn : new String[] { "min", "max" }) {
        sql(fn + "(a)", "P", w, "a", null);
        cypher(fn, "P", w, "a", null, "");
      }
    db.rollback();
    System.out.printf("%nRESULT %d cases, %d differ%n", cases, diffs);
    db.close();
  }

  static String str(Random r) {
    return "" + "aAbBcCzZ".charAt(r.nextInt(8)) + r.nextInt(100);
  }

  static void sql(String agg, String from, String where, String prop, Object param) {
    final String a = "SELECT " + agg + " FROM " + from + " WHERE " + where;
    final String b = "SELECT " + prop + " AS v FROM " + from + " WHERE " + where;
    final boolean max = agg.toLowerCase(Locale.ROOT).startsWith("max");
    report("sql", a, param, run("sql", a, param, null), reduce(run("sql", b, param, null), max));
  }

  static void cypher(String fn, String label, String where, String prop, Object param, String inline) {
    final String w = where.replaceAll("(^|[ (])(a|u|d|s|c|h|n|g)( |$)", "$1n.$2$3");
    final String a = "MATCH (n:" + label + inline + ") WHERE " + w + " RETURN " + fn + "(n." + prop + ") AS m";
    final String b = "MATCH (n:" + label + inline + ") WHERE " + w + " RETURN n." + prop + " AS v";
    report("cypher", a, param, run("opencypher", a, param, "x"), reduce(run("opencypher", b, param, "x"), fn.equals("max")));
  }

  /** Rows as [property=value(Class)], plus the plan's index step. */
  static Object[] run(String lang, String q, Object param, String paramName) {
    final List<Map<String, Object>> rows = new ArrayList<>();
    String plan = "";
    try (ResultSet rs = param == null ? db.query(lang, q) :
        paramName != null ? db.query(lang, q, Map.of(paramName, param)) :
            q.contains(":x") ? db.query(lang, q, Map.of("x", param)) : db.query(lang, q, param)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        final Map<String, Object> row = new LinkedHashMap<>();
        for (String p : r.getPropertyNames())
          row.put(p, r.getProperty(p));
        rows.add(row);
      }
      plan = rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("");
    } catch (Exception e) {
      return new Object[] { null, "ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0] };
    }
    final String step = plan.contains("FIRST ROW VALUE") ? "rewrite" : plan.contains("FROM INDEX") ? "indexMinMax" : "-";
    return new Object[] { rows, step };
  }

  @SuppressWarnings("unchecked")
  static Object reduce(Object[] res, boolean max) {
    if (res[0] == null)
      return res[1];
    Comparable<Object> best = null;
    for (Map<String, Object> row : (List<Map<String, Object>>) res[0]) {
      final Object v = row.get("v");
      if (v == null) {
        nullRows++;
        continue;
      }
      if (best == null || (max ? ((Comparable<Object>) v).compareTo(best) > 0 : ((Comparable<Object>) v).compareTo(best) < 0))
        best = (Comparable<Object>) v;
    }
    return best;
  }

  @SuppressWarnings("unchecked")
  static void report(String lang, String q, Object param, Object[] a, Object expected) {
    cases++;
    final String shown = q + (param == null ? "" : "  [" + param + " " + param.getClass().getSimpleName() + "]");
    if (a[0] == null) {
      nullRows = 0;
      System.out.printf("RESULT %-6s %-5s %-11s %s -> %s; rows give %s%n", lang, "ERR", "-", shown, a[1], expected);
      return;
    }
    final List<Map<String, Object>> rows = (List<Map<String, Object>>) a[0];
    final String nulls = nullRows > 0 ? " (+" + nullRows + " null rows)" : "";
    nullRows = 0;
    String got;
    Object value = null;
    if (rows.size() != 1)
      got = rows.size() + " rows " + rows;
    else {
      final Map.Entry<String, Object> e = rows.getFirst().entrySet().iterator().next();
      value = e.getValue();
      got = e.getKey() + "=" + value + (value == null ? "" : "(" + value.getClass().getSimpleName() + ")");
    }
    final boolean ok = rows.size() == 1 && Objects.equals(value, expected);
    if (!ok)
      diffs++;
    System.out.printf("RESULT %-6s %-5s %-11s %s -> %s; rows give %s%s%n", lang, ok ? "ok" : "DIFF", a[1], shown, got, expected, nulls);
  }
}
