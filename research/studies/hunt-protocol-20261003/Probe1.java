import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;
import java.net.URI;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.time.LocalDateTime;
import java.util.*;

public class Probe1 {
  static String PW = UUID.randomUUID().toString();
  public static void main(String[] args) throws Exception {
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, PW);
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    Database db = server.getOrCreateDatabase("p");
    db.transaction(() -> {
      db.getSchema().createDocumentType("E");
      var v = db.getSchema().createVertexType("V");
      v.createProperty("dtm", Type.DATETIME);
    });
    db.transaction(() -> {
      MutableVertex vx = db.newVertex("V").set("id", 1).set("dtm", LocalDateTime.of(2026, 10, 3, 12, 34, 56, 789_000_000))
          .set("u_dtm", LocalDateTime.of(2026, 10, 3, 12, 34, 56, 789_000_000)).set("u_date", new Date(1791000000123L));
      vx.save();
      vx.newEmbeddedDocument("E", "emb").set("x", 1);
      vx.save();
    });
    for (String[] q : new String[][] { { "opencypher", "MATCH (n:V) RETURN n" }, { "sql", "SELECT FROM V" },
        { "opencypher", "MATCH (n:V) RETURN n.emb AS v" }, { "opencypher", "MATCH (n:V) RETURN n.emb AS v, n.id AS id" },
        { "sql", "SELECT emb AS v FROM V" }, { "opencypher", "MATCH (n:V) RETURN n.u_dtm AS a, n.u_date AS b" } }) {
      System.out.println(q[0] + ": " + q[1]);
      for (String ser : new String[] { null, "studio", "graph" })
        System.out.println("  serializer=" + ser + " -> " + post(q[0], q[1], ser));
      try (var rs = db.query(q[0], q[1])) {
        rs.stream().forEach(r -> System.out.println("  embedded -> " + r.toJSON()));
      }
    }
    server.stop();
  }

  static String post(String lang, String cmd, String ser) throws Exception {
    var o = new com.google.gson.JsonObject();
    o.addProperty("language", lang);
    o.addProperty("command", cmd);
    if (ser != null)
      o.addProperty("serializer", ser);
    var req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/query/p"))
        .header("Authorization", "Basic " + Base64.getEncoder().encodeToString(("root:" + PW).getBytes(StandardCharsets.UTF_8)))
        .POST(HttpRequest.BodyPublishers.ofString(o.toString())).build();
    String b = HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString()).body();
    return b.replaceAll(",\"user\":\"root\"|\"user\":\"root\",", "");
  }
}
