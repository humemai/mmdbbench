import com.arcadedb.database.*;
import com.arcadedb.engine.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * H9: bucket selection strategies under concurrent inserts and deletes. Per strategy, a type with 8 buckets and a
 * UNIQUE index on k. T threads insert (Java API and SQL) and delete (Java API and SQL) their own keys. Model: the set
 * of keys inserted and not deleted by committed transactions. Checks: scan, countType, SQL count(*), per-bucket
 * counts, index lookups (SQL and Cypher, which may prune partitions), and partition placement.
 * args: db threads ops
 */
public class H9Buckets {
  public static void main(String[] a) throws Exception {
    int T = Integer.parseInt(a[1]), ops = Integer.parseInt(a[2]);
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version") + " threads=" + T + " ops=" + ops);
    boolean allOk = true;
    for (String strategy : new String[] {"round-robin", "thread", "partitioned('k')"}) {
      String t = "P_" + strategy.replaceAll("[^a-z]", "");
      db.command("sql", "CREATE VERTEX TYPE " + t + " BUCKETS 8");
      db.command("sql", "CREATE PROPERTY " + t + ".k LONG");
      db.command("sql", "CREATE INDEX ON " + t + " (k) UNIQUE");
      db.command("sql", "ALTER TYPE " + t + " BucketSelectionStrategy `" + strategy + "`");
      Set<Long> alive = ConcurrentHashMap.newKeySet();
      ConcurrentHashMap<String, AtomicLong> outcomes = new ConcurrentHashMap<>();
      ExecutorService ex = Executors.newFixedThreadPool(T);
      List<Future<?>> fs = new ArrayList<>();
      for (int th = 0; th < T; th++) {
        final int tid = th;
        fs.add(ex.submit(() -> {
          Random r = new Random(tid);
          List<Long> mine = new ArrayList<>();
          for (int i = 0; i < ops; i++) {
            int op = r.nextInt(10);
            String name;
            try {
              if (op < 6 || mine.isEmpty()) {
                final long k = ((long) tid << 32) | i;
                final boolean viaSql = op % 2 == 0;
                name = viaSql ? "insSQL" : "insJ";
                db.transaction(() -> {
                  if (viaSql) db.command("sql", "INSERT INTO " + t + " SET k = ?, p = ?", k, "x".repeat(50));
                  else db.newVertex(t).set("k", k).set("p", "x".repeat(50)).save();
                }, false, 1000);
                mine.add(k);
                alive.add(k);
              } else {
                final long k = mine.remove(r.nextInt(mine.size()));
                final boolean viaSql = op % 2 == 0;
                name = viaSql ? "delSQL" : "delJ";
                long[] c = new long[1];
                db.transaction(() -> {
                  if (viaSql) { try (ResultSet rs = db.command("sql", "DELETE FROM " + t + " WHERE k = ?", k)) { c[0] = ((Number) rs.next().getProperty("count")).longValue(); } }
                  else { c[0] = 0; var cur = db.lookupByKey(t, "k", k); while (cur.hasNext()) { cur.next().asVertex().delete(); c[0]++; } }
                }, false, 1000);
                if (c[0] != 1) { name += " count=" + c[0]; }
                alive.remove(k);
              }
              outcomes.computeIfAbsent(name, z -> new AtomicLong()).incrementAndGet();
            } catch (Exception e) {
              outcomes.computeIfAbsent("error " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0], z -> new AtomicLong()).incrementAndGet();
            }
          }
        }));
      }
      for (Future<?> fu : fs) fu.get(20, TimeUnit.MINUTES);
      ex.shutdown();
      // verify
      Set<Long> scan = new HashSet<>();
      Map<Integer, Long> perBucketScan = new HashMap<>();
      long dupScan = 0, misplaced = 0;
      List<Bucket> buckets = db.getSchema().getType(t).getBuckets(false);
      Iterator<? extends Identifiable> it = db.iterateType(t, true);
      while (it.hasNext()) {
        Identifiable id = it.next();
        long k = id.asVertex().getLong("k");
        if (!scan.add(k)) dupScan++;
        perBucketScan.merge(id.getIdentity().getBucketId(), 1L, Long::sum);
        if (strategy.startsWith("partitioned")) {
          int expectedIdx = (Long.valueOf(k).hashCode() & 0x7fffffff) % buckets.size();
          if (buckets.get(expectedIdx).getFileId() != id.getIdentity().getBucketId()) misplaced++;
        }
      }
      long bucketCountSum = 0, bucketMismatch = 0;
      for (Bucket b : buckets) {
        long c = db.countBucket(b.getName());
        bucketCountSum += c;
        if (c != perBucketScan.getOrDefault(b.getFileId(), 0L)) bucketMismatch++;
      }
      long ct = db.countType(t, true), sql;
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM " + t)) { sql = ((Number) rs.next().getProperty("c")).longValue(); }
      long lookupBad = 0, cyBad = 0, n = 0;
      for (long k : alive) {
        if (n++ > 3000) break;
        long c; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM " + t + " WHERE k = ?", k)) { c = ((Number) rs.next().getProperty("c")).longValue(); }
        if (c != 1) lookupBad++;
        long cc; try (ResultSet rs = db.query("opencypher", "MATCH (x:" + t + " {k: $k}) RETURN count(x) AS c", Map.of("k", k))) { cc = ((Number) rs.next().getProperty("c")).longValue(); }
        if (cc != 1) cyBad++;
      }
      Set<Long> missing = new HashSet<>(alive); missing.removeAll(scan);
      Set<Long> extra = new HashSet<>(scan); extra.removeAll(alive);
      boolean ok = missing.isEmpty() && extra.isEmpty() && dupScan == 0 && ct == scan.size() && sql == scan.size() && bucketCountSum == scan.size() && bucketMismatch == 0 && misplaced == 0 && lookupBad == 0 && cyBad == 0;
      allOk &= ok;
      System.out.println("RESULT " + strategy + ": model=" + alive.size() + " scan=" + scan.size() + " missing=" + missing.size() + " extra=" + extra.size() + " dupScan=" + dupScan
          + " countType=" + ct + " sql=" + sql + " bucketSum=" + bucketCountSum + " bucketMismatch=" + bucketMismatch + " misplaced=" + misplaced + " sqlLookupBad=" + lookupBad + " cypherLookupBad=" + cyBad
          + " buckets-used=" + perBucketScan.size() + (ok ? " OK" : " FAIL"));
      System.out.println("   outcomes " + new TreeMap<>(outcomes));
    }
    System.out.println("RESULT all " + (allOk ? "OK" : "FAIL"));
    db.close();
  }
}
