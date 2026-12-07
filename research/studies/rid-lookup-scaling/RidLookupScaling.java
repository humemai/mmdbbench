import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.*;
import java.lang.management.ManagementFactory;
import java.util.*;
import java.util.concurrent.CountDownLatch;

/**
 * Record lookups by RID from several threads at once. Part 1 calls Database.lookupByRID directly: K threads each take a
 * slice of the same stream of vertex RIDs (each vertex D times in a row, the order an edge scan meets them) and read one
 * property; wall time, process CPU over wall ("cores"), lookups per second and CPU per lookup, for K = 1..cpus. Part 2
 * runs the SQL that meets it, an aggregate over the edge type that reads a property of the out vertex (@out.id), with
 * arcadedb.queryParallelScan on and off, next to a control that groups by the edge's own @out and looks nothing up.
 *
 *   java RidLookupScaling <dbDir> <vertices> <outDegree>
 */
public class RidLookupScaling {
  static final int RUNS = Integer.getInteger("runs", 3);
  static final com.sun.management.OperatingSystemMXBean MX = (com.sun.management.OperatingSystemMXBean) ManagementFactory.getOperatingSystemMXBean();

  public static void main(String[] args) throws Exception {
    final int n = Integer.parseInt(args[1]), d = Integer.parseInt(args[2]);
    final int cpus = Runtime.getRuntime().availableProcessors();
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", cpus " + cpus + ", " + n + " vertices, out-degree " + d);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    for (String ddl : new String[] { "CREATE VERTEX TYPE Person", "CREATE PROPERTY Person.id LONG", "CREATE PROPERTY Person.city STRING",
        "CREATE EDGE TYPE KNOWS" })
      db.command("sql", ddl);
    final Random r = new Random(79);
    final RID[] rids = new RID[n];
    db.begin();
    for (int i = 0; i < n; i++) {
      final MutableVertex v = db.newVertex("Person").set("id", (long) i, "city", "c" + r.nextInt(100));
      v.save();
      rids[i] = v.getIdentity();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.begin();
    int e = 0;
    for (int i = 0; i < n; i++)
      for (int k = 0; k < d; k++) {
        rids[i].asVertex().newEdge("KNOWS", rids[r.nextInt(n)]);
        if (++e % 10_000 == 0) {
          db.commit();
          db.begin();
        }
      }
    db.commit();

    // -Dnolock=true: the experiment, not a fix. Turn the database's lock off (RWLockContext.setLockingEnabled, protected)
    // for this read-only phase, to see whether the lock is what stops the lookups from scaling
    if (Boolean.getBoolean("nolock")) {
      final Object local = db instanceof com.arcadedb.utility.RWLockContext ? db : ((DatabaseInternal) db).getEmbedded();
      final java.lang.reflect.Method m = com.arcadedb.utility.RWLockContext.class.getDeclaredMethod("setLockingEnabled", boolean.class);
      m.setAccessible(true);
      m.invoke(local, false);
      System.out.println("RESULT database lock DISABLED on " + local.getClass().getSimpleName() + " (experiment)");
    }

    // Part 1: Database.lookupByRID from K threads
    final int total = n * d;
    final List<Integer> ks = new ArrayList<>();
    for (int k = 1; k < cpus; k *= 2)
      ks.add(k);
    ks.add(cpus);
    for (int k : ks) {
      lookups(db, rids, d, total, k); // warm
      final double[] ms = new double[RUNS];
      long cpu = 0;
      long sum = 0;
      for (int i = 0; i < RUNS; i++) {
        final long c0 = MX.getProcessCpuTime(), w0 = System.nanoTime();
        sum = lookups(db, rids, d, total, k);
        ms[i] = (System.nanoTime() - w0) / 1e6;
        cpu += MX.getProcessCpuTime() - c0;
      }
      Arrays.sort(ms);
      final double wall = Arrays.stream(ms).sum();
      System.out.printf("RESULT lookupByRID  %2d threads  p50 %8.1f ms  %5.1f cores  %6.2f M lookups/s  %6.2f us CPU per lookup  checksum %d%n", k,
          ms[RUNS / 2], cpu / 1e6 / wall, total / ms[RUNS / 2] / 1e3, cpu / 1e3 / ((double) total * RUNS), sum);
    }

    // Part 2: the SQL, parallel scan on and off
    final String[][] qs = { { "@out.id", "SELECT @out.id AS id, count(*) AS d FROM KNOWS GROUP BY @out.id ORDER BY d DESC, id ASC LIMIT 10" },
        { "@out (no lookup)", "SELECT @out AS o, count(*) AS d FROM KNOWS GROUP BY @out ORDER BY d DESC LIMIT 10" } };
    for (String[] q : qs)
      for (boolean parallel : new boolean[] { false, true }) {
        db.getConfiguration().setValue(GlobalConfiguration.QUERY_PARALLEL_SCAN, parallel);
        double sum = run(db, q[1]);
        final double[] ms = new double[RUNS];
        final long c0 = MX.getProcessCpuTime(), w0 = System.nanoTime();
        for (int i = 0; i < RUNS; i++) {
          final long s = System.nanoTime();
          sum = run(db, q[1]);
          ms[i] = (System.nanoTime() - s) / 1e6;
        }
        final double cores = (MX.getProcessCpuTime() - c0) / (double) (System.nanoTime() - w0);
        Arrays.sort(ms);
        System.out.printf("RESULT SQL GROUP BY %-17s parallel scan %-5s p50 %8.1f ms  %5.1f cores  checksum %.0f%n", q[0], parallel, ms[RUNS / 2],
            cores, sum);
      }
    // the same question in openCypher, which expands from each vertex on the calling thread
    final String cy = "MATCH (p:Person)-[:KNOWS]->(:Person) RETURN p.id AS id, count(*) AS d ORDER BY d DESC, id ASC LIMIT 10";
    double sum = run(db, cy);
    final double[] ms = new double[RUNS];
    final long c0 = MX.getProcessCpuTime(), w0 = System.nanoTime();
    for (int i = 0; i < RUNS; i++) {
      final long s = System.nanoTime();
      sum = run(db, cy);
      ms[i] = (System.nanoTime() - s) / 1e6;
    }
    final double cores = (MX.getProcessCpuTime() - c0) / (double) (System.nanoTime() - w0);
    Arrays.sort(ms);
    System.out.printf("RESULT Cypher MATCH (p)-[:KNOWS]->() count by p.id          p50 %8.1f ms  %5.1f cores  checksum %.0f%n", ms[RUNS / 2], cores, sum);
    db.close();
  }

  static long lookups(Database db, RID[] rids, int d, int total, int k) throws InterruptedException {
    final long[] sums = new long[k];
    final CountDownLatch start = new CountDownLatch(1), done = new CountDownLatch(k);
    for (int t = 0; t < k; t++) {
      final int from = (int) ((long) total * t / k), to = (int) ((long) total * (t + 1) / k), slot = t;
      new Thread(() -> {
        try {
          DatabaseContext.INSTANCE.init((DatabaseInternal) db);
          start.await();
          long s = 0;
          for (int i = from; i < to; i++)
            s += ((Document) db.lookupByRID(rids[i / d], true)).getLong("id");
          sums[slot] = s;
        } catch (InterruptedException ie) {
          Thread.currentThread().interrupt();
        } finally {
          done.countDown();
        }
      }).start();
    }
    start.countDown();
    done.await();
    return Arrays.stream(sums).sum();
  }

  static double run(Database db, String q) {
    double s = 0;
    try (ResultSet rs = db.query(q.startsWith("MATCH") ? "opencypher" : "sql", q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        for (String p : r.getPropertyNames())
          if (r.getProperty(p) instanceof Number num)
            s += num.doubleValue();
      }
    }
    return s;
  }
}
