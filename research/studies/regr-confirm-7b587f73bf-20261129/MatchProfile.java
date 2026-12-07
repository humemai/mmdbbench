import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.query.sql.executor.ResultSet;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordingFile;

import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

/**
 * Not a timing. For SQL MATCH while: on SqlMatchWhile's graph: bytes allocated per query on the query thread, and the share
 * of its CPU samples per top frame (self) and per engine class anywhere in the stack.
 */
public class MatchProfile {
  static final int N = 100_000, DEGREE = 5, STARTS = 100;
  static final String QUERY =
      "SELECT count(*) AS c FROM (MATCH {type: V, where: (id = :id)}.out('E'){while: ($depth < 4), where: ($depth > 0), as: b} RETURN DISTINCT b)";

  public static void main(final String[] args) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    final Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.id LONG");
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE E");
    final RID[] rids = new RID[N];
    db.begin();
    for (int i = 0; i < N; i++) {
      rids[i] = db.newVertex("V").set("id", (long) i).save().getIdentity();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final Random random = new Random(3);
    db.begin();
    int edges = 0;
    for (int i = 0; i < N; i++)
      for (int k = 0; k < DEGREE; k++) {
        rids[i].asVertex().newEdge("E", rids[random.nextInt(N)]);
        if (++edges % 5_000 == 0) {
          db.commit();
          db.begin();
        }
      }
    db.commit();
    final long[] starts = new long[STARTS];
    for (int i = 0; i < STARTS; i++)
      starts[i] = random.nextInt(N);

    run(db, starts, 6_000);
    final com.sun.management.ThreadMXBean bean = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
    for (int window = 0; window < 3; window++) {
      final long before = bean.getCurrentThreadAllocatedBytes();
      run(db, starts, 1_000);
      System.out.printf("RESULT allocated %.0f bytes per query%n", (bean.getCurrentThreadAllocatedBytes() - before) / 1_000.0);
    }
    final Path file = Files.createTempFile("match", ".jfr");
    try (final Recording recording = new Recording()) {
      recording.enable("jdk.ExecutionSample").withPeriod(Duration.ofMillis(1));
      recording.start();
      run(db, starts, 60_000);
      recording.stop();
      recording.dump(file);
    }
    final String thread = Thread.currentThread().getName();
    final Map<String, Integer> self = new HashMap<>();
    int total = 0;
    for (final RecordedEvent event : RecordingFile.readAllEvents(file)) {
      if (!event.getEventType().getName().equals("jdk.ExecutionSample") || event.getThread("sampledThread") == null
          || !thread.equals(event.getThread("sampledThread").getJavaName()) || event.getStackTrace() == null)
        continue;
      final List<RecordedFrame> frames = event.getStackTrace().getFrames();
      if (frames.isEmpty())
        continue;
      total++;
      final var method = frames.get(0).getMethod();
      self.merge(method.getType().getName() + "." + method.getName(), 1, Integer::sum);
    }
    System.out.println("RESULT samples " + total);
    final int samples = total;
    self.entrySet().stream().sorted((a, b) -> b.getValue() - a.getValue()).limit(30)
        .forEach(e -> System.out.printf("RESULT self %.1f percent %s%n", 100.0 * e.getValue() / samples, e.getKey()));
    db.close();
  }

  static void run(final Database db, final long[] starts, final int queries) {
    for (int i = 0; i < queries; i++)
      try (final ResultSet rs = db.query("sql", QUERY, Map.of("id", starts[i % starts.length]))) {
        rs.next();
      }
  }
}
