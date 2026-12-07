import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.math.MathContext;
import java.util.*;

/**
 * DISTINCT aggregates (#8889, PR #8894) asked several ways and checked against a ground truth computed while the data
 * is generated. N vertices (default 300000, 8 buckets, so the parallel scan is in play), seven groups g, and:
 *   i   INTEGER  i % 1000, null every 97th record
 *   d   DOUBLE   (i % 500) / 2.0
 *   dec DECIMAL  i % 200 at scale 0, 1 or 2 by turns (19, 19.0, 19.00 are one value)
 *   m   untyped  i % 300 as Integer, Long, Double or BigDecimal by turns (numerically one value per residue)
 *   s   STRING   "v" + i % 400, null every 89th record
 * Per property: count(DISTINCT x), the same over SELECT DISTINCT and over GROUP BY, Cypher count(DISTINCT n.x), per
 * group, under a WHERE, and sum/avg(DISTINCT x) for the numeric ones. Ground truth: numeric values compared by value
 * (BigDecimal.compareTo), nulls skipped.
 *
 *   java DistinctAggDiff <dbDir> [N]
 */
public class DistinctAggDiff {
  static int checks = 0, wrong = 0;

  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final int n = args.length > 1 ? Integer.parseInt(args[1]) : 300_000;
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final String[] props = { "i", "d", "dec", "m", "s" };
    final Map<String, Set<Object>> all = new HashMap<>();
    final Map<String, Map<String, Set<Object>>> byGroup = new HashMap<>();
    final Map<String, Set<Object>> filtered = new HashMap<>(); // WHERE i < 500
    for (String p : props) {
      all.put(p, new TreeSet<>(DistinctAggDiff::cmp));
      byGroup.put(p, new TreeMap<>());
      filtered.put(p, new TreeSet<>(DistinctAggDiff::cmp));
    }
    try (Database db = f.create()) {
      db.command("sql", "CREATE VERTEX TYPE P BUCKETS 8");
      db.command("sql", "CREATE PROPERTY P.g STRING");
      db.command("sql", "CREATE PROPERTY P.i INTEGER");
      db.command("sql", "CREATE PROPERTY P.d DOUBLE");
      db.command("sql", "CREATE PROPERTY P.dec DECIMAL");
      db.command("sql", "CREATE PROPERTY P.s STRING");
      db.command("sql", "CREATE INDEX ON P (i) NOTUNIQUE");
      final int batch = 20_000;
      for (int start = 0; start < n; start += batch) {
        final int s0 = start;
        db.transaction(() -> {
          for (int k = s0; k < Math.min(n, s0 + batch); k++) {
            final String g = "g" + (k % 7);
            final Integer i = k % 97 == 0 ? null : k % 1000;
            final double d = (k % 500) / 2.0;
            final BigDecimal dec = new BigDecimal(k % 200).setScale(k % 3);
            final int r = k % 300;
            final Object m = switch (k % 4) {
              case 0 -> r;
              case 1 -> (long) r;
              case 2 -> (double) r;
              default -> new BigDecimal(r).setScale(1);
            };
            final String s = k % 89 == 0 ? null : "v" + (k % 400);
            db.newVertex("P").set("g", g, "i", i, "d", d, "dec", dec, "m", m, "s", s).save();
            final Object[] vals = { i, d, dec, m, s };
            for (int p = 0; p < props.length; p++) {
              if (vals[p] == null)
                continue;
              all.get(props[p]).add(vals[p]);
              byGroup.get(props[p]).computeIfAbsent(g, x -> new TreeSet<>(DistinctAggDiff::cmp)).add(vals[p]);
              if (i != null && i < 500)
                filtered.get(props[p]).add(vals[p]);
            }
          }
        });
      }
      for (String p : props) {
        final long truth = all.get(p).size();
        check(db, "sql", "SELECT count(DISTINCT " + p + ") AS n FROM P", truth);
        check(db, "sql", "SELECT count(*) AS n FROM (SELECT DISTINCT " + p + " FROM P WHERE " + p + " IS NOT NULL)", truth);
        check(db, "sql", "SELECT count(*) AS n FROM (SELECT " + p + " FROM P WHERE " + p + " IS NOT NULL GROUP BY " + p + ")", truth);
        check(db, "opencypher", "MATCH (n:P) RETURN count(DISTINCT n." + p + ") AS n", truth);
        check(db, "sql", "SELECT count(DISTINCT " + p + ") AS n FROM P WHERE i < 500", filtered.get(p).size());
        final Map<String, Long> groupTruth = new TreeMap<>();
        byGroup.get(p).forEach((g, set) -> groupTruth.put(g, (long) set.size()));
        checkGroups(db, "SELECT g, count(DISTINCT " + p + ") AS n FROM P GROUP BY g", groupTruth);
        if (!p.equals("s")) {
          BigDecimal sum = BigDecimal.ZERO;
          for (Object v : all.get(p))
            sum = sum.add(big(v));
          final BigDecimal avg = sum.divide(new BigDecimal(truth), MathContext.DECIMAL64);
          checkNum(db, "sql", "SELECT sum(DISTINCT " + p + ") AS n FROM P", sum);
          checkNum(db, "sql", "SELECT avg(DISTINCT " + p + ") AS n FROM P", avg);
          checkNum(db, "opencypher", "MATCH (n:P) RETURN sum(DISTINCT n." + p + ") AS n", sum);
        }
      }
      if (System.getProperty("explain") != null)
        for (String q : new String[] { "SELECT count(i) AS n FROM P", "SELECT count(DISTINCT i) AS n FROM P", "SELECT g, count(DISTINCT i) AS n FROM P GROUP BY g" })
          try (ResultSet rs = db.query("sql", "EXPLAIN " + q)) {
            System.out.println("RESULT EXPLAIN " + q + "\n" + rs.next().<String>getProperty("executionPlanAsString").replaceAll("(?m)^", "RESULT    "));
          }
      System.out.printf("RESULT %d records: %d checks, %d wrong%n", n, checks, wrong);
    }
  }

  static int cmp(Object a, Object b) {
    if (a instanceof Number && b instanceof Number)
      return big(a).compareTo(big(b));
    return a.toString().compareTo(b.toString());
  }

  static BigDecimal big(Object v) {
    return v instanceof BigDecimal b ? b : new BigDecimal(v.toString());
  }

  static Object one(Database db, String lang, String q) {
    final long t0 = System.nanoTime();
    try (ResultSet rs = db.query(lang, q)) {
      final Object v = rs.next().getProperty("n");
      return v;
    } catch (Exception e) {
      Throwable x = e;
      while (x.getCause() != null)
        x = x.getCause();
      return x.getClass().getSimpleName() + ": " + String.valueOf(x.getMessage()).split("\n")[0];
    }
  }

  static void check(Database db, String lang, String q, long truth) {
    checks++;
    final Object v = one(db, lang, q);
    final boolean ok = v instanceof Number num && num.longValue() == truth;
    if (!ok)
      wrong++;
    System.out.printf("RESULT %s %-10s %-96s %s (truth %d)%n", ok ? "ok   " : "WRONG", lang, q, v, truth);
  }

  static void checkNum(Database db, String lang, String q, BigDecimal truth) {
    checks++;
    final Object v = one(db, lang, q);
    final boolean ok = v instanceof Number num && big(num).subtract(truth).abs().compareTo(new BigDecimal("1e-6").multiply(truth.abs().max(BigDecimal.ONE))) <= 0;
    if (!ok)
      wrong++;
    System.out.printf("RESULT %s %-10s %-96s %s (truth %s)%n", ok ? "ok   " : "WRONG", lang, q, v, truth.stripTrailingZeros().toPlainString());
  }

  static void checkGroups(Database db, String q, Map<String, Long> truth) {
    checks++;
    final Map<String, Object> got = new TreeMap<>();
    String err = null;
    try (ResultSet rs = db.query("sql", q)) {
      rs.stream().forEach(r -> got.put(r.getProperty("g"), r.getProperty("n")));
    } catch (Exception e) {
      err = e.getClass().getSimpleName();
    }
    boolean ok = err == null && got.size() == truth.size();
    if (ok)
      for (var e : truth.entrySet())
        ok &= got.get(e.getKey()) instanceof Number num && num.longValue() == e.getValue();
    if (!ok)
      wrong++;
    System.out.printf("RESULT %s %-10s %-96s %s (truth %s)%n", ok ? "ok   " : "WRONG", "sql", q, err != null ? err : got, truth);
  }
}
