import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.server.ArcadeDBServer;

import java.net.URI;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class HttpBatchEdgeProperties {
  public static void main(String[] args) throws Exception {
    final ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "repro-password");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    final ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final Database db = server.getOrCreateDatabase("repro");
    db.command("sql", "CREATE VERTEX TYPE N");
    db.command("sql", "CREATE EDGE TYPE E");
    db.command("sql", "CREATE PROPERTY E.weight INTEGER");
    db.command("sql", "CREATE PROPERTY E.small SHORT");
    db.command("sql", "CREATE PROPERTY E.name STRING (mandatory true)");

    final String body = String.join("\n", //
        "{\"@type\":\"vertex\",\"@class\":\"N\",\"@id\":\"a\",\"id\":1}", //
        "{\"@type\":\"vertex\",\"@class\":\"N\",\"@id\":\"b\",\"id\":2}", //
        "{\"@type\":\"edge\",\"@class\":\"E\",\"@from\":\"a\",\"@to\":\"b\",\"name\":\"x\",\"weight\":null,\"note\":\"hello\"}", //
        "{\"@type\":\"edge\",\"@class\":\"E\",\"@from\":\"a\",\"@to\":\"b\",\"name\":\"y\",\"small\":40000}", //
        "{\"@type\":\"edge\",\"@class\":\"E\",\"@from\":\"a\",\"@to\":\"b\",\"weight\":7}") + "\n";
    final HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/batch/repro"))
        .header("Authorization", "Basic " + Base64.getEncoder().encodeToString("root:repro-password".getBytes(StandardCharsets.UTF_8)))
        .header("Content-Type", "application/x-ndjson").POST(HttpRequest.BodyPublishers.ofString(body)).build();
    final HttpResponse<String> resp = HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString());
    System.out.println("POST /api/v1/batch/repro -> HTTP " + resp.statusCode());
    System.out.println("request body:");
    System.out.print(body);
    System.out.println("edges stored:");
    db.query("sql", "SELECT FROM E").forEachRemaining(r -> {
      final Edge e = r.getElement().get().asEdge();
      final StringBuilder sb = new StringBuilder("  ");
      for (String p : e.getPropertyNames())
        sb.append(p).append('=').append(e.get(p)).append("  ");
      System.out.println(sb);
    });
    server.stop();
  }
}
