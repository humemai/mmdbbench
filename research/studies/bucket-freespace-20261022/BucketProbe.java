import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.database.RID;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.util.ArrayList;
import java.util.Random;

/** Bucket free-space probe: single-row inserts (db.newDocument().set().save()) into ONE bucket of a fresh database.
 *  args: dir N payloadBytes mode [chunk]
 *  mode fresh : N inserts, per-chunk us/row printed (chunk = 100000 default), JIT warm after the first chunks.
 *  mode delete: N inserts, then 30% of them deleted at random (holes in every page), then N/3 more inserts timed (reuse path).
 *  payloadBytes 0 = the nv.py 4-field T (id, grp, cat, val); otherwise the same plus a `pad` string of that many chars. */
public class BucketProbe {
  static MutableDocument mk(Database db, int i, String pad) {
    final MutableDocument d = db.newDocument("T").set("id", i, "grp", i % 1000, "cat", "c" + (i % 20), "val", (i * 37 % 10007) / 7.0);
    if (pad != null) d.set("pad", pad);
    return d;
  }
  static double run(Database db, int from, int to, String pad, ArrayList<RID> keep) {
    final long t0 = System.nanoTime();
    for (int s = from; s < to; s += 10000) {
      db.begin();
      for (int i = s; i < s + 10000 && i < to; i++) { final MutableDocument d = mk(db, i, pad); d.save(); if (keep != null) keep.add(d.getIdentity()); }
      db.commit();
    }
    return (System.nanoTime() - t0) / 1e3 / (to - from);
  }
  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final int n = Integer.parseInt(a[1]); final int pay = Integer.parseInt(a[2]); final String mode = a[3];
    final int chunk = a.length > 4 ? Integer.parseInt(a[4]) : 100000;
    new File(dir).mkdirs();
    final Database db = new DatabaseFactory(dir + "/db").create();
    db.command("sql", "CREATE DOCUMENT TYPE T BUCKETS 1").close();
    db.command("sql", "CREATE PROPERTY T.id INTEGER").close(); db.command("sql", "CREATE PROPERTY T.grp INTEGER").close();
    db.command("sql", "CREATE PROPERTY T.cat STRING").close(); db.command("sql", "CREATE PROPERTY T.val DOUBLE").close();
    String pad = null;
    if (pay > 0) { final StringBuilder sb = new StringBuilder(); final Random r = new Random(1); while (sb.length() < pay) sb.append((char) ('a' + r.nextInt(26))); pad = sb.toString(); }
    final StringBuilder out = new StringBuilder("BP mode=" + mode + " n=" + n + " pay=" + pay + " us/row by chunk:");
    final ArrayList<RID> keep = mode.equals("delete") ? new ArrayList<>(n) : null;
    for (int s = 0; s < n; s += chunk) out.append(String.format(" %.2f", run(db, s, Math.min(n, s + chunk), pad, keep)));
    if (mode.equals("delete")) {
      final Random r = new Random(7); final int del = (int) (n * 0.3);
      db.begin(); int k = 0;
      for (int i = 0; i < del; i++) { final int j = r.nextInt(keep.size()); final RID rid = keep.get(j); keep.set(j, keep.get(keep.size() - 1)); keep.remove(keep.size() - 1);
        db.deleteRecord(db.lookupByRID(rid, false)); if (++k % 10000 == 0) { db.commit(); db.begin(); } }
      db.commit();
      out.append(" | after-delete reinserts:");
      for (int s = n; s < n + del; s += chunk) out.append(String.format(" %.2f", run(db, s, Math.min(n + del, s + chunk), pad, null)));
    }
    System.out.println(out);
    db.close();
    long sz = 0; for (File f : new File(dir + "/db").listFiles()) if (f.getName().startsWith("T_") && f.getName().contains(".")) sz += f.length();
    System.out.println("BP bucket bytes=" + sz + " pages~=" + sz / 65536 + " rows/page~=" + String.format("%.0f", (double) n / Math.max(1, sz / 65536)));
    System.exit(0);
  }
}
