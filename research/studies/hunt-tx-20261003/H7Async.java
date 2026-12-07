import com.arcadedb.database.*;
import com.arcadedb.database.async.*;
import com.arcadedb.exception.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * H7: async executor. Invariant per submitted write: its record exists iff it got a success callback and no error
 * callback. Duplicated keys are injected so some writes must fail. Also async().transaction counters and a
 * concurrent reader that checks count(*) never goes down while only inserts run.
 * args: db N parallel commitEvery dupEvery
 */
public class H7Async {
  public static void main(String[] a) throws Exception {
    int N = Integer.parseInt(a[1]), par = Integer.parseInt(a[2]), commitEvery = Integer.parseInt(a[3]), dupEvery = Integer.parseInt(a[4]);
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE A");
    db.command("sql", "CREATE PROPERTY A.k INTEGER");
    db.command("sql", "CREATE PROPERTY A.id INTEGER");
    db.command("sql", "CREATE INDEX ON A (k) UNIQUE");
    db.command("sql", "CREATE INDEX ON A (id) UNIQUE");
    db.command("sql", "CREATE DOCUMENT TYPE C");
    System.out.println("engine " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version") + " N=" + N + " parallel=" + par + " commitEvery=" + commitEvery + " dupEvery=" + dupEvery);
    db.async().setParallelLevel(par);
    db.async().setCommitEvery(commitEvery);
    AtomicLong globalErr = new AtomicLong();
    db.async().onError(e -> globalErr.incrementAndGet());

    // reader: count(*) must never go down while only inserts run
    AtomicBoolean stop = new AtomicBoolean();
    AtomicLong decreases = new AtomicLong(), reads = new AtomicLong();
    Thread reader = new Thread(() -> {
      long last = 0;
      while (!stop.get()) {
        long c;
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM A")) { c = ((Number) rs.next().getProperty("c")).longValue(); }
        long ct = db.countType("A", false);
        if (c < last || ct < last) decreases.incrementAndGet();
        last = Math.max(c, ct);
        reads.incrementAndGet();
      }
    });
    reader.start();

    // 1. async SQL INSERT commands (half) and createRecord (half)
    AtomicIntegerArray ok = new AtomicIntegerArray(N), err = new AtomicIntegerArray(N), oks = new AtomicIntegerArray(N);
    for (int i = 0; i < N; i++) {
      final int id = i;
      final int k = (dupEvery > 0 && i % dupEvery == dupEvery - 1) ? i - dupEvery / 2 : i; // duplicate of an earlier key
      if (i % 2 == 0)
        db.async().command("sql", "INSERT INTO A SET k = ?, id = ?", new AsyncResultsetCallback() {
          public void onComplete(ResultSet rs) { while (rs.hasNext()) rs.next(); ok.incrementAndGet(id); }
          public void onError(Exception e) { err.incrementAndGet(id); }
        }, k, id);
      else {
        MutableDocument d = db.newDocument("A").set("k", k).set("id", id);
        db.async().createRecord(d, r -> ok.incrementAndGet(id), e -> err.incrementAndGet(id));
      }
    }
    boolean done = db.async().waitCompletion(600_000);
    stop.set(true);
    reader.join();
    Set<Integer> present = new HashSet<>();
    Map<Integer, Integer> perKey = new HashMap<>();
    Iterator<? extends Identifiable> it = db.iterateType("A", true);
    long scanned = 0;
    while (it.hasNext()) { Document d = it.next().asDocument(); present.add(d.getInteger("id")); perKey.merge(d.getInteger("k"), 1, Integer::sum); scanned++; }
    int lostSilently = 0, presentDespiteError = 0, noCallback = 0, okOnly = 0, errOnly = 0, both = 0, multi = 0;
    List<String> examples = new ArrayList<>();
    for (int i = 0; i < N; i++) {
      boolean o = ok.get(i) > 0, e = err.get(i) > 0, p = present.contains(i);
      if (ok.get(i) > 1 || err.get(i) > 1) multi++;
      if (o && !e) okOnly++; else if (!o && e) errOnly++; else if (o && e) both++; else noCallback++;
      boolean expected = o && !e;
      if (p && !expected) { presentDespiteError++; if (examples.size() < 6) examples.add("id " + i + " present ok=" + ok.get(i) + " err=" + err.get(i)); }
      if (!p && expected) { lostSilently++; if (examples.size() < 6) examples.add("id " + i + " missing ok=" + ok.get(i) + " err=" + err.get(i)); }
    }
    long dupKeys = perKey.values().stream().filter(v -> v > 1).count();
    long ct = db.countType("A", false);
    boolean okAll = done && lostSilently == 0 && presentDespiteError == 0 && noCallback == 0 && dupKeys == 0 && ct == scanned && decreases.get() == 0;
    System.out.println("RESULT inserts: waitCompletion=" + done + " scanned=" + scanned + " countType=" + ct + " | callbacks okOnly=" + okOnly + " errOnly=" + errOnly + " both=" + both + " none=" + noCallback + " multi=" + multi
        + " | lostSilently=" + lostSilently + " presentDespiteError=" + presentDespiteError + " dupKeys=" + dupKeys + " | reader reads=" + reads + " decreases=" + decreases + " globalOnError=" + globalErr + (okAll ? " OK" : " FAIL"));
    for (String s : examples) System.out.println("  " + s);

    // 2. async transactions incrementing counters
    RID[] ctr = new RID[8];
    db.transaction(() -> { for (int i = 0; i < 8; i++) ctr[i] = db.newDocument("C").set("n", 0L).save().getIdentity(); });
    AtomicLong tOk = new AtomicLong(), tErr = new AtomicLong();
    AtomicLongArray perCtr = new AtomicLongArray(8);
    int TN = N / 2;
    for (int i = 0; i < TN; i++) {
      final int c = i % 8;
      db.async().transaction(() -> {
        MutableDocument d = db.lookupByRID(ctr[c], true).asDocument().modify();
        d.set("n", d.getLong("n") + 1);
        d.save();
      }, 1000, () -> { tOk.incrementAndGet(); perCtr.incrementAndGet(c); }, e -> tErr.incrementAndGet());
    }
    boolean done2 = db.async().waitCompletion(600_000);
    long sum = 0; int ctrBad = 0;
    for (int i = 0; i < 8; i++) { long n = db.lookupByRID(ctr[i], true).asDocument().getLong("n"); sum += n; if (n != perCtr.get(i)) ctrBad++; }
    System.out.println("RESULT async tx: waitCompletion=" + done2 + " submitted=" + TN + " ok=" + tOk + " err=" + tErr + " sum=" + sum + " counters-bad=" + ctrBad
        + (done2 && sum == tOk.get() && tOk.get() + tErr.get() == TN && ctrBad == 0 ? " OK" : " FAIL"));
    db.close();
  }
}
