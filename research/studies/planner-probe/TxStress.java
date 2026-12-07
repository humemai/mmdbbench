import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * Concurrency stress for scans inside transactions (ArcadeData/arcadedb#8775, PR #8779). N vertices of type E,
 * grp uniform in [0, 100), no index; the filtered count of grp = 5 starts at BASE. For SECONDS, at once:
 *   readers      begin(), count grp = 5 (SQL or Cypher, alternating), rollback: BASE <= n <= BASE + committed
 *   writers      begin(), insert one grp = 5 vertex, count in the same transaction, then commit (half) or rollback:
 *                n must count the transaction's own row: BASE + 1 <= n <= BASE + committed + 1
 *   midscan      begin(), stream SELECT FROM E WHERE grp = 5, insert one grp = 5 vertex after the first 100 rows,
 *                keep streaming, rollback: BASE <= rows <= BASE + committed + 1, and the scan must end
 * `committed` is read after the query for the upper bound and before it for nothing (it only grows). Every query
 * runs under a watchdog: one that takes longer than HANG_S is reported as a hang. More threads than cores on
 * purpose, so the parallel scan's pool saturates.
 *
 *   java TxStress <dbDir> <n> <readers> <writers> <midscan> <seconds>
 */
public class TxStress {
  static final int HANG_S = 120;

  public static void main(String[] a) throws Exception {
    final int n = Integer.parseInt(a[1]), readers = Integer.parseInt(a[2]), writers = Integer.parseInt(a[3]),
        midscan = Integer.parseInt(a[4]), seconds = Integer.parseInt(a[5]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n + ", cpus " + Runtime.getRuntime().availableProcessors()
        + ", threads " + readers + " readers / " + writers + " writers / " + midscan + " midscan, " + seconds + " s");
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE E");
    db.command("sql", "CREATE PROPERTY E.grp INTEGER");
    final Random rnd = new Random(7);
    long base0 = 0;
    db.begin();
    for (int i = 0; i < n; i++) {
      final int g = rnd.nextInt(100);
      if (g == 5)
        base0++;
      db.newVertex("E").set("grp", g).save();
      if ((i + 1) % 20_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final long base = base0;
    final AtomicLong committed = new AtomicLong();
    // A commit becomes visible before commit() returns, so a commit in flight counts toward the upper bound: a writer
    // raises `inflight` before commit() and moves it into `committed` after (an earlier version of this test bounded by
    // `committed` alone and reported its own race as five off-by-one violations per run)
    final AtomicLong inflight = new AtomicLong();
    final AtomicLong violations = new AtomicLong(), hangs = new AtomicLong(), errors = new AtomicLong();
    final Map<String, LongAdder> ops = new ConcurrentHashMap<>();
    final Map<String, AtomicLong> maxMs = new ConcurrentHashMap<>();
    final List<String> samples = Collections.synchronizedList(new ArrayList<>());
    final AtomicBoolean stop = new AtomicBoolean();
    final ExecutorService watch = Executors.newCachedThreadPool();
    final String[] qs = { "sql", "SELECT count(*) AS n FROM E WHERE grp = 5", "opencypher", "MATCH (e:E) WHERE e.grp = 5 RETURN count(*) AS n" };

    final List<Thread> threads = new ArrayList<>();
    final int total = readers + writers + midscan;
    for (int t = 0; t < total; t++) {
      final String role = t < readers ? "reader" : t < readers + writers ? "writer" : "midscan";
      final int id = t;
      threads.add(new Thread(() -> {
        int it = 0;
        while (!stop.get()) {
          final int k = (id + it++) % 2;
          final long t0 = System.nanoTime();
          final Future<String> fut = watch.submit(() -> {
            switch (role) {
            case "reader" -> {
              db.begin();
              try (ResultSet rs = db.query(qs[2 * k], qs[2 * k + 1])) {
                final long got = ((Number) rs.next().getProperty("n")).longValue();
                final long hi = base + committed.get() + inflight.get();
                if (got < base || got > hi)
                  return "reader " + qs[2 * k] + " count " + got + " outside [" + base + ", " + hi + "]";
              } finally {
                db.rollback();
              }
            }
            case "writer" -> {
              db.begin();
              boolean commit = false;
              try {
                db.newVertex("E").set("grp", 5).save();
                try (ResultSet rs = db.query(qs[2 * k], qs[2 * k + 1])) {
                  final long got = ((Number) rs.next().getProperty("n")).longValue();
                  final long hi = base + committed.get() + inflight.get() + 1;
                  if (got < base + 1 || got > hi)
                    return "writer " + qs[2 * k] + " count " + got + " outside [" + (base + 1) + ", " + hi + "] (own row not counted?)";
                }
                commit = ThreadLocalRandom.current().nextBoolean();
              } finally {
                if (commit) {
                  inflight.incrementAndGet();
                  try {
                    db.commit();
                    committed.incrementAndGet();
                  } finally {
                    inflight.decrementAndGet();
                  }
                } else
                  db.rollback();
              }
            }
            default -> {
              db.begin();
              try (ResultSet rs = db.query("sql", "SELECT FROM E WHERE grp = 5")) {
                long rows = 0;
                while (rs.hasNext()) {
                  rs.next();
                  if (++rows == 100)
                    db.newVertex("E").set("grp", 5).save();
                }
                final long hi = base + committed.get() + inflight.get() + 1;
                if (rows < base || rows > hi)
                  return "midscan rows " + rows + " outside [" + base + ", " + hi + "]";
              } finally {
                db.rollback();
              }
            }
            }
            return null;
          });
          try {
            final String bad = fut.get(HANG_S, TimeUnit.SECONDS);
            if (bad != null) {
              violations.incrementAndGet();
              if (samples.size() < 10)
                samples.add(bad);
            }
          } catch (TimeoutException e) {
            hangs.incrementAndGet();
            if (samples.size() < 10)
              samples.add(role + " " + qs[2 * k] + " ran over " + HANG_S + " s");
            fut.cancel(true);
          } catch (ExecutionException e) {
            errors.incrementAndGet();
            if (samples.size() < 10)
              samples.add(role + " " + e.getCause().getClass().getSimpleName() + ": " + String.valueOf(e.getCause().getMessage()).split("\n")[0]);
          } catch (InterruptedException e) {
            return;
          }
          final long ms = (System.nanoTime() - t0) / 1_000_000;
          final String key = role + " " + qs[2 * k];
          ops.computeIfAbsent(key, x -> new LongAdder()).increment();
          maxMs.computeIfAbsent(key, x -> new AtomicLong()).accumulateAndGet(ms, Math::max);
        }
      }, "stress-" + role + "-" + t));
    }
    threads.forEach(Thread::start);
    Thread.sleep(seconds * 1000L);
    stop.set(true);
    for (Thread t : threads)
      t.join(TimeUnit.SECONDS.toMillis(HANG_S + 10));
    final long alive = threads.stream().filter(Thread::isAlive).count();
    watch.shutdownNow();
    new TreeMap<>(ops).forEach((k, v) -> System.out.printf("%nRESULT %-34s %7d ops, max %7d ms%n", k, v.sum(), maxMs.get(k).get()));
    System.out.printf("%nRESULT committed writes %d, violations %d, hangs %d, errors %d, threads still alive %d%n", committed.get(),
        violations.get(), hangs.get(), errors.get(), alive);
    samples.forEach(s -> System.out.println("\nRESULT   sample: " + s));
    if (alive == 0)
      db.close();
    System.exit(0);
  }
}
