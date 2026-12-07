import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordingFile;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Random;

/**
 * Not a timing. What share of the query thread's CPU samples of the openCypher range count lies under
 * NodeIndexRangeScan's deciding pass (planParallelLabelScan)? Same data as CypherRangeRead; 40,000 warm-up queries, then
 * 120,000 queries under JFR execution sampling every 1 ms.
 */
public class RangeReadShare {
  static final int N = 200_000;

  public static void main(final String[] args) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    final Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.a LONG");
    db.command("sql", "CREATE PROPERTY V.b LONG");
    db.command("sql", "CREATE INDEX ON V (a) NOTUNIQUE");
    final Random random = new Random(31);
    db.begin();
    for (int i = 0; i < N; i++) {
      db.newVertex("V").set("a", (long) random.nextInt(N), "b", (long) random.nextInt(1_000_000)).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    run(db, 40_000);
    final Path file = Files.createTempFile("share", ".jfr");
    try (final Recording recording = new Recording()) {
      recording.enable("jdk.ExecutionSample").withPeriod(Duration.ofMillis(1));
      recording.start();
      run(db, 120_000);
      recording.stop();
      recording.dump(file);
    }
    final String thread = Thread.currentThread().getName();
    long total = 0, deciding = 0;
    for (final RecordedEvent event : RecordingFile.readAllEvents(file)) {
      if (!event.getEventType().getName().equals("jdk.ExecutionSample") || event.getThread("sampledThread") == null
          || !thread.equals(event.getThread("sampledThread").getJavaName()) || event.getStackTrace() == null)
        continue;
      total++;
      for (final RecordedFrame frame : event.getStackTrace().getFrames())
        if (frame.getMethod().getName().equals("planParallelLabelScan")) {
          deciding++;
          break;
        }
    }
    System.out.printf("RESULT share: %d of %d samples under planParallelLabelScan = %.1f percent%n", deciding, total, total == 0 ? 0 : 100.0 * deciding / total);
    db.close();
  }

  static void run(final Database db, final int queries) {
    for (int i = 0; i < queries; i++)
      try (final ResultSet rs = db.query("opencypher", "MATCH (v:V) WHERE v.a < 1000 RETURN count(*) AS c")) {
        while (rs.hasNext())
          rs.next();
      }
  }
}
