import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.server.ArcadeDBServer;
import org.apache.tinkerpop.gremlin.structure.T;
import java.math.BigDecimal;
import java.net.URI;
import java.net.ServerSocket;
import java.net.http.*;
import java.util.Base64;

public class Probe10 {
  static String post(HttpClient c, int port, String path, String body) throws Exception {
    HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path))
        .header("Authorization", "Basic " + Base64.getEncoder().encodeToString("root:repro-password".getBytes()))
        .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body)).build();
    return c.send(req, HttpResponse.BodyHandlers.ofString()).body();
  }

  public static void main(String[] args) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "repro-password");
    int port; try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
    config.setValue("arcadedb.server.httpIncomingPort", port);
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    Database db = server.getOrCreateDatabase("graph");
    ArcadeGraph g = ArcadeGraph.openShared(db);
    db.command("sql", "CREATE VERTEX TYPE T").close();
    for (String p : new String[] { "dt DATETIME", "dm DATETIME_MICROS", "dn DATETIME_NANOS", "d DATE", "f FLOAT", "sh SHORT", "b BYTE", "bd DECIMAL", "l LIST", "m MAP", "bin BINARY", "bo BOOLEAN", "dur STRING" })
      db.command("sql", "CREATE PROPERTY T." + p).close();
    db.transaction(() -> db.newVertex("T").set("k", 1).set("dt", java.time.LocalDateTime.of(2020, 1, 2, 3, 4, 5, 123_000_000)).set("dm", java.time.LocalDateTime.of(2020, 1, 2, 3, 4, 5, 123_456_000))
        .set("dn", java.time.LocalDateTime.of(2020, 1, 2, 3, 4, 5, 123_456_789)).set("d", java.time.LocalDate.of(2020, 1, 2)).set("f", 0.1f).set("sh", (short) 7).set("b", (byte) 3)
        .set("bd", new BigDecimal("12.50")).set("l", java.util.List.of(1, "a", 2.5)).set("m", java.util.Map.of("x", 1)).set("bin", new byte[] { 1, 2, 3 }).set("bo", true)
        .set("nan", Double.NaN).set("inf", Double.POSITIVE_INFINITY).save());
    HttpClient c = HttpClient.newHttpClient();
    String[][] cases = {
        {"sql", "SELECT FROM T"},
        {"gremlin", "g.V().hasLabel('T').valueMap()"},
        {"gremlin", "g.V().hasLabel('T')"},
        {"gremlin", "g.V().hasLabel('T').elementMap()"},
        {"gremlin", "g.V().hasLabel('T').values('dt')"},
        {"gremlin", "g.V().hasLabel('T').values('dm')"},
        {"gremlin", "g.V().hasLabel('T').values('dn')"},
        {"gremlin", "g.V().hasLabel('T').values('d')"},
        {"gremlin", "g.V().hasLabel('T').values('bin')"},
        {"gremlin", "g.V().hasLabel('T').values('nan')"},
        {"gremlin", "g.V().hasLabel('T').values('inf')"},
        {"gremlin", "g.V().hasLabel('T').values('bd')"},
        {"gremlin", "g.V().hasLabel('T').values('f')"},
        {"gremlin", "g.V().hasLabel('T').values('m')"},
    };
    for (String[] cs : cases) {
      System.out.println(cs[0] + ": " + cs[1]);
      System.out.println("  -> " + post(c, port, "/api/v1/command/graph", "{\"language\":\"" + cs[0] + "\",\"command\":\"" + cs[1] + "\"}"));
    }
    server.stop();
    System.exit(0);
  }
}
