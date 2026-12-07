import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedMethod;
import jdk.jfr.consumer.RecordingFile;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Random;

/**
 * Not a timing. As RangeReadCount.java (JDK 25 method timing, JEP 520), for the min/max range queries: how often
 * PhysicalOrderRidFetcher.start (a first pass over an index range) and NodeIndexRangeScan.openCursor run per query.
 * cypher-range-count is the positive control (the query of arcadedb#13761).
 */
public class CypherMinStarts {
  static final int N = 200_000, CALLS = 1_000;

  public static void main(final String[] args) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    final Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.a LONG (mandatory true, notnull true)");
    db.command("sql", "CREATE INDEX ON V (a) NOTUNIQUE");
    final Random random = new Random(31);
    db.begin();
    for (int i = 0; i < N; i++) {
      db.newVertex("V").set("a", (long) random.nextInt(N)).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final String[][] queries = {
        { "cypher-min-range", "MATCH (v:V) WHERE v.a > 100000 RETURN min(v.a) AS c" },
        { "cypher-max-range", "MATCH (v:V) WHERE v.a < 100000 RETURN max(v.a) AS c" },
        { "cypher-range-count", "MATCH (v:V) WHERE v.a < 1000 RETURN count(*) AS c" } };
    final String[] methods = { "com.arcadedb.query.sql.executor.PhysicalOrderRidFetcher::start",
        "com.arcadedb.query.opencypher.executor.operators.NodeIndexRangeScan::execute" };
    for (final String[] q : queries) {
      try (final ResultSet rs = db.query("opencypher", "EXPLAIN " + q[1])) {
        final Object plan = rs.next().getProperty("executionPlanAsString");
        System.out.println("PLAN " + q[0] + ": " + String.valueOf(plan).replace("\n", " | ").replaceAll("\\s+", " "));
      }
      for (final String target : methods) {
        final Path file = Files.createTempFile("count", ".jfr");
        try (final Recording recording = new Recording()) {
          recording.enable("jdk.MethodTiming").with("filter", target).with("period", "endChunk");
          recording.start();
          for (int i = 0; i < CALLS; i++)
            try (final ResultSet rs = db.query("opencypher", q[1])) {
              while (rs.hasNext())
                rs.next();
            }
          recording.stop();
          recording.dump(file);
        }
        long invocations = -1;
        for (final RecordedEvent event : RecordingFile.readAllEvents(file))
          if (event.getEventType().getName().equals("jdk.MethodTiming")) {
            final RecordedMethod method = event.getValue("method");
            if (target.endsWith("::" + method.getName()))
              invocations = Math.max(invocations, event.getLong("invocations"));
          }
        System.out.printf("RESULT %s: %d calls, %s ran %d times (-1 = no event)%n", q[0], CALLS, target.substring(target.lastIndexOf('.') + 1), invocations);
      }
    }
    db.close();
  }
}
