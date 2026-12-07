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

public class Probe6 {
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
        {"g.V().has('val', v).values('name')", "{\"v\":1}"},
        {"g.V().has('val', v).values('name')", "{\"v\":1.0}"},
        {"g.V().has('val', v).values('name')", "{\"v\":\"x\"}"},
        {"g.V().has('val', v).values('name')", "{\"v\":null}"},
        {"g.V().has('val', within(v)).values('name')", "{\"v\":[1,2]}"},
        {"g.V().has('val', within(v)).values('name')", "{\"v\":[1.0,2.0]}"},
        {"g.V().has('val', within(v)).values('name')", "{\"v\":[1,\"x\"]}"},
        {"g.V().has('big', v).values('name')", "{\"v\":9007199254740993}"},
        {"g.V().has('big', v).values('name')", "{\"v\":9007199254740992}"},
        {"g.V().has('big', v).values('name')", "{\"v\":9007199254740993.0}"},
        {"g.V().has('big', gt(v)).values('name')", "{\"v\":9007199254740992}"},
        {"g.V().has('big', within(v)).values('name')", "{\"v\":[9007199254740993]}"},
        {"g.V().has('d', v).values('name')", "{\"v\":0.1}"},
        {"g.V().has('d', within(v)).values('name')", "{\"v\":[0.1]}"},
        {"g.V().has('d', gt(v)).values('name')", "{\"v\":0.15}"},
        {"g.V().has('f', v).values('name')", "{\"v\":0.1}"},
        {"g.V().has('name', v).values('val')", "{\"v\":\"a\"}"},
        {"g.V().has('name', within(v)).values('val')", "{\"v\":[\"a\",\"b\"]}"},
        {"g.V().hasLabel(v).count()", "{\"v\":\"person\"}"},
        {"g.V().has('val', v).values('name')", "{\"v\":{\"a\":1}}"},
        {"g.inject(v)", "{\"v\":9007199254740993}"},
        {"g.inject(v)", "{\"v\":1.5}"},
        {"g.inject(v)", "{\"v\":[1,2.5]}"},
        {"g.inject(v)", "{\"v\":12345678901234567890}"},
        {"g.inject(v).math('_ + 1')", "{\"v\":9007199254740993}"},
    };
    for (String[] cs : cases) {
      System.out.println("command: " + cs[0] + "   params: " + cs[1]);
      System.out.println("  -> " + post(c, port, "/api/v1/command/graph", "{\"language\":\"gremlin\",\"command\":\"" + cs[0] + "\",\"params\":" + cs[1] + "}"));
    }
    server.stop();
    System.exit(0);
  }
}
