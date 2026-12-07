import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.List;
import java.util.Map;

public class HttpListParam {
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
    db.transaction(() -> db.getSchema().createDocumentType("T").createProperty("lst", Type.LIST));

    String insert = "INSERT INTO T SET id = :id, lst = :v, undeclared = :v";
    db.transaction(() -> db.command("sql", insert, Map.of("id", 1, "v", List.of(1, 2, 3))).close());
    System.out.println("HTTP " + post("{\"language\":\"sql\",\"command\":\"" + insert + "\",\"params\":{\"id\":2,\"v\":[1,2,3]}}"));
    System.out.println("HTTP " + post("{\"language\":\"sql\",\"command\":\"" + insert + "\",\"params\":{\"id\":3,\"v\":[1.5,2.5]}}"));

    String read = "SELECT id, lst, lst.size() AS lstSize, undeclared.type() AS undeclaredType, undeclared.size() AS undeclaredSize FROM T ORDER BY id";
    try (ResultSet rs = db.query("sql", read)) {
      rs.stream().forEach(r -> System.out.println("embedded read: " + r.toJSON() + "  lst class=" + r.getProperty("lst").getClass().getSimpleName()
          + ", first element class=" + ((List<?>) r.getProperty("lst")).get(0).getClass().getSimpleName()));
    }
    server.stop();
  }

  static String post(String body) throws Exception {
    HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/command/repro"))
        .header("Authorization", "Basic " + Base64.getEncoder().encodeToString("root:repro-password".getBytes(StandardCharsets.UTF_8)))
        .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body)).build();
    HttpResponse<String> resp = HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString());
    return body + " -> " + resp.statusCode();
  }
}
