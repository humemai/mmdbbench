import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.*;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * The database lock under mixed load: K reader threads (lookupByRID, an indexed SQL count, a Cypher match, a parallel
 * SQL aggregate) run while the main thread does schema changes that take the exclusive lock (CREATE PROPERTY, CREATE
 * INDEX, DROP INDEX) and committed writes, then closes the database with the readers stopped. A watchdog dumps every
 * thread and exits if anything stays stuck past the deadline. Prints operations, exceptions by class, and the slowest
 * schema change.
 *
 *   java LockStress <dbDir> <vertices> <readers> <rounds>
 */
public class LockStress {
  public static void main(String[] args) throws Exception {
    final int n = Integer.parseInt(args[1]), k = Integer.parseInt(args[2]), rounds = Integer.parseInt(args[3]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", " + n + " vertices, " + k + " readers, " + rounds + " rounds");
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE PROPERTY Person.id LONG");
    db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
    final RID[] rids = new RID[n];
    db.begin();
    for (int i = 0; i < n; i++) {
      final MutableVertex v = db.newVertex("Person").set("id", (long) i);
      v.save();
      rids[i] = v.getIdentity();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();

    final long deadline = System.nanoTime() + 300_000_000_000L;
    final Thread watchdog = new Thread(() -> {
      while (System.nanoTime() < deadline)
        try {
          Thread.sleep(500);
        } catch (InterruptedException e) {
          return;
        }
      System.out.println("RESULT STUCK past the deadline; thread dump:");
      for (ThreadInfo ti : ManagementFactory.getThreadMXBean().dumpAllThreads(true, true))
        System.out.print(ti);
      System.out.flush();
      Runtime.getRuntime().halt(2);
    });
    watchdog.setDaemon(true);
    watchdog.start();

    final AtomicBoolean stop = new AtomicBoolean();
    final AtomicLong ops = new AtomicLong();
    final ConcurrentHashMap<String, AtomicLong> errors = new ConcurrentHashMap<>();
    final List<Thread> readers = new ArrayList<>();
    for (int t = 0; t < k; t++) {
      final int seed = t;
      final Thread th = new Thread(() -> {
        DatabaseContext.INSTANCE.init((DatabaseInternal) db);
        final Random r = new Random(seed);
        while (!stop.get()) {
          try {
            switch (r.nextInt(4)) {
            case 0 -> {
              for (int i = 0; i < 1000; i++)
                ((Document) db.lookupByRID(rids[r.nextInt(n)], true)).getLong("id");
            }
            case 1 -> {
              try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM Person WHERE id < ?", (long) r.nextInt(n))) {
                rs.next();
              }
            }
            case 2 -> {
              try (ResultSet rs = db.query("opencypher", "MATCH (p:Person) WHERE p.id = $id RETURN p.id AS id", Map.of("id", (long) r.nextInt(n)))) {
                while (rs.hasNext())
                  rs.next();
              }
            }
            default -> {
              try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM Person WHERE id % 7 = 0")) {
                rs.next();
              }
            }
            }
            ops.incrementAndGet();
          } catch (Throwable e) {
            final String key = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
            if (errors.computeIfAbsent(key, x -> new AtomicLong()).incrementAndGet() == 1) {
              final StringBuilder b = new StringBuilder("RESULT first stack of " + key + "\n");
              for (StackTraceElement el : e.getStackTrace())
                if (b.length() < 4000)
                  b.append("RESULT   at ").append(el).append('\n');
              System.out.print(b);
            }
          }
        }
      }, "reader-" + t);
      readers.add(th);
      th.start();
    }

    long slowest = 0;
    String slowestWhat = "";
    final long w0 = System.nanoTime();
    for (int i = 0; i < rounds; i++) {
      final String[] ddl = { "CREATE PROPERTY Person.p" + i + " LONG", "CREATE INDEX ON Person (p" + i + ") NOTUNIQUE", null,
          "DROP INDEX `Person[p" + i + "]`" };
      for (String s : ddl) {
        final long s0 = System.nanoTime();
        try {
          if (s == null) {
            final int base = n + i * 100;
            db.transaction(() -> {
              for (int j = 0; j < 100; j++)
                db.newVertex("Person").set("id", (long) (base + j)).save();
            });
          } else
            db.command("sql", s);
        } catch (Throwable e) {
          errors.computeIfAbsent("writer " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0], x -> new AtomicLong())
              .incrementAndGet();
        }
        final long took = System.nanoTime() - s0;
        if (took > slowest) {
          slowest = took;
          slowestWhat = s == null ? "insert 100" : s;
        }
      }
    }
    final long w1 = System.nanoTime();
    stop.set(true);
    for (Thread th : readers)
      th.join(60_000);
    final long c0 = System.nanoTime();
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM Person")) {
      System.out.printf("RESULT final count %d (expected %d)%n", rs.next().<Number>getProperty("c").longValue(), n + rounds * 100L);
    }
    db.close();
    System.out.printf("RESULT %d rounds of schema changes and writes in %.1f s beside %d reader operations; slowest: %s %.1f ms; close %.1f ms%n",
        rounds, (w1 - w0) / 1e9, ops.get(), slowestWhat, slowest / 1e6, (System.nanoTime() - c0) / 1e6);
    if (errors.isEmpty())
      System.out.println("RESULT no exceptions");
    else
      errors.forEach((e, c) -> System.out.println("RESULT exception x" + c.get() + " " + e));
  }
}
