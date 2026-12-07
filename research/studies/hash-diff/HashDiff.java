import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * HASH index answers against forced scans. H(k LONG UNIQUE_HASH, g LONG NOTUNIQUE_HASH, (c1 STRING, c2 LONG)
 * NOTUNIQUE_HASH), N documents committed every COMMIT; then 10% deleted and 10% re-keyed (k to a fresh value, g and c2
 * rewritten); checks equality and IN lookups. Then, in an open transaction: 500 inserts, 300 deletes, 200 re-keys,
 * checked again before rollback, and once more after it.
 *
 *   java HashDiff <dbDir> <n> <commit>
 */
public class HashDiff {
  static int bad = 0;

  public static void main(String[] a) {
    final int n = Integer.parseInt(a[1]), commit = Integer.parseInt(a[2]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", commit every " + commit);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    for (String ddl : new String[] { "CREATE DOCUMENT TYPE H", "CREATE PROPERTY H.k LONG", "CREATE PROPERTY H.g LONG", "CREATE PROPERTY H.c1 STRING",
        "CREATE PROPERTY H.c2 LONG", "CREATE INDEX ON H (k) UNIQUE_HASH", "CREATE INDEX ON H (g) NOTUNIQUE_HASH", "CREATE INDEX ON H (c1, c2) NOTUNIQUE_HASH" })
      db.command("sql", ddl);
    final Random rnd = new Random(67);
    final List<RID> rids = new ArrayList<>();
    long nextK = 0;
    db.begin();
    for (int i = 0; i < n; i++) {
      final var d = db.newDocument("H").set("k", nextK++, "g", (long) rnd.nextInt(1000), "c1", "c" + rnd.nextInt(10), "c2", (long) rnd.nextInt(100));
      d.save();
      rids.add(d.getIdentity());
      if ((i + 1) % commit == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    check(db, "after the load", n);
    Collections.shuffle(rids, rnd);
    db.begin();
    int ops = 0;
    for (int i = 0; i < rids.size() / 10; i++) {
      rids.get(i).asDocument().delete();
      if (++ops % commit == 0) {
        db.commit();
        db.begin();
      }
    }
    for (int i = rids.size() / 10; i < rids.size() / 5; i++) {
      rids.get(i).asDocument().modify().set("k", nextK++, "g", (long) rnd.nextInt(1000), "c2", (long) rnd.nextInt(100)).save();
      if (++ops % commit == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final List<RID> live = new ArrayList<>(rids.subList(rids.size() / 10, rids.size()));
    check(db, "after deletes and re-keys", nextK);
    db.begin();
    for (int i = 0; i < 500; i++)
      db.newDocument("H").set("k", nextK++, "g", (long) (i % 7), "c1", "c3", "c2", 42L).save();
    Collections.shuffle(live, rnd);
    for (int i = 0; i < 300; i++)
      live.get(i).asDocument().delete();
    for (int i = 300; i < 500; i++)
      live.get(i).asDocument().modify().set("k", nextK++, "g", 5L, "c2", 42L).save();
    check(db, "inside a transaction", nextK);
    db.rollback();
    check(db, "after rollback", nextK);
    System.out.println("\nRESULT " + (bad == 0 ? "all agree" : bad + " disagree"));
    db.close();
  }

  static void check(Database db, String when, long maxK) {
    final Random r = new Random(3);
    int wrong = 0, total = 0;
    final List<String> samples = new ArrayList<>();
    final List<String[]> qs = new ArrayList<>();
    for (int i = 0; i < 40; i++) {
      final long k = (long) (r.nextDouble() * maxK);
      qs.add(new String[] { "k = " + k, "k + 0 = " + k });
    }
    for (long g : new long[] { 0, 3, 5, 6, 500, 999 })
      qs.add(new String[] { "g = " + g, "g + 0 = " + g });
    qs.add(new String[] { "g IN [5, 6, 7]", "g + 0 IN [5, 6, 7]" });
    for (String c1 : new String[] { "c0", "c3", "c9" })
      for (long c2 : new long[] { 0, 42, 99 })
        qs.add(new String[] { "c1 = '" + c1 + "' AND c2 = " + c2, "c1.trim() = '" + c1 + "' AND c2 + 0 = " + c2 });
    for (String[] q : qs) {
      total++;
      final long x = c(db, "SELECT count(*) AS c FROM H WHERE " + q[0]), y = c(db, "SELECT count(*) AS c FROM H WHERE " + q[1]);
      if (x != y) {
        wrong++;
        if (samples.size() < 4)
          samples.add(q[0] + ": index " + x + " scan " + y);
      }
    }
    if (wrong > 0)
      bad++;
    System.out.printf("%nRESULT %-26s %d of %d lookups wrong %s%n", when, wrong, total, samples);
  }

  static long c(Database db, String q) {
    try (ResultSet rs = db.query("sql", q)) {
      return rs.next().<Number>getProperty("c").longValue();
    }
  }
}
