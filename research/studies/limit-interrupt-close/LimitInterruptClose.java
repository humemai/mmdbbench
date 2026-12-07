import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.concurrent.*;

public class LimitInterruptClose {
  public static void main(String[] args) throws Exception {
    final String path = args[0];
    final int rounds = args.length > 1 ? Integer.parseInt(args[1]) : 20;
    final int buckets = args.length > 2 ? Integer.parseInt(args[2]) : 1;
    final int records = args.length > 3 ? Integer.parseInt(args[3]) : 400_000;
    final int pad = args.length > 4 ? Integer.parseInt(args[4]) : 400;
    System.out.println("engine " + Constants.getRawVersion() + " " + Constants.getBuildNumber() + ", java " + System.getProperty("java.version")
        + ", " + Runtime.getRuntime().availableProcessors() + " cores");

    try (Database db = new DatabaseFactory(path).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE V BUCKETS " + buckets);
      db.transaction(() -> {
        for (int i = 0; i < records; i++)
          db.newDocument("V").set("id", i).set("pad", "x".repeat(pad)).save();
      });
    }

    final ExecutorService ex = Executors.newCachedThreadPool(r -> {
      final Thread t = new Thread(r);
      t.setDaemon(true);
      return t;
    });
    int ok = 0;
    for (int round = 1; round <= rounds; round++) {
      final Database db = new DatabaseFactory(path).open();
      try (ResultSet rs = db.query("sql", "SELECT id FROM V LIMIT 1")) {
        rs.next();
      }
      // Is the database still usable? A full scan to the end (no LIMIT, so its workers finish on their own).
      final Future<Object> next = ex.submit(() -> db.query("sql", "SELECT id FROM V WHERE id = 7").next().getProperty("id"));
      String after;
      try {
        after = "next query answered " + next.get(30, TimeUnit.SECONDS);
      } catch (TimeoutException e) {
        after = "next query did not answer in 30 s";
      } catch (ExecutionException e) {
        after = "next query failed: " + e.getCause();
      }
      final Future<?> close = ex.submit(db::close);
      try {
        close.get(30, TimeUnit.SECONDS);
        if (after.startsWith("next query answered")) {
          ok++;
          continue;
        }
        System.out.printf("round %d: %s, close() returned%n", round, after);
      } catch (TimeoutException e) {
        System.out.printf("round %d: %s, close() did not return in 30 s%n", round, after);
        break;
      }
    }
    System.out.printf("%d of %d rounds clean%n", ok, rounds);
    System.exit(0);
  }
}
