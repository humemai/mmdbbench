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

public class Repro8 {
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
    g.addVertex(T.label, "person", "name", "a", "val", 1, "big", 9007199254740993L, "d", 0.1d, "f", 0.1f);
    g.addVertex(T.label, "person", "name", "b", "val", 2, "big", 9007199254740992L, "d", 0.2d);
    g.addVertex(T.label, "person", "name", "c", "val", "x");
    g.tx().commit();
    HttpClient c = HttpClient.newHttpClient();
    String[][] cases = {
        {"gremlin", "g.V().has('val', within(v)).values('name')", "{\"v\":[1,2]}"},
        {"gremlin", "g.V().has('val', within(v)).values('name')", "{\"v\":[1,\"x\"]}"},
        {"gremlin", "g.V().has('val', within(v)).values('name')", "{\"v\":[1.5,2]}"},
        {"gremlin", "g.V().has('name', within(v)).values('val')", "{\"v\":[\"a\",\"b\"]}"},
        {"sql", "SELECT name FROM person WHERE val IN :v ORDER BY name", "{\"v\":[1,2]}"},
        {"sql", "SELECT name FROM person WHERE val IN :v ORDER BY name", "{\"v\":[1,\"x\"]}"},
        {"opencypher", "MATCH (p:person) WHERE p.val IN $v RETURN p.name AS name ORDER BY name", "{\"v\":[1,2]}"},
        {"opencypher", "MATCH (p:person) WHERE p.val IN $v RETURN p.name AS name ORDER BY name", "{\"v\":[1,\"x\"]}"},
    };
    for (String[] cs : cases) {
      System.out.println(cs[0] + ": " + cs[1] + "   params: " + cs[2]);
      System.out.println("  -> " + post(c, port, "/api/v1/command/graph", "{\"language\":\"" + cs[0] + "\",\"command\":\"" + cs[1] + "\",\"params\":" + cs[2] + "}"));
    }
    System.out.println("what the Gremlin engine receives for {\"v\":[1,2]}: use it as a property value, property('p', v)");
    System.out.println("  -> " + post(c, port, "/api/v1/command/graph", "{\"language\":\"gremlin\",\"command\":\"g.V().has('name','a').property('p', v).values('p')\",\"params\":{\"v\":[1,2]}}"));
    System.out.println("embedded, the same Gremlin with List.of(1, 2):");
    try (var rs = g.gremlin("g.V().has('val', within(v)).values('name')").setParameter("v", java.util.List.of(1, 2)).execute()) { while (rs.hasNext()) System.out.println("  -> " + rs.next().toMap()); }
    server.stop();
    System.exit(0);
  }
}
