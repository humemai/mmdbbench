import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * H1b: counters on records. args: db threads opsPerThread records initialSize growPerUpdate kind(doc|vertex)
 * Each committed transaction adds 1 to n and appends growPerUpdate chars to s. Model: committed count per record.
 */
public class H1b {
  public static void main(String[] a) throws Exception {
    int threads = Integer.parseInt(a[1]), ops = Integer.parseInt(a[2]), N = Integer.parseInt(a[3]);
    int init = Integer.parseInt(a[4]), grow = Integer.parseInt(a[5]);
    boolean vertex = a.length > 6 && a[6].equals("vertex");
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", vertex ? "CREATE VERTEX TYPE D" : "CREATE DOCUMENT TYPE D");
    RID[] rids = new RID[N];
    db.transaction(() -> {
      for (int i = 0; i < N; i++)
        rids[i] = (vertex ? db.newVertex("D") : db.newDocument("D")).set("n", 0).set("s", "x".repeat(init)).save().getIdentity();
    });
    AtomicIntegerArray committed = new AtomicIntegerArray(N);
    AtomicLong errors = new AtomicLong();
    String g = "y".repeat(grow);
    ExecutorService ex = Executors.newFixedThreadPool(threads);
    List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < threads; t++) {
      final int tid = t;
      fs.add(ex.submit(() -> {
        Random r = new Random(tid);
        for (int k = 0; k < ops; k++) {
          int i = r.nextInt(N);
          try {
            db.transaction(() -> {
              MutableDocument d = db.lookupByRID(rids[i], true).asDocument().modify();
              d.set("n", d.getInteger("n") + 1);
              if (grow > 0) d.set("s", d.getString("s") + g);
              d.save();
            }, false, 100000);
            committed.incrementAndGet(i);
          } catch (Exception e) {
            errors.incrementAndGet();
          }
        }
      }));
    }
    for (Future<?> fu : fs) fu.get(20, TimeUnit.MINUTES);
    ex.shutdown();
    long lost = 0, bad = 0;
    for (int i = 0; i < N; i++) {
      Document d = db.lookupByRID(rids[i], true).asDocument();
      int n = d.getInteger("n");
      int len = d.getString("s").length();
      if (n != committed.get(i) || len != init + grow * n) {
        bad++;
        lost += committed.get(i) - n;
      }
    }
    System.out.println("RESULT threads=" + threads + " ops=" + ops + " records=" + N + " init=" + init + " grow=" + grow + " " + (vertex ? "vertex" : "doc")
        + " errors=" + errors + " records-bad=" + bad + " lost=" + lost + (bad == 0 ? " OK" : " FAIL"));
    db.close();
  }
}
