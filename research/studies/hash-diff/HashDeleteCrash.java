import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Deleting records from a type with a NOTUNIQUE_HASH index can fail at commit. H(g LONG) with a -Dkind index (default
 * NOTUNIQUE_HASH), N records with g uniform in [0, KEYS) committed every 1,000; then records deleted in random order,
 * committed every 1,000, until DELETE_PCT percent are gone. Reports the first commit that fails and its cause, and
 * afterwards counts g = 0..9 through the index against a scan.
 *
 *   java HashDeleteCrash <dbDir> <n> <keys> <deletePct>
 */
public class HashDeleteCrash {
  public static void main(String[] a) {
    final int n = Integer.parseInt(a[1]), keys = Integer.parseInt(a[2]), pct = Integer.parseInt(a[3]);
    final String kind = System.getProperty("kind", "NOTUNIQUE_HASH");
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", keys " + keys + ", delete " + pct + "%, index " + kind);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE H");
    db.command("sql", "CREATE PROPERTY H.g LONG");
    db.command("sql", "CREATE INDEX ON H (g) " + kind);
    final Random rnd = new Random(71);
    final List<RID> rids = new ArrayList<>();
    db.begin();
    for (int i = 0; i < n; i++) {
      final var d = db.newDocument("H").set("g", (long) rnd.nextInt(keys));
      d.save();
      rids.add(d.getIdentity());
      if ((i + 1) % 1000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    Collections.shuffle(rids, rnd);
    final int toDelete = (int) ((long) n * pct / 100);
    int deleted = 0, failedCommits = 0;
    String firstFailure = null;
    db.begin();
    for (int i = 0; i < toDelete; i++) {
      rids.get(i).asDocument().delete();
      if ((i + 1) % 1000 == 0 || i == toDelete - 1) {
        try {
          db.commit();
          deleted = i + 1;
        } catch (Exception e) {
          failedCommits++;
          if (firstFailure == null && Boolean.getBoolean("stack"))
            e.printStackTrace(System.out);
          if (firstFailure == null) {
            Throwable c = e;
            while (c.getCause() != null)
              c = c.getCause();
            firstFailure = "after " + deleted + " deletes committed: " + e.getClass().getSimpleName() + " caused by " + c.getClass().getSimpleName() + ": "
                + c.getMessage();
          }
          if (db.isTransactionActive())
            db.rollback();
        }
        db.begin();
      }
    }
    db.commit();
    System.out.printf("%nRESULT deletes attempted %d, failed commits %d%s%n", toDelete, failedCommits, firstFailure == null ? "" : "; first: " + firstFailure);
    int wrong = 0;
    for (long g = 0; g < 10; g++) {
      final long x = c(db, "SELECT count(*) AS c FROM H WHERE g = " + g), y = c(db, "SELECT count(*) AS c FROM H WHERE g + 0 = " + g);
      if (x != y)
        wrong++;
    }
    System.out.printf("%nRESULT after: %d records by a scan; index vs scan for g = 0..9: %d wrong%n", c(db, "SELECT count(*) AS c FROM H WHERE g + 0 >= 0"), wrong);
    db.close();
  }

  static long c(Database db, String q) {
    try (ResultSet rs = db.query("sql", q)) {
      return rs.next().<Number>getProperty("c").longValue();
    }
  }
}
