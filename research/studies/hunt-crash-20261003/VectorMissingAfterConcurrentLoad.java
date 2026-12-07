import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;
import java.util.concurrent.atomic.*;

/**
 * Four threads insert (and now and then update and delete) records with an 8-dimension COSINE LSM_VECTOR index declared with mutationsBeforeRebuild 150,
 * while a fifth thread runs COMPACT INDEX every 250 ms (arg 2 = "compact") or not ("plain"). After a clean close and reopen every surviving record is asked
 * for through vectorNeighbors(index, its own vector, 10, 400) and must come back in its own top 10. The same check runs before the close, after the reopen, and after REBUILD INDEX.
 *
 *   java -cp 'lib/*:.' VectorMissingAfterConcurrentLoad <dbDir> <compact|plain> [seconds]
 */
public class VectorMissingAfterConcurrentLoad {
  static final int DIM = 8;

  static float[] vec(long t, long s, int gen) {
    final float[] v = new float[DIM];
    for (int i = 0; i < DIM; i++) {
      long z = (t * 1000003L + s) * 31 + gen * 7919L + i * 104729L + 12345;
      z = (z ^ (z >>> 30)) * 0xBF58476D1CE4E5B9L;
      z = (z ^ (z >>> 27)) * 0x94D049BB133111EBL;
      z ^= z >>> 31;
      v[i] = (float) ((z >>> 11) * (1.0 / (1L << 53)) * 2 - 1);
    }
    return v;
  }

  public static void main(String[] a) throws Exception {
    final String path = a[0];
    final boolean compact = a[1].equals("compact");
    final long seconds = a.length > 2 ? Long.parseLong(a[2]) : 40;
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", " + a[1] + ", " + seconds + " s");
    DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists())
      f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE P");
    db.command("sql", "CREATE PROPERTY P.pid LONG");
    db.command("sql", "CREATE PROPERTY P.emb ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON P (pid) UNIQUE");
    db.command("sql", "CREATE INDEX ON P (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"COSINE\", \"mutationsBeforeRebuild\": 150 }");
    final Database wdb = db;
    final AtomicBoolean stop = new AtomicBoolean();
    final AtomicLong commits = new AtomicLong();
    final List<Thread> ts = new ArrayList<>();
    for (int t = 0; t < 4; t++) {
      final int tt = t;
      ts.add(new Thread(() -> {
        final RID[] ring = new RID[8];
        for (long s = 0; !stop.get(); s++) {
          final long fs = s;
          final RID[] mine = new RID[1];
          wdb.transaction(() -> {
            MutableDocument d = wdb.newDocument("P").set("pid", tt * 1_000_000L + fs).set("emb", vec(tt, fs, 0));
            d.save();
            mine[0] = d.getIdentity();
            if (fs % 5 == 4)
              wdb.lookupByRID(ring[(int) ((fs - 3) % 8)], true).asDocument().modify().set("emb", vec(tt, fs - 3, 1)).save();
            if (fs % 7 == 6)
              wdb.lookupByRID(ring[(int) ((fs - 4) % 8)], true).delete();
          }, false, 100);
          ring[(int) (s % 8)] = mine[0];
          commits.incrementAndGet();
        }
      }));
    }
    if (compact)
      ts.add(new Thread(() -> {
        try {
          while (!stop.get()) {
            try (ResultSet rs = wdb.command("sql", "COMPACT INDEX `P[emb]`")) {
              while (rs.hasNext())
                rs.next();
            }
            Thread.sleep(250);
          }
        } catch (Exception e) {
        }
      }));
    ts.forEach(Thread::start);
    Thread.sleep(seconds * 1000);
    stop.set(true);
    for (Thread t : ts)
      t.join();
    System.out.println("\nbefore close: " + check(wdb));
    db.close();
    db = f.open();
    System.out.println("\nafter reopen: " + check(db));
    db.command("sql", "REBUILD INDEX `P[emb]`").close();
    System.out.println("\nafter REBUILD INDEX: " + check(db));
    System.out.println("\ncommits " + commits.get());
    db.close();
  }

  static String check(final Database db) {
    final List<String> missing = new ArrayList<>();
    int n = 0;
    final Iterator<com.arcadedb.database.Record> it = db.iterateType("P", false);
    while (it.hasNext()) {
      final Document d = (Document) it.next();
      n++;
      final Object e = d.get("emb");
      final float[] q;
      if (e instanceof float[])
        q = (float[]) e;
      else {
        final List<?> l = (List<?>) e;
        q = new float[l.size()];
        for (int i = 0; i < q.length; i++)
          q[i] = ((Number) l.get(i)).floatValue();
      }
      boolean found = false;
      try (ResultSet rs = db.query("sql", "SELECT expand(vectorNeighbors('P[emb]', ?, 10, 400))", q)) {
        while (rs.hasNext()) {
          final Result r = rs.next();
          if (r.getIdentity().isPresent() && r.getIdentity().get().equals(d.getIdentity()))
            found = true;
        }
      }
      if (!found)
        missing.add(d.getIdentity() + " pid=" + d.get("pid"));
    }
    return "records " + n + ", records whose own vector does not bring them back in the top 10: " + missing.size() + (missing.isEmpty() ? "" : " " + missing.subList(0, Math.min(5, missing.size())));
  }
}
