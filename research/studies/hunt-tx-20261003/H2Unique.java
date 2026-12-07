import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * H2: concurrent insert / delete / delete+reinsert / key move on a UNIQUE index over a small key space.
 * Each committed transaction's exact effect per key is known from its own results (rows deleted, rows updated),
 * so the final count per key must equal the sum of committed deltas, be 0 or 1, and agree with the index.
 * args: db threads ops keys indexKind(UNIQUE|UNIQUE_HASH) pad
 */
public class H2Unique {
  public static void main(String[] a) throws Exception {
    int threads = Integer.parseInt(a[1]), ops = Integer.parseInt(a[2]), K = Integer.parseInt(a[3]);
    String kind = a.length > 4 ? a[4] : "UNIQUE";
    int pad = a.length > 5 ? Integer.parseInt(a[5]) : 0;
    final String acts = a.length > 6 ? a[6] : "012345";
    System.out.println("engine " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version") + " threads=" + threads + " ops=" + ops + " keys=" + K + " kind=" + kind + " pad=" + pad + " actions=" + (a.length > 6 ? a[6] : "012345"));
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE K");
    db.command("sql", "CREATE PROPERTY K.key INTEGER");
    db.command("sql", "CREATE INDEX ON K (key) " + kind);
    String padding = "p".repeat(pad);
    AtomicLongArray net = new AtomicLongArray(K);
    ConcurrentHashMap<String, AtomicLong> outcomes = new ConcurrentHashMap<>();
    ExecutorService ex = Executors.newFixedThreadPool(threads);
    List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < threads; t++) {
      final int tid = t;
      fs.add(ex.submit(() -> {
        Random r = new Random(tid * 31L + 7);
        for (int i = 0; i < ops; i++) {
          final int k = r.nextInt(K), k2 = r.nextInt(K), action = acts.charAt(r.nextInt(acts.length())) - '0';
          final long[] delta = new long[K];
          String name = switch (action) { case 0 -> "insJ"; case 1 -> "insSQL"; case 2 -> "delSQL"; case 3 -> "delJ+insJ"; case 4 -> "move"; default -> "delSQL+insSQL"; };
          try {
            db.transaction(() -> {
              Arrays.fill(delta, 0);
              switch (action) {
              case 0 -> { db.newDocument("K").set("key", k).set("p", padding).save(); delta[k]++; }
              case 1 -> { db.command("sql", "INSERT INTO K SET key = ?, p = ?", k, padding); delta[k]++; }
              case 2 -> { try (ResultSet rs = db.command("sql", "DELETE FROM K WHERE key = ?", k)) { delta[k] -= ((Number) rs.next().getProperty("count")).longValue(); } }
              case 3 -> {
                IndexCursor c = db.lookupByKey("K", "key", k);
                List<RID> found = new ArrayList<>();
                while (c.hasNext()) found.add(c.next().getIdentity());
                for (RID rid : found) { db.deleteRecord(rid.asDocument()); delta[k]--; }
                db.newDocument("K").set("key", k).set("p", padding + "r").save(); delta[k]++;
              }
              case 4 -> { if (k != k2) try (ResultSet rs = db.command("sql", "UPDATE K SET key = ? WHERE key = ?", k2, k)) { long c = ((Number) rs.next().getProperty("count")).longValue(); delta[k] -= c; delta[k2] += c; } }
              default -> {
                try (ResultSet rs = db.command("sql", "DELETE FROM K WHERE key = ?", k)) { delta[k] -= ((Number) rs.next().getProperty("count")).longValue(); }
                db.command("sql", "INSERT INTO K SET key = ?, p = ?", k, padding); delta[k]++;
              }
              }
            }, false, 1000);
            for (int x = 0; x < K; x++) if (delta[x] != 0) net.addAndGet(x, delta[x]);
            outcomes.computeIfAbsent(name + " ok", z -> new AtomicLong()).incrementAndGet();
          } catch (DuplicatedKeyException e) {
            outcomes.computeIfAbsent(name + " dup", z -> new AtomicLong()).incrementAndGet();
          } catch (Throwable e) {
            outcomes.computeIfAbsent(name + " " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0], z -> new AtomicLong()).incrementAndGet();
          }
        }
      }));
    }
    for (Future<?> fu : fs) fu.get(30, TimeUnit.MINUTES);
    ex.shutdown();
    System.out.println("outcomes " + new TreeMap<>(outcomes));
    verify(db, K, net, "live");
    db.close();
    Database db2 = f.open();
    verify(db2, K, net, "reopen");
    db2.close();
  }

  static void verify(Database db, int K, AtomicLongArray net, String tag) {
    Map<Integer, Integer> scan = new HashMap<>();
    long total = 0;
    Iterator<? extends Identifiable> it = db.iterateType("K", true);
    while (it.hasNext()) { int key = it.next().asDocument().getInteger("key"); scan.merge(key, 1, Integer::sum); total++; }
    int bad = 0;
    long modelTotal = 0;
    for (int k = 0; k < K; k++) {
      int s = scan.getOrDefault(k, 0);
      long ix = 0; IndexCursor c = db.lookupByKey("K", "key", k); while (c.hasNext()) { c.next(); ix++; }
      long sq; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM K WHERE key = ?", k)) { sq = ((Number) rs.next().getProperty("c")).longValue(); }
      modelTotal += net.get(k);
      if (s != net.get(k) || s > 1 || ix != s || sq != s) {
        bad++;
        if (bad <= 10) System.out.println("BAD " + tag + " key=" + k + " scan=" + s + " model=" + net.get(k) + " index=" + ix + " sql=" + sq);
      }
    }
    long ct = db.countType("K", true);
    long sqlCount; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM K")) { sqlCount = ((Number) rs.next().getProperty("c")).longValue(); }
    boolean ok = bad == 0 && total == modelTotal && ct == total && sqlCount == total;
    System.out.println("RESULT " + tag + " bad-keys=" + bad + " scan=" + total + " model=" + modelTotal + " countType=" + ct + " sqlCount=" + sqlCount + (ok ? " OK" : " FAIL"));
  }
}
