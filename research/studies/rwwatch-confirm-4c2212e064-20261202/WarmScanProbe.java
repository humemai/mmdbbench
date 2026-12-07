// REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. WatchProbe's "SQL filter count (scan)" (same data, same SQL) with a long warm-up.
//   java WarmScanProbe <dbDir> <n> <warm executions, at least 20> <measured executions>
// early = p50 of executions 5..19 (the sweep's window); warm = p50 of the measured executions after the warm-up.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.Arrays;
import java.util.Random;

public class WarmScanProbe {
  static double p50(final double[] s0, final int from, final int to) { final double[] s = Arrays.copyOfRange(s0, from, to); Arrays.sort(s); return s[s.length / 2]; }

  public static void main(final String[] a) {
    final int n = Integer.parseInt(a[1]), warm = Integer.parseInt(a[2]), measured = Integer.parseInt(a[3]);
    if (warm < 20) throw new IllegalArgumentException("warm must be at least 20");
    System.out.println("# engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", warm " + warm + ", measured " + measured);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    final Random rng = new Random(42);
    db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE PROPERTY V.g LONG"); db.command("sql", "CREATE PROPERTY V.b LONG"); db.command("sql", "CREATE PROPERTY V.v LONG");
    long above = 0;
    for (int s = 0; s < n; s += 20000) {
      db.begin();
      for (int i = s; i < Math.min(n, s + 20000); i++) { final long b = rng.nextInt(1000), v = rng.nextInt(1000), g = i % 100; db.newVertex("V").set("g", g, "b", b, "v", v).save(); if (b > 900) above++; }
      db.commit();
    }
    final double[] t = new double[warm + measured];
    boolean ok = true;
    for (int r = 0; r < t.length; r++) {
      final long t0 = System.nanoTime();
      final ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM V WHERE b > 900");
      ok &= ((Number) rs.next().getProperty("c")).longValue() == above;
      rs.close();
      t[r] = (System.nanoTime() - t0) / 1e6;
    }
    System.out.printf("RESULT scan filter count early p50 %.3f ms%n", p50(t, 5, 20));
    System.out.printf("RESULT scan filter count warm p50 %.3f ms%n", p50(t, warm, t.length));
    System.out.println(ok ? "CHECK ok scan filter count" : "CHECK BAD scan filter count");
    db.close();
    System.exit(0);
  }
}
