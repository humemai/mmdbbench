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

public class Probe5 {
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
    g.addVertex(T.label, "person", "name", "a", "id", "user-42", "label", "VIP", "val", 1);
    g.addVertex(T.label, "person", "name", "b", "val", 1L);
    g.addVertex(T.label, "person", "name", "c", "val", 1.0d);
    g.addVertex(T.label, "person", "name", "d", "val", "1");
    g.traversal().V().has("name","a").next().addEdge("knows", g.traversal().V().has("name","b").next(), "w", 1.5, "id", "e-1");
    g.tx().commit();
    HttpClient c = HttpClient.newHttpClient();
    for (String q : new String[] { "g.E().elementMap()", "g.E().valueMap(true)", "g.V().has('name','a').out().path()", "g.V().has('name','a').as('x').out().as('y').select('x','y')",
        "g.V().has('name','a').out().tree()", "g.V().has('name','a').project('v','e').by().by(outE())", "g.V().has('name','a').outE().inV().path().by(elementMap())", "g.V().groupCount().by(label)", "g.V().has('name','a').valueMap().with(WithOptions.tokens)", "g.V().has('name','a').elementMap().unfold()", "g.V().has('name','a').properties()", "g.E().properties()",
        "g.V().has('name','a').outE().inV().path().by('name').by('w').by('name')" }) {
      System.out.println("POST /api/v1/command/graph  {language: gremlin, command: \"" + q + "\"}");
      System.out.println("  -> " + post(c, port, "/api/v1/command/graph", "{\"language\":\"gremlin\",\"command\":\"" + q + "\"}"));
    }
    server.stop();
    System.exit(0);
  }
}
