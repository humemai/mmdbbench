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
import java.time.LocalDateTime;
import java.util.Base64;

public class HttpCypherNodeDatetime {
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
    db.transaction(() -> db.getSchema().createVertexType("V").createProperty("declared", Type.DATETIME_MICROS));
    LocalDateTime t = LocalDateTime.of(2026, 10, 3, 12, 34, 56, 123_456_000);
    db.transaction(() -> db.newVertex("V").set("declared", t).set("undeclared", t).save());

    try (ResultSet rs = db.query("sql", "SELECT declared, undeclared FROM V")) {
      rs.stream().forEach(r -> System.out.println("embedded: declared=" + r.getProperty("declared") + " undeclared=" + r.getProperty("undeclared")));
    }
    for (String[] q : new String[][] { { "sql", "SELECT FROM V" }, { "opencypher", "MATCH (n:V) RETURN n.declared AS declared, n.undeclared AS undeclared" },
        { "opencypher", "MATCH (n:V) RETURN n" } })
      System.out.println("HTTP " + q[0] + " " + q[1] + " -> " + post("{\"language\":\"" + q[0] + "\",\"command\":\"" + q[1] + "\"}"));
    server.stop();
  }

  static String post(String body) throws Exception {
    HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/query/repro"))
        .header("Authorization", "Basic " + Base64.getEncoder().encodeToString("root:repro-password".getBytes(StandardCharsets.UTF_8)))
        .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body)).build();
    String answer = HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString()).body();
    return answer.substring(answer.indexOf("\"result\""), answer.indexOf("]") + 1);
  }
}
