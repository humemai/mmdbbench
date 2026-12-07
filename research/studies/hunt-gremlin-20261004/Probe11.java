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

public class Probe11 {
  static String post(HttpClient c, int port, String accept, String body) throws Exception {
    HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/gremlin"))
        .header("Authorization", "Basic " + Base64.getEncoder().encodeToString("root:repro-password".getBytes()))
        .header("Accept", accept).header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body)).build();
    HttpResponse<String> r = c.send(req, HttpResponse.BodyHandlers.ofString());
    return r.statusCode() + " " + r.body();
  }

  public static void main(String[] args) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    new com.arcadedb.database.DatabaseFactory(args[0] + "/databases/graph").create().close();
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "repro-password");
    config.setValue("arcadedb.server.plugins", "GremlinServer:com.arcadedb.server.gremlin.GremlinServerPlugin");
    int port; try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
    config.setValue("gremlin.port", port);
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    Database db = server.getDatabase("graph");
    db.command("sql", "CREATE VERTEX TYPE T").close();
    for (String p : new String[] { "dt DATETIME", "dn DATETIME_NANOS", "d DATE", "f FLOAT", "sh SHORT", "b BYTE", "bd DECIMAL", "l LIST", "m MAP", "bin BINARY" }) db.command("sql", "CREATE PROPERTY T." + p).close();
    db.transaction(() -> db.newVertex("T").set("k", 1).set("dt", java.time.LocalDateTime.of(2020, 1, 2, 3, 4, 5, 123_000_000)).set("dn", java.time.LocalDateTime.of(2020, 1, 2, 3, 4, 5, 123_456_789))
        .set("d", java.time.LocalDate.of(2020, 1, 2)).set("f", 0.1f).set("sh", (short) 7).set("b", (byte) 3).set("bd", new BigDecimal("12.50")).set("l", java.util.List.of(1, "a", 2.5)).set("m", java.util.Map.of("x", 1)).set("bin", new byte[] { 1, 2, 3 }).save());
    HttpClient c = HttpClient.newHttpClient();
    String[] qs = { "g.V().count()", "g.V().valueMap()", "g.V()", "g.V().values('dt')", "g.V().values('dn')", "g.V().values('d')", "g.V().values('bd')", "g.V().values('f')", "g.V().values('sh')", "g.V().values('b')", "g.V().values('l')", "g.V().values('m')", "g.V().values('bin')", "g.V().elementMap()", "g.inject(1.5f, 2, 3L, 4.5, 5s, 6b, 7n, 8m)" };
    for (String accept : new String[] { "application/vnd.gremlin-v3.0+json", "application/json" }) {
      System.out.println("##### Accept: " + accept);
      for (String q : qs) System.out.println(q + "\n  -> " + post(c, port, accept, "{\"gremlin\":\"" + q + "\",\"language\":\"gremlin-lang\"}"));
    }
    server.stop();
    System.exit(0);
  }
}
