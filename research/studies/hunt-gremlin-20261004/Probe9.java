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

public class Probe9 {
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
    g.addVertex(T.label, "person", "name", "a");
    g.tx().commit();
    HttpClient c = HttpClient.newHttpClient();
    String[][] cases = {
        {"query", "g.addV('person').property('name','via-query-1').iterate()"},
        {"query", "g.addV('person').property('name','via-query-2').next()"},
        {"query", "g.addV('person').property('name','via-query-3').toList()"},
        {"query", "g.addV('person').property('name','via-query-4')"},
        {"query", "g.V().has('name','a').drop().iterate()"},
        {"command", "g.addV('person').property('name','via-command-1')"},
    };
    for (String[] cs : cases) {
      System.out.println("POST /api/v1/" + cs[0] + "/graph  " + cs[1]);
      System.out.println("  -> " + post(c, port, "/api/v1/" + cs[0] + "/graph", "{\"language\":\"gremlin\",\"command\":\"" + cs[1] + "\"}"));
      try (var rs = db.query("sql", "select name from person order by name")) { StringBuilder sb = new StringBuilder("  persons now:"); while (rs.hasNext()) sb.append(' ').append(rs.next().<String>getProperty("name")); System.out.println(sb); }
    }
    server.stop();
    System.exit(0);
  }
}
