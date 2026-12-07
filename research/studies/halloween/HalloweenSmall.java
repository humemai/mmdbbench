import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * UPDATE V SET a = a + STEP, b = b + 1 WHERE a BETWEEN 0 AND HI, NOTUNIQUE index on a, a = 0..N-1, in one
 * transaction. Every record in [0, HI] should change once (b = 1). Prints the plan, how many records changed once,
 * more than once, and the largest b, and the time; -Dtimeout=ms sets the statement timeout.
 *
 *   java HalloweenSmall <dbDir> <n> <hi> <step>
 */
public class HalloweenSmall {
  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]), hi = Integer.parseInt(args[2]), step = Integer.parseInt(args[3]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", WHERE a BETWEEN 0 AND " + hi + ", SET a = a + " + step);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.a LONG");
    db.command("sql", "CREATE PROPERTY V.b LONG");
    db.command("sql", "CREATE INDEX ON V (a) " + System.getProperty("kind", "NOTUNIQUE"));
    db.begin();
    for (int i = 0; i < n; i++)
      db.newVertex("V").set("a", (long) i, "b", 0L).save();
    db.commit();
    final String lang = System.getProperty("lang", "sql");
    final String q = String.format(System.getProperty("stmt", "UPDATE V SET a = a + %2$d, b = b + 1 WHERE a BETWEEN 0 AND %1$d").replace('~', ' '), hi, step);
    System.out.println("\nRESULT statement (" + lang + "): " + q);
    if (lang.equals("sql"))
      try (ResultSet rs = db.query("sql", "EXPLAIN " + q)) {
        System.out.println("\nRESULT plan: " + rs.next().<String>getProperty("executionPlanAsString").replace("\n", " | ").replaceAll("\\s+", " "));
      }
    final long t0 = System.nanoTime();
    String ret;
    db.begin();
    try (ResultSet rs = db.command(lang, q)) {
      ret = rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("count")) : "(no count)";
      db.commit();
    } catch (Exception e) {
      ret = "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
      if (db.isTransactionActive())
        db.rollback();
    }
    final long ms = (System.nanoTime() - t0) / 1_000_000;
    long once = 0, more = 0, maxB = 0;
    try (ResultSet rs = db.query("sql", "SELECT b FROM V")) {
      while (rs.hasNext()) {
        final long b = rs.next().<Number>getProperty("b").longValue();
        if (b == 1)
          once++;
        else if (b > 1)
          more++;
        maxB = Math.max(maxB, b);
      }
    }
    System.out.printf("%nRESULT returned %s in %d ms: changed once %d, more than once %d, largest b %d (want %d once, none more)%n", ret, ms, once, more, maxB,
        hi + 1);
    db.close();
  }
}
