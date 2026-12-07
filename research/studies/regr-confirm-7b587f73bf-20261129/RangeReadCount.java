import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedMethod;
import jdk.jfr.consumer.RecordingFile;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Random;

/**
 * Not a timing. Counts, with JDK 25 method timing (JEP 520), how often PhysicalOrderRidFetcher.start (one full first pass
 * over the index range) runs per openCypher query. Same data as CypherRangeCount, 1,000 calls per query.
 */
public class RangeReadCount {
  static final int N = 200_000, CALLS = 1_000;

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
    final String[][] queries = {
        { "cypher-range-count", "MATCH (v:V) WHERE v.a < 1000 RETURN count(*) AS c" },
        { "cypher-range-sum", "MATCH (v:V) WHERE v.a < 1000 RETURN sum(v.b) AS c" },
        { "cypher-range-top10", "MATCH (v:V) WHERE v.a < 1000 RETURN v.b AS c ORDER BY c LIMIT 10" },
        { "cypher-range-rows", "MATCH (v:V) WHERE v.a < 1000 RETURN v.a AS c" } };
    for (final String[] q : queries) {
      final Path file = Files.createTempFile("count", ".jfr");
      try (final Recording recording = new Recording()) {
        recording.enable("jdk.MethodTiming").with("filter", "com.arcadedb.query.sql.executor.PhysicalOrderRidFetcher::start").with("period", "endChunk");
        recording.start();
        for (int i = 0; i < CALLS; i++)
          try (final ResultSet rs = db.query("opencypher", q[1])) {
            while (rs.hasNext())
              rs.next();
          }
        recording.stop();
        recording.dump(file);
      }
      long invocations = 0;
      for (final RecordedEvent event : RecordingFile.readAllEvents(file))
        if (event.getEventType().getName().equals("jdk.MethodTiming")) {
          final RecordedMethod method = event.getValue("method");
          if (method.getName().equals("start"))
            invocations = Math.max(invocations, event.getLong("invocations"));
        }
      System.out.printf("RESULT %s: %d calls, PhysicalOrderRidFetcher.start ran %d times (%.2f per query)%n", q[0], CALLS, invocations, invocations / (double) CALLS);
    }
    db.close();
  }
}
