import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

/**
 * A deterministic differential for the aggregate paths PR #8980 changed (Type.increment widening a long overflow to BigDecimal, an aggregate used only in
 * ORDER BY, the avg() of a widened sum): every numeric property type, three data shapes, and the same aggregate asked in SQL and in openCypher, with and
 * without GROUP BY, with ORDER BY on the aggregate, and over a multi-bucket type that takes the parallel aggregation path.
 *
 *   java AggMatrix <empty directory>
 *
 * One line per query: "<type> <shape> <query label> | <rows, each property as Class:value>". Run the same file on two builds and diff the outputs: only the
 * overflow shapes (and the ORDER BY ones, which the old build did not sort by the aggregate) are expected to differ. Every ORDER BY sum(v) / count(*) query
 * is also checked against a Java oracle (a ORDERCHECK line says "ok" or "WRONG").
 */
public class AggMatrix {
  static final String[] TYPES = { "BYTE", "SHORT", "INTEGER", "LONG", "FLOAT", "DOUBLE", "DECIMAL" };

  public static void main(final String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    for (final String t : TYPES) {
      for (final String shape : new String[] { "plain", "big", "many" }) {
        final String type = "V_" + t + "_" + shape;
        db.command("sql", "CREATE VERTEX TYPE " + type + (shape.equals("many") ? " BUCKETS 4" : ""));
        db.command("sql", "CREATE PROPERTY " + type + ".v " + t);
        db.command("sql", "CREATE PROPERTY " + type + ".g INTEGER");
        db.command("sql", "CREATE PROPERTY " + type + ".w DOUBLE");
        load(db, type, t, shape);
        if (shape.equals("many"))
          db.command("sql", "CREATE INDEX ON " + type + " (v) NOTUNIQUE");
      }
    }
    for (final String t : TYPES)
      for (final String shape : new String[] { "plain", "big", "many" })
        queries(db, t, shape, "V_" + t + "_" + shape);
    db.drop();
  }

  /** The values of one row of a shape, as a Number of the column's type (null for a null). */
  static Object value(final String t, final String shape, final int i) {
    if (shape.equals("plain")) {
      if (i % 7 == 6)
        return null;
      return conv(t, i + 1);
    }
    if (shape.equals("big")) {
      switch (t) {
      case "BYTE":
        return (byte) (i % 2 == 0 ? 100 : -100);
      case "SHORT":
        return (short) (i % 2 == 0 ? 30000 : -30000);
      case "INTEGER":
        return i % 2 == 0 ? 2_000_000_000 : -2_000_000_000;
      case "LONG":
        return i % 3 == 0 ? Long.MAX_VALUE - 1 : i % 3 == 1 ? 5L : 7L;
      case "FLOAT":
        return i % 3 == 0 ? 3.0e38f : i % 3 == 1 ? Float.NaN : 1.5f;
      case "DOUBLE":
        return i % 3 == 0 ? 1.0e308 : i % 3 == 1 ? Double.POSITIVE_INFINITY : 1.5;
      default:
        return new BigDecimal("1e30").add(new BigDecimal(i));
      }
    }
    // many: 60,000 rows over 4 buckets
    if (t.equals("LONG"))
      return Long.MAX_VALUE / 20_000L * (i % 5 == 0 ? 1 : 0) + i;
    return conv(t, (i % 100) + 1);
  }

  static Object conv(final String t, final int n) {
    switch (t) {
    case "BYTE":
      return (byte) n;
    case "SHORT":
      return (short) n;
    case "INTEGER":
      return n;
    case "LONG":
      return (long) n;
    case "FLOAT":
      return (float) n + 0.25f;
    case "DOUBLE":
      return (double) n + 0.25;
    default:
      return new BigDecimal(n).add(new BigDecimal("0.25"));
    }
  }

  static void load(final Database db, final String type, final String t, final String shape) {
    final int n = shape.equals("many") ? 60_000 : 12;
    db.transaction(() -> {
      for (int i = 0; i < n; i++) {
        final com.arcadedb.graph.MutableVertex v = db.newVertex(type);
        final Object val = value(t, shape, i);
        if (val != null)
          v.set("v", val);
        v.set("g", i % 3);
        v.set("w", i % 4 == 0 ? Double.NaN : 0.5);
        v.save();
      }
    });
  }

  static void queries(final Database db, final String t, final String shape, final String type) {
    final String p = t + " " + shape + " ";
    run(db, p + "sql all", "sql", "SELECT sum(v) AS s, avg(v) AS a, min(v) AS mn, max(v) AS mx, count(v) AS c, count(*) AS n FROM " + type);
    run(db, p + "sql group", "sql", "SELECT g, sum(v) AS s, avg(v) AS a FROM " + type + " GROUP BY g ORDER BY g");
    run(db, p + "sql arith", "sql", "SELECT sum(v) + 1 AS s1, sum(v) * 2 AS s2 FROM " + type);
    run(db, p + "sql multiarg", "sql", "SELECT sum(v, v) AS s FROM " + type + " LIMIT 3");
    run(db, p + "sql sum(v,w)", "sql", "SELECT sum(v, w) AS s FROM " + type + " GROUP BY g ORDER BY g");
    run(db, p + "sql where", "sql", "SELECT sum(v) AS s, count(*) AS c FROM " + type + " WHERE v IS NOT NULL");
    run(db, p + "cypher all", "opencypher", "MATCH (n:" + type + ") RETURN sum(n.v) AS s, avg(n.v) AS a, min(n.v) AS mn, max(n.v) AS mx, count(n.v) AS c");
    run(db, p + "cypher group", "opencypher", "MATCH (n:" + type + ") RETURN n.g AS g, sum(n.v) AS s, avg(n.v) AS a ORDER BY g");
    orderChecks(db, p, type);
  }

  /** ORDER BY aggregate: the rows must come back sorted by the aggregate (oracle: the same aggregate asked in the projection and sorted in Java). */
  static void orderChecks(final Database db, final String p, final String type) {
    final String[][] pairs = { { "SELECT g, sum(v) AS s FROM " + type + " GROUP BY g ORDER BY sum(v) DESC, g", "SELECT g, sum(v) AS s FROM " + type + " GROUP BY g" },
        { "SELECT g FROM " + type + " GROUP BY g ORDER BY count(*) DESC, g", "SELECT g, count(*) AS c FROM " + type + " GROUP BY g" } };
    for (int k = 0; k < pairs.length; k++) {
      final String label = p + "sql orderby-agg " + k;
      try {
        final List<Object[]> plain = new ArrayList<>();
        try (ResultSet rs = db.query("sql", pairs[k][1])) {
          while (rs.hasNext()) {
            final Result r = rs.next();
            plain.add(new Object[] { r.getProperty("g"), r.getProperty(k == 0 ? "s" : "c") });
          }
        }
        final List<Object> expected = new ArrayList<>();
        plain.sort((a, b) -> {
          final int c = cmp(b[1], a[1]);
          return c != 0 ? c : cmp(a[0], b[0]);
        });
        for (final Object[] r : plain)
          expected.add(String.valueOf(r[0]));
        final List<Object> got = new ArrayList<>();
        try (ResultSet rs = db.query("sql", pairs[k][0])) {
          while (rs.hasNext())
            got.add(String.valueOf(rs.next().<Object>getProperty("g")));
        }
        System.out.println(label + " | rows " + got + " | ORDERCHECK " + (got.equals(expected) ? "ok" : "WRONG expected " + expected));
      } catch (final Exception e) {
        System.out.println(label + " | " + e.getClass().getSimpleName() + ": " + first(e.getMessage()));
      }
    }
  }

  static int cmp(final Object a, final Object b) {
    if (a == null || b == null)
      return a == b ? 0 : a == null ? -1 : 1;
    return new BigDecimal(String.valueOf(a).replace("NaN", "0").replace("Infinity", "1e999")).compareTo(new BigDecimal(String.valueOf(b).replace("NaN", "0").replace("Infinity", "1e999")));
  }

  static String first(final String m) {
    if (m == null)
      return "null";
    final int nl = m.indexOf('\n');
    return (nl > 0 ? m.substring(0, nl) : m).replaceAll("#\\d+:\\d+", "#<rid>");
  }

  static void run(final Database db, final String label, final String lang, final String q) {
    try (ResultSet rs = db.query(lang, q)) {
      final List<String> rows = new ArrayList<>();
      while (rs.hasNext()) {
        final Result r = rs.next();
        final StringBuilder sb = new StringBuilder();
        for (final String name : r.getPropertyNames()) {
          final Object o = r.getProperty(name);
          sb.append(name).append('=').append(o == null ? "null" : o.getClass().getSimpleName() + ":" + o).append(' ');
        }
        rows.add(sb.toString().trim());
      }
      System.out.println(label + " | " + rows);
    } catch (final Exception e) {
      System.out.println(label + " | " + e.getClass().getSimpleName() + ": " + first(e.getMessage()));
    }
  }
}
