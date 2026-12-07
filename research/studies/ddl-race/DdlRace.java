import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * SQL queries planned while another thread creates and drops an index on the same type. 8 threads run
 * SELECT count(*) FROM Person WHERE id < ? (id has its own UNIQUE index; the query never touches the other property),
 * while the main thread repeats CREATE PROPERTY Person.pN, CREATE INDEX ON Person (pN), DROP INDEX Person[pN]. Prints
 * the queries run and the ones that failed, by exception.
 *
 *   java DdlRace <dbDir> <rounds>
 */
public class DdlRace {
  static final boolean CYPHER = "cypher".equals(System.getProperty("lang"));
  static final boolean SHAPES = Boolean.getBoolean("shapes");
  public static void main(String[] args) throws Exception {
    final int rounds = Integer.parseInt(args[1]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", " + rounds + " rounds, " + (CYPHER ? "openCypher" : "SQL") + " readers");
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE PROPERTY Person.id LONG");
    db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
    db.transaction(() -> {
      for (long i = 0; i < 10_000; i++)
        db.newVertex("Person").set("id", i).save();
    });

    final AtomicBoolean stop = new AtomicBoolean();
    final AtomicLong ok = new AtomicLong();
    final ConcurrentHashMap<String, AtomicLong> failed = new ConcurrentHashMap<>();
    final List<Thread> readers = new ArrayList<>();
    for (int t = 0; t < 8; t++) {
      final Random r = new Random(t);
      final Thread th = new Thread(() -> {
        while (!stop.get()) {
          // -Dlang=cypher: the same question through the openCypher planner
          // -Dshapes=true: rotate the SQL shapes whose planning walks the type's indexes (WHERE range, ORDER BY ... LIMIT,
          // min/max over a range and over the type, equality)
          final long key = r.nextInt(10_000);
          final String q = !SHAPES ? "SELECT count(*) AS c FROM Person WHERE id < ?" : switch (r.nextInt(5)) {
            case 0 -> "SELECT count(*) AS c FROM Person WHERE id < ?";
            case 1 -> "SELECT id AS c FROM Person WHERE id > ? ORDER BY id LIMIT 5";
            case 2 -> "SELECT min(id) AS c FROM Person WHERE id > ?";
            case 3 -> "SELECT id AS c FROM Person WHERE id = ?";
            default -> "SELECT max(id) AS c FROM Person";
          };
          try (ResultSet rs = CYPHER ?
              db.query("opencypher", "MATCH (p:Person) WHERE p.id < $x RETURN count(p) AS c", Map.of("x", key)) :
              q.contains("?") ? db.query("sql", q, key) : db.query("sql", q)) {
            while (rs.hasNext())
              rs.next();
            ok.incrementAndGet();
          } catch (Exception e) {
            failed.computeIfAbsent((e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]).replaceAll("\\[p[0-9]+\\]", "[pN]"), x -> new AtomicLong())
                .incrementAndGet();
          }
        }
      });
      readers.add(th);
      th.start();
    }
    final long w0 = System.nanoTime();
    for (int i = 0; i < rounds; i++) {
      db.command("sql", "CREATE PROPERTY Person.p" + i + " LONG");
      db.command("sql", "CREATE INDEX ON Person (p" + i + ") NOTUNIQUE");
      db.command("sql", "DROP INDEX `Person[p" + i + "]`");
    }
    if (rounds == 0) // the baseline: the same readers with no schema change, for -Dsecs seconds
      Thread.sleep(1000L * Integer.getInteger("secs", 10));
    final double secs = (System.nanoTime() - w0) / 1e9;
    stop.set(true);
    for (Thread th : readers)
      th.join();
    db.close();
    System.out.printf("RESULT %d queries answered, %d failed, in %.1f s: %.0f answered per second%n", ok.get(),
        failed.values().stream().mapToLong(AtomicLong::get).sum(), secs, ok.get() / secs);
    failed.forEach((e, c) -> System.out.println("RESULT   " + c.get() + " x " + e));
  }
}
