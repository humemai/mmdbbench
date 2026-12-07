import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * SELECT ... ORDER BY x LIMIT k over an indexed x: ascending against descending, at N rows, with PROFILE output.
 * x is uniform in [0, 10,000,000), NOTUNIQUE index; every row has a value (no nulls). Three types with the same
 * values: D (defaults), N (x declared NOTNULL), I (the index created with NULL_STRATEGY INDEX).
 *
 *   java OrderByLimit <dbDir> <n>
 */
public class OrderByLimit {
  public static void main(String[] a) {
    final String dir = a[0];
    final int n = Integer.parseInt(a[1]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n);
    final DatabaseFactory f = new DatabaseFactory(dir);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    // D: the default. N: the property declared NOTNULL. I: the index created with NULL_STRATEGY INDEX. Same values.
    final String[][] types = { { "D", "" }, { "N", "notnull" }, { "I", "nullindex" } };
    for (String[] t : types) {
      db.command("sql", "CREATE DOCUMENT TYPE " + t[0]);
      db.command("sql", "CREATE PROPERTY " + t[0] + ".x INTEGER" + (t[1].equals("notnull") ? " (notnull true)" : ""));
    }
    final Random rnd = new Random(11);
    db.begin();
    for (int i = 0; i < n; i++) {
      final int x = rnd.nextInt(10_000_000);
      for (String[] t : types)
        db.newDocument(t[0]).set("x", x).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.command("sql", "CREATE INDEX ON D (x) NOTUNIQUE");
    db.command("sql", "CREATE INDEX ON N (x) NOTUNIQUE");
    db.command("sql", "CREATE INDEX ON I (x) NOTUNIQUE NULL_STRATEGY INDEX");

    final List<String> qsl = new ArrayList<>();
    for (String[] t : types) {
      qsl.add("SELECT x FROM " + t[0] + " ORDER BY x LIMIT 10");
      qsl.add("SELECT x FROM " + t[0] + " ORDER BY x DESC LIMIT 10");
    }
    qsl.add("SELECT x FROM D WHERE x IS NOT NULL ORDER BY x LIMIT 10");
    final String[] qs = qsl.toArray(new String[0]);
    for (String q : qs) {
      final double[] ms = new double[7];
      String first = "";
      for (int it = -2; it < 7; it++) {
        final long t0 = System.nanoTime();
        final List<Object> got = new ArrayList<>();
        try (ResultSet rs = db.query("sql", q)) {
          while (rs.hasNext())
            got.add(rs.next().getProperty("x"));
        }
        if (it >= 0)
          ms[it] = (System.nanoTime() - t0) / 1e6;
        first = got.size() + " rows, first " + (got.isEmpty() ? "-" : got.get(0));
      }
      Arrays.sort(ms);
      System.out.printf("%nRESULT %-62s p50 %8.2f ms  (%s)%n", q, ms[3], first);
    }
    for (String q : new String[] { qs[0], qs[1] }) {
      System.out.println("\nRESULT ---- PROFILE " + q);
      try (ResultSet rs = db.command("sql", "PROFILE " + q)) {
        final Result r = rs.next();
        Object p = r.getProperty("executionPlanAsString");
        System.out.println(String.valueOf(p).lines().map(l -> "RESULT  | " + l).reduce("", (x, y) -> x + "\n" + y));
      }
    }
    db.close();
  }
}
