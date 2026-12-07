import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.DocumentType;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.LocalDateTime;
import java.util.Base64;
import java.util.List;
import java.util.Map;

public class HttpTemporalList {
  public static void main(String[] args) throws Exception {
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "repro-password");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    Database db = server.getOrCreateDatabase("repro");
    db.transaction(() -> {
      DocumentType t = db.getSchema().createDocumentType("T");
      t.createProperty("one", Type.DATETIME_MICROS);
      t.createProperty("many", Type.LIST);
    });
    LocalDateTime a = LocalDateTime.of(2026, 10, 3, 12, 34, 56, 123_456_000);
    LocalDateTime b = LocalDateTime.of(2026, 10, 3, 12, 34, 56, 123_457_000);
    db.transaction(() -> db.newDocument("T").set("one", a).set("many", List.of(a, b)).set("byKey", Map.of("k", a)).save());

    try (ResultSet rs = db.query("sql", "SELECT one, many, byKey FROM T")) {
      rs.stream().forEach(r -> System.out.println("embedded: one=" + r.getProperty("one") + " many=" + r.getProperty("many") + " byKey=" + r.getProperty("byKey")));
    }
    System.out.println("HTTP -> " + post("{\"language\":\"sql\",\"command\":\"SELECT one, many, byKey FROM T\",\"typeHints\":true}"));
    server.stop();
  }

  static String post(String body) throws Exception {
    HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/query/repro"))
        .header("Authorization", "Basic " + Base64.getEncoder().encodeToString("root:repro-password".getBytes(StandardCharsets.UTF_8)))
        .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body)).build();
    return HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString()).body();
  }
}
