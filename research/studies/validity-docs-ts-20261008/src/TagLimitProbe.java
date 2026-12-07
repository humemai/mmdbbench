import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.engine.timeseries.ColumnDefinition;
import com.arcadedb.engine.timeseries.TimeSeriesBatch;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.LocalTimeSeriesType;
import com.arcadedb.server.ArcadeDBServer;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Probe: a TAG value longer than 256 bytes (TimeSeriesBucket.MAX_STRING_BYTES) in one sample of a batch. What each ingest path does with the other 9,999 samples of the batch,
 * and whether the caller learns about it.
 *   java TagLimitProbe <empty directory>
 */
public class TagLimitProbe {
  static long count(final Database db) {
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM Point")) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }

  public static void main(final String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "probe-password");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    final ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    final Database db = server.getOrCreateDatabase("probe");
    db.command("sql", "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE) SHARDS 1");
    final int n = 10_000;
    final String longTag = "h".repeat(257);
    final long[] ts = new long[n];
    final Object[] host = new Object[n];
    final Object[] uu = new Object[n];
    for (int i = 0; i < n; i++) {
      ts[i] = 1_767_225_600_000L + i * 1000L;
      host[i] = i == n / 2 ? longTag : "host_1";
      uu[i] = (double) (i % 100);
    }

    // 1. async appendSamples with Object[] columns, global error callback registered
    final AtomicInteger cb = new AtomicInteger();
    db.async().onError(e -> cb.incrementAndGet());
    db.async().appendSamples("Point", ts, host, uu);
    db.async().waitCompletion();
    System.out.println("1. async appendSamples(Object[]): " + n + " samples sent, 1 with a 257-byte tag; waitCompletion returned normally; stored " + count(db) + "; global onError callbacks " + cb.get());

    // 2. async appendSamples with a primitive TimeSeriesBatch
    final LocalTimeSeriesType lt = (LocalTimeSeriesType) db.getSchema().getType("Point");
    final List<ColumnDefinition> cols = lt.getTsColumns();
    final TimeSeriesBatch b = new TimeSeriesBatch(cols, n);
    for (int i = 0; i < n; i++) {
      b.addRow(ts[i] + 100_000_000L);
      b.setString(i, 0, (String) host[i]);
      b.setDouble(i, 1, (double) (i % 100));
    }
    final long before = count(db);
    db.async().appendSamples("Point", b);
    db.async().waitCompletion();
    System.out.println("2. async appendSamples(TimeSeriesBatch): stored " + (count(db) - before) + " of " + n + "; global onError callbacks " + cb.get());

    // 3. SQL INSERT of one sample with the long tag
    final long before3 = count(db);
    String r3;
    try {
      db.transaction(() -> db.command("sql", "INSERT INTO Point SET ts = 1767400000000, host = '" + longTag + "', uu = 1.0").close());
      r3 = "no exception";
    } catch (final Throwable t) {
      r3 = t.getClass().getSimpleName() + ": " + t.getMessage();
    }
    System.out.println("3. SQL INSERT with a 257-byte tag: " + r3 + "; stored " + (count(db) - before3) + " of 1");

    // 4. line protocol over HTTP, 3 lines, the middle one with the long tag
    final HttpClient http = HttpClient.newHttpClient();
    final String auth = "Basic " + Base64.getEncoder().encodeToString("root:probe-password".getBytes(StandardCharsets.UTF_8));
    final String body = "Point,host=host_1 uu=1.0 1767500000\nPoint,host=" + longTag + " uu=2.0 1767500001\nPoint,host=host_1 uu=3.0 1767500002\n";
    final long before4 = count(db);
    final HttpResponse<String> resp = http.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/ts/probe/write?precision=s")).header("Authorization", auth)
        .header("Content-Type", "text/plain").POST(HttpRequest.BodyPublishers.ofString(body)).build(), HttpResponse.BodyHandlers.ofString());
    System.out.println("4. HTTP line protocol, 3 lines, the middle one with a 257-byte tag: status " + resp.statusCode() + " body " + resp.body().replaceAll("\\s+", " ").substring(0, Math.min(200, resp.body().length())) + "; stored " + (count(db) - before4) + " of 3");
    server.stop();
    System.exit(0);
  }
}
