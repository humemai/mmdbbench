import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * Concurrent "DELETE FROM K WHERE key = ?" and "INSERT INTO K SET key = ?" on a few keys, each in
 * db.transaction(..., retries). Counts the exceptions that escape the retry loop and prints the first stack.
 * args: db threads ops keys indexKind mode(sql|java)
 */
public class H2Del {
  public static void main(String[] a) throws Exception {
    int threads = Integer.parseInt(a[1]), ops = Integer.parseInt(a[2]), K = Integer.parseInt(a[3]);
    String kind = a[4];
    String mode = a.length > 5 ? a[5] : "sql";
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE K");
    db.command("sql", "CREATE PROPERTY K.key INTEGER");
    db.command("sql", "CREATE INDEX ON K (key) " + kind);
    ConcurrentHashMap<String, AtomicLong> outcomes = new ConcurrentHashMap<>();
    AtomicBoolean printed = new AtomicBoolean();
    ExecutorService ex = Executors.newFixedThreadPool(threads);
    List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < threads; t++) {
      final int tid = t;
      fs.add(ex.submit(() -> {
        Random r = new Random(tid);
        for (int i = 0; i < ops; i++) {
          int k = r.nextInt(K);
          boolean del = r.nextBoolean();
          String name = del ? "delete" : "insert";
          try {
            db.transaction(() -> {
              if (del) {
                if (mode.equals("sql"))
                  db.command("sql", "DELETE FROM K WHERE key = ?", k).close();
                else
                  try (ResultSet rs = db.query("sql", "SELECT FROM K WHERE key = ?", k)) {
                    while (rs.hasNext()) rs.next().getRecord().get().delete();
                  }
              } else
                db.command("sql", "INSERT INTO K SET key = ?", k).close();
            }, false, 1000);
            outcomes.computeIfAbsent(name + " ok", z -> new AtomicLong()).incrementAndGet();
          } catch (DuplicatedKeyException e) {
            outcomes.computeIfAbsent(name + " duplicate", z -> new AtomicLong()).incrementAndGet();
          } catch (Exception e) {
            outcomes.computeIfAbsent(name + " " + e.getClass().getSimpleName(), z -> new AtomicLong()).incrementAndGet();
            if (printed.compareAndSet(false, true)) { System.out.println("first escaped exception:"); e.printStackTrace(System.out); }
          }
        }
      }));
    }
    for (Future<?> fu : fs) fu.get(20, TimeUnit.MINUTES);
    ex.shutdown();
    System.out.println("RESULT " + kind + " " + mode + " outcomes " + new TreeMap<>(outcomes));
    db.close();
  }
}
