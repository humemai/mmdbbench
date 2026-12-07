import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.engine.PageManager;
import com.arcadedb.exception.NeedRetryException;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * Concurrency scaling of the interactive operations the benchmark times, 1, 2, and 4 client threads in one JVM,
 * thread counts interleaved round by round (round r runs them in the order rotated by r + rotation).
 * Graph lane (GraphScale's data and the published openCypher text with literal ids): point, hop1, hop2, hop3f,
 * write, update, delete. Documents lane (DocsScale's Crud/Part/OrderNew and the published SQL with parameters):
 * read, insert, update, delete, new_order. Every thread runs the same number of operations per measurement, so
 * ops/s compares directly. Writes run in database.transaction(block, false, ATTEMPTS) (the engine's retry, default
 * backoff) or, with retry=immediate, begin/commit retried at once; failed attempts and give-ups are counted.
 * args: db lane(graph|docs) size rounds rotation retry(engine100|engine3|immediate) [ops csv]
 */
public class ScaleMix {
  static final String POINT = "MATCH (p:Person) WHERE p.id = %d RETURN p.name AS name, p.age AS age";
  static final String HOP1 = "MATCH (p:Person)-[:KNOWS]->(f:Person) WHERE p.id = %d RETURN count(f) AS n, avg(f.age) AS a";
  static final String HOP2 = "MATCH (p:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(fof:Person) WHERE p.id = %d RETURN count(DISTINCT fof) AS n";
  static final String HOP3F = "MATCH (p:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(x:Person) "
      + "WHERE p.id = %d AND x.age > 30 RETURN count(DISTINCT x) AS n";
  static final String WRITE = "MATCH (p:Person) WHERE p.id = %d CREATE (q:Person {id: %d, name: 'w%d', age: 33, city: 'city_0'}) "
      + "CREATE (p)-[:KNOWS {since: 2026}]->(q)";
  static final String UPDATE = "MATCH (q:Person) WHERE q.id = %d SET q.age = 44";
  static final String DELETE = "MATCH (q:Person) WHERE q.id = %d DETACH DELETE q";

  static Database db;
  static int size;
  static String retry;
  static long parts;

  public static void main(String[] a) throws Exception {
    String lane = a[1];
    size = Integer.parseInt(a[2]);
    int rounds = Integer.parseInt(a[3]), rot = Integer.parseInt(a[4]);
    retry = a[5];
    Set<String> only = a.length > 6 ? new HashSet<>(Arrays.asList(a[6].split(","))) : null;
    System.out.printf("ENGINE %s JVM %s cores %d lane %s size %d rounds %d rotation %d retry %s%n", com.arcadedb.Constants.getVersion(),
        System.getProperty("java.version"), Runtime.getRuntime().availableProcessors(), lane, size, rounds, rot, retry);
    db = new DatabaseFactory(a[0]).create();
    if (lane.equals("graph")) loadGraph(); else loadDocs();
    int[] threadCounts = { 1, 2, 4 };
    List<String> ops = lane.equals("graph") ? List.of("point", "hop1", "hop2", "hop3f", "write", "update", "delete")
        : List.of("read", "insert", "update", "delete", "new_order");
    // read warm-up, one thread, before the first round
    for (String op : ops) if (!isWrite(op) && (only == null || only.contains(op))) measure(lane, op, 1, 1000, -1, true);
    for (int r = 0; r < rounds; r++) {
      for (int j = 0; j < 3; j++) {
        int T = threadCounts[(r + rot + j) % 3];
        // reads, then the write chain write -> update -> delete on the records this measurement wrote
        for (String op : ops) {
          if (only != null && !only.contains(op)) continue;
          int n = switch (op) { case "point", "read" -> 3000; case "hop1" -> 2000; case "hop2" -> 600; case "hop3f" -> 100; default -> 1500; };
          measure(lane, op, T, n, r, false);
        }
      }
    }
    db.close();
  }

  static boolean isWrite(String op) {
    return Set.of("write", "insert", "update", "delete", "new_order").contains(op);
  }

  static void loadGraph() {
    for (String ddl : new String[] { "CREATE VERTEX TYPE Person", "CREATE PROPERTY Person.id LONG", "CREATE PROPERTY Person.name STRING",
        "CREATE PROPERTY Person.age INTEGER", "CREATE PROPERTY Person.city STRING", "CREATE INDEX ON Person (id) UNIQUE",
        "CREATE EDGE TYPE KNOWS", "CREATE PROPERTY KNOWS.since INTEGER" })
      db.command("sql", ddl);
    SplittableRandom r = new SplittableRandom(20260708);
    RID[] rids = new RID[size];
    long t0 = System.nanoTime();
    db.begin();
    for (int i = 0; i < size; i++) {
      MutableVertex v = db.newVertex("Person").set("id", (long) i).set("name", "person_" + i).set("age", 18 + r.nextInt(73))
          .set("city", "city_" + r.nextInt(100));
      v.save();
      rids[i] = v.getIdentity();
      if ((i + 1) % 10_000 == 0) { db.commit(); db.begin(); }
    }
    db.commit();
    long edges = 0;
    SplittableRandom re = new SplittableRandom(20260709);
    db.begin();
    for (int src = 0; src < size; src++) {
      double u = 1.0 - re.nextDouble();
      int outDeg = (int) Math.min(1000, Math.max(1, (int) Math.pow(u, -1.0 / 1.16)));
      int fill = Math.max(0, re.nextInt(39) - outDeg);
      Vertex sv = rids[src].asVertex();
      HashSet<Integer> seen = new HashSet<>();
      for (int k = 0; k < outDeg + fill; k++) {
        int dst = re.nextInt(size);
        if (dst != src && seen.add(dst)) {
          sv.newEdge("KNOWS", rids[dst], "since", 1990 + re.nextInt(37));
          if (++edges % 10_000 == 0) { db.commit(); db.begin(); sv = rids[src].asVertex(); }
        }
      }
    }
    db.commit();
    System.out.printf("LOAD graph persons=%d edges=%d s=%.1f%n", size, edges, (System.nanoTime() - t0) / 1e9);
  }

  static void loadDocs() {
    db.command("sql", "CREATE DOCUMENT TYPE Part");
    db.command("sql", "CREATE PROPERTY Part.p_partkey LONG");
    db.command("sql", "CREATE INDEX ON Part (p_partkey) UNIQUE");
    db.command("sql", "CREATE DOCUMENT TYPE OrderNew");
    db.command("sql", "CREATE PROPERTY OrderNew.okey LONG");
    db.command("sql", "CREATE INDEX ON OrderNew (okey) UNIQUE");
    db.command("sql", "CREATE DOCUMENT TYPE Crud");
    db.command("sql", "CREATE PROPERTY Crud.ckey LONG");
    db.command("sql", "CREATE INDEX ON Crud (ckey) UNIQUE");
    long t0 = System.nanoTime();
    parts = Math.max(1000, size / 30);
    db.begin();
    for (long p = 1; p <= parts; p++) {
      db.newDocument("Part").set("p_partkey", p).set("p_retailprice", 900 + p % 1000).set("stock", 1_000_000).save();
      if (p % 10_000 == 0) { db.commit(); db.begin(); }
    }
    for (long c = 0; c < size; c++) {
      db.newDocument("Crud").set("ckey", c).set("pkey", c % parts).set("qty", 1).set("price", 9.99).save();
      if ((c + 1) % 10_000 == 0) { db.commit(); db.begin(); }
    }
    db.commit();
    System.out.printf("LOAD docs crud=%d parts=%d s=%.1f%n", size, parts, (System.nanoTime() - t0) / 1e9);
  }

  interface Body { void run() throws Exception; }

  /** one logical write; returns the failed attempts (or -1 - failed when it gave up). */
  static int tx(Body b) {
    if (retry.equals("immediate")) {
      for (int fails = 0; ; fails++) {
        db.begin();
        try {
          b.run();
          db.commit();
          return fails;
        } catch (NeedRetryException e) {
          if (db.isTransactionActive()) db.rollback();
          if (fails >= 5000) return -1 - fails;
        } catch (Exception e) {
          if (db.isTransactionActive()) db.rollback();
          throw new RuntimeException(e);
        }
      }
    }
    int max = retry.equals("engine3") ? 3 : 100;
    int[] att = new int[1];
    try {
      db.transaction(() -> {
        att[0]++;
        try { b.run(); } catch (RuntimeException e) { throw e; } catch (Exception e) { throw new RuntimeException(e); }
      }, false, max);
      return att[0] - 1;
    } catch (NeedRetryException e) {
      return -1 - att[0];
    }
  }

  static final AtomicLong idSeq = new AtomicLong(1_000_000_000L);
  // per (T, round): the ids each thread wrote, so update/delete act on them
  static long[][] written;

  static void measure(String lane, String op, int T, int n, int round, boolean warm) throws Exception {
    double[] lat = new double[T * n];
    AtomicLong failed = new AtomicLong(), gaveUp = new AtomicLong();
    AtomicInteger maxStreak = new AtomicInteger();
    if (op.equals("write") || op.equals("insert")) {
      written = new long[T][n];
      for (int t = 0; t < T; t++) for (int i = 0; i < n; i++) written[t][i] = idSeq.getAndIncrement();
    }
    if (op.equals("new_order")) {
      written = new long[T][n];
      for (int t = 0; t < T; t++) for (int i = 0; i < n; i++) written[t][i] = idSeq.getAndIncrement();
    }
    var s0 = PageManager.INSTANCE.getStats();
    long gc0 = gcCount();
    ExecutorService ex = Executors.newFixedThreadPool(T);
    List<Future<?>> fs = new ArrayList<>();
    CountDownLatch go = new CountDownLatch(1);
    for (int t = 0; t < T; t++) {
      final int tt = t;
      fs.add(ex.submit(() -> {
        SplittableRandom r = new SplittableRandom(1000L * round + 17L * tt + op.hashCode() + T * 7919L);
        go.await();
        for (int i = 0; i < n; i++) {
          long s = System.nanoTime();
          int f = 0;
          final int ii = i;
          switch (op) {
            case "point" -> drain(db.query("opencypher", String.format(POINT, r.nextInt(size))));
            case "hop1" -> drain(db.query("opencypher", String.format(HOP1, r.nextInt(size))));
            case "hop2" -> drain(db.query("opencypher", String.format(HOP2, r.nextInt(size))));
            case "hop3f" -> drain(db.query("opencypher", String.format(HOP3F, r.nextInt(size))));
            case "read" -> drain(db.query("sql", "SELECT ckey, pkey, qty FROM Crud WHERE ckey=:c", Map.of("c", r.nextLong(size))));
            case "write" -> {
              long id = written[tt][ii];
              int src = r.nextInt(size);
              f = tx(() -> db.command("opencypher", String.format(WRITE, src, id, id)));
            }
            case "update" -> {
              long id = written[tt][ii];
              f = lane.equals("graph") ? tx(() -> db.command("opencypher", String.format(UPDATE, id)))
                  : tx(() -> db.command("sql", "UPDATE Crud SET qty = 2 WHERE ckey=:c", Map.of("c", id)));
            }
            case "delete" -> {
              long id = written[tt][ii];
              f = lane.equals("graph") ? tx(() -> db.command("opencypher", String.format(DELETE, id)))
                  : tx(() -> db.command("sql", "DELETE FROM Crud WHERE ckey=:c", Map.of("c", id)));
            }
            case "insert" -> {
              long id = written[tt][ii];
              f = tx(() -> db.command("sql", "INSERT INTO Crud SET ckey=:c, pkey=:p, qty=1, price=9.99", Map.of("c", id, "p", id % parts)));
            }
            case "new_order" -> {
              long o = written[tt][ii];
              long pk = 1 + (o * 7919) % parts;
              f = tx(() -> {
                drain(db.query("sql", "SELECT p_retailprice, stock FROM Part WHERE p_partkey=:k", Map.of("k", pk)));
                db.command("sql", "INSERT INTO OrderNew SET okey=:o, pkey=:p, qty=1, paid=0", Map.of("o", o, "p", pk));
                db.command("sql", "UPDATE Part SET stock = stock - 1 WHERE p_partkey=:k", Map.of("k", pk));
              });
            }
            default -> throw new IllegalArgumentException(op);
          }
          lat[tt * n + i] = (System.nanoTime() - s) / 1e3;
          if (f < 0) { gaveUp.incrementAndGet(); f = -1 - f; }
          failed.addAndGet(f);
          maxStreak.accumulateAndGet(f, Math::max);
        }
        return null;
      }));
    }
    long start = System.nanoTime();
    go.countDown();
    try {
      for (Future<?> fu : fs) fu.get();
    } finally {
      ex.shutdownNow();
    }
    double wall = (System.nanoTime() - start) / 1e9;
    var s1 = PageManager.INSTANCE.getStats();
    long gcs = gcCount() - gc0;
    Arrays.sort(lat);
    long over100 = Arrays.stream(lat).filter(x -> x > 100_000).count(), over500 = Arrays.stream(lat).filter(x -> x > 500_000).count();
    System.out.printf("%s lane=%s op=%s threads=%d round=%d ops=%d ops/s=%.1f p50_us=%.1f p99_us=%.1f max_ms=%.1f over100ms=%d over500ms=%d failed_attempts=%d gave_up=%d "
            + "longest_streak=%d gcs=%d stats_cme=%d stats_slot_merges=%d stats_edge_append_merges=%d%n",
        warm ? "WARM" : "RES", lane, op, T, round, T * n, T * n / wall, lat[lat.length / 2], lat[(int) (lat.length * 0.99)],
        lat[lat.length - 1] / 1e3, over100, over500, failed.get(), gaveUp.get(), maxStreak.get(), gcs,
        s1.concurrentModificationExceptions - s0.concurrentModificationExceptions, s1.txPageSlotMerges - s0.txPageSlotMerges,
        s1.edgeAppendMerges - s0.edgeAppendMerges);
  }

  static void drain(ResultSet rs) {
    while (rs.hasNext()) rs.next().toMap();
    rs.close();
  }

  static long gcCount() {
    long n = 0;
    for (var g : java.lang.management.ManagementFactory.getGarbageCollectorMXBeans()) n += Math.max(0, g.getCollectionCount());
    return n;
  }
}
