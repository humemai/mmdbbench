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
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Map;

public class HttpFloatParams {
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
      t.createProperty("i", Type.INTEGER);
      t.createProperty("d", Type.DOUBLE);
    });

    // 1. positional parameters: embedded, then the same values as an HTTP params array
    String insert = "INSERT INTO T SET id = ?, i = ?, d = ?, u = ?";
    db.transaction(() -> db.command("sql", insert, 1, 123456789, 3.141592653589793, 1e300).close());
    post("command", "{\"language\":\"sql\",\"command\":\"" + insert + "\",\"params\":[2,123456789,3.141592653589793,1e300]}");
    try (ResultSet rs = db.query("sql", "SELECT FROM T ORDER BY id")) {
      rs.stream().forEach(r -> System.out.println("embedded read: " + show(r.getProperty("id")) + ", i=" + show(r.getProperty("i")) + ", d="
          + show(r.getProperty("d")) + ", u=" + show(r.getProperty("u"))));
    }
    String lookup = "SELECT id FROM T WHERE i = ? AND d > ? ORDER BY id";
    try (ResultSet rs = db.query("sql", lookup, 123456789, 3.0)) {
      List<Object> ids = new ArrayList<>();
      rs.stream().forEach(r -> ids.add(r.getProperty("id")));
      System.out.println("embedded:  " + lookup + " [123456789, 3.0] -> " + ids);
    }
    System.out.println("HTTP:      " + lookup + " [123456789, 3.0] -> "
        + post("query", "{\"language\":\"sql\",\"command\":\"" + lookup + "\",\"params\":[123456789,3.0]}"));

    // 2. a named list parameter
    db.transaction(() -> db.command("sql", "INSERT INTO T SET id = 3, v = :v", Map.of("v", List.of(0.1, 3.141592653589793))).close());
    post("command", "{\"language\":\"sql\",\"command\":\"INSERT INTO T SET id = 4, v = :v\",\"params\":{\"v\":[0.1,3.141592653589793]}}");
    try (ResultSet rs = db.query("sql", "SELECT id, v, v.type() AS vType FROM T WHERE id >= 3 ORDER BY id")) {
      rs.stream().forEach(r -> System.out.println("embedded read: " + r.toJSON()));
    }
    server.stop();
  }

  static String show(Object o) {
    return o == null ? "null" : o + " (" + o.getClass().getSimpleName() + ")";
  }

  static String post(String op, String body) throws Exception {
    HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/" + op + "/repro"))
        .header("Authorization", "Basic " + Base64.getEncoder().encodeToString("root:repro-password".getBytes(StandardCharsets.UTF_8)))
        .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body)).build();
    String answer = HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString()).body();
    return answer.substring(answer.indexOf("\"result\""), answer.indexOf("]") + 1);
  }
}
