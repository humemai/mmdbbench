import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.database.async.DatabaseAsyncExecutor;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * One thread submits async work and calls waitCompletion(); nothing else touches the executor.
 * Right after waitCompletion() returns it asks isProcessing(). With nobody else submitting, the executor
 * has nothing left to do, so the answer is expected to be false (it always was before 1188038a8, #11155).
 *
 * Usage: java -cp "<arcadedb jars>/*" WaitCompletionThenIdle.java [rounds] [records-per-round] [parallel-level]
 */
public class WaitCompletionThenIdle {
  public static void main(final String[] args) throws Exception {
    final int rounds = args.length > 0 ? Integer.parseInt(args[0]) : 2000;
    final int records = args.length > 1 ? Integer.parseInt(args[1]) : 50;
    final int level = args.length > 2 ? Integer.parseInt(args[2]) : 1;

    final Path dir = Files.createTempDirectory("async-pending-");
    int busyAfterWait = 0;
    int busyAfterWait1ms = 0;
    try (final DatabaseFactory factory = new DatabaseFactory(dir.resolve("db").toString())) {
      final Database db = factory.create();
      try {
        db.transaction(() -> db.getSchema().createDocumentType("Msg"));
        final DatabaseAsyncExecutor async = db.async();
        async.setParallelLevel(level);
        async.setCommitEvery(100);
        final AtomicInteger applied = new AtomicInteger();

        for (int r = 0; r < rounds; r++) {
          for (int i = 0; i < records; i++) {
            final MutableDocument doc = db.newDocument("Msg");
            doc.set("n", i);
            async.createRecord(doc, rec -> applied.incrementAndGet());
          }
          async.waitCompletion();
          if (async.isProcessing())
            busyAfterWait++;
          Thread.sleep(1);
          if (async.isProcessing())
            busyAfterWait1ms++;
        }
        System.out.println("engine " + com.arcadedb.Constants.getVersion() + " " + com.arcadedb.Constants.getBranch() + " "
            + com.arcadedb.Constants.getBuildNumber());
        System.out.println("java " + System.getProperty("java.version") + " level=" + level + " rounds=" + rounds
            + " records/round=" + records + " applied=" + applied.get());
        System.out.println("isProcessing() true right after waitCompletion(): " + busyAfterWait + " of " + rounds);
        System.out.println("isProcessing() true 1 ms after waitCompletion():   " + busyAfterWait1ms + " of " + rounds);
      } finally {
        db.close();
      }
    } finally {
      try (final var walk = Files.walk(dir)) {
        walk.sorted(Comparator.reverseOrder()).map(Path::toFile).forEach(File::delete);
      }
    }
  }
}
