import com.arcadedb.database.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/** One record of SIZE bytes; T threads x M increments of n. args: db threads incs size path(java|sql|cypher) iso(rc|rr) */
public class H1c {
  public static void main(String[] a) throws Exception {
    int threads = Integer.parseInt(a[1]), incs = Integer.parseInt(a[2]), size = Integer.parseInt(a[3]);
    String path = a[4];
    Database.TRANSACTION_ISOLATION_LEVEL iso = a[5].equals("rr") ? Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ : Database.TRANSACTION_ISOLATION_LEVEL.READ_COMMITTED;
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.setTransactionIsolationLevel(iso);
    boolean doc = a.length > 6 && a[6].equals("doc");
    db.command("sql", doc ? "CREATE DOCUMENT TYPE D" : "CREATE VERTEX TYPE D");
    RID[] r0 = new RID[1];
    db.transaction(() -> r0[0] = (doc ? db.newDocument("D") : db.newVertex("D")).set("n", 0).set("s", "x".repeat(size)).save().getIdentity());
    final RID rid = r0[0];
    AtomicLong committed = new AtomicLong(), failed = new AtomicLong();
    ExecutorService ex = Executors.newFixedThreadPool(threads);
    List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < threads; t++)
      fs.add(ex.submit(() -> {
        for (int i = 0; i < incs; i++) {
          try {
            db.transaction(() -> {
              switch (path) {
              case "java" -> { MutableDocument d = db.lookupByRID(rid, true).asDocument().modify(); d.set("n", d.getInteger("n") + 1); d.save(); }
              case "sql" -> db.command("sql", "UPDATE " + rid + " SET n = n + 1").close();
              default -> db.command("opencypher", "MATCH (d:D) SET d.n = d.n + 1").close();
              }
            }, false, 100000);
            committed.incrementAndGet();
          } catch (Exception e) { failed.incrementAndGet(); }
        }
      }));
    for (Future<?> fu : fs) fu.get(20, TimeUnit.MINUTES);
    ex.shutdown();
    Document d = db.lookupByRID(rid, true).asDocument();
    int n = d.getInteger("n");
    System.out.println("RESULT threads=" + threads + " incs=" + incs + " size=" + size + " path=" + path + " iso=" + iso + (doc ? " document" : " vertex") + " committed=" + committed + " failed=" + failed + " n=" + n
        + " s-intact=" + (d.getString("s").length() == size) + (n == committed.get() && d.getString("s").length() == size ? " OK" : " FAIL"));
    db.close();
  }
}
