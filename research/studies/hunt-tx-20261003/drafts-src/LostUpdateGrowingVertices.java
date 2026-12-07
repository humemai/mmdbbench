import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class LostUpdateGrowingVertices {
  public static void main(String[] args) throws Exception {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE V");

    int records = 40, threads = 12, updatesPerThread = 300;
    String chunk = "y".repeat(2000);
    RID[] rids = new RID[records];
    db.transaction(() -> {
      for (int i = 0; i < records; i++)
        rids[i] = db.newVertex("V").set("n", 0).set("s", "").save().getIdentity();
    });

    // each update adds 1 to n and appends 2,000 characters to s, so the vertices grow past one page
    AtomicIntegerArray committed = new AtomicIntegerArray(records);
    ExecutorService pool = Executors.newFixedThreadPool(threads);
    List<Future<?>> futures = new ArrayList<>();
    for (int t = 0; t < threads; t++) {
      int seed = t;
      futures.add(pool.submit(() -> {
        Random random = new Random(seed);
        for (int u = 0; u < updatesPerThread; u++) {
          int i = random.nextInt(records);
          db.transaction(() -> {
            MutableVertex v = db.lookupByRID(rids[i], true).asVertex().modify();
            v.set("n", v.getInteger("n") + 1);
            v.set("s", v.getString("s") + chunk);
            v.save();
          }, false, 100_000);
          committed.incrementAndGet(i);
        }
      }));
    }
    for (Future<?> f : futures)
      f.get();
    pool.shutdown();

    int total = 0, sumN = 0, recordsShort = 0;
    for (int i = 0; i < records; i++) {
      Vertex v = db.lookupByRID(rids[i], true).asVertex();
      int n = v.getInteger("n");
      total += committed.get(i);
      sumN += n;
      if (n != committed.get(i) || v.getString("s").length() != n * chunk.length())
        recordsShort++;
    }
    System.out.println("txPageSlotMerge=" + db.getConfiguration().getValueAsBoolean(GlobalConfiguration.TX_PAGE_SLOT_MERGE)
        + ": committed updates " + total + ", sum of n " + sumN + ", vertices with fewer updates than committed " + recordsShort);
    db.close();
  }
}
