import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;
import java.math.BigDecimal;
import java.net.URI;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.time.*;
import java.util.*;

public class Probe2 {
  static String PW = UUID.randomUUID().toString();
  public static void main(String[] args) throws Exception {
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, PW);
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    Database db = server.getOrCreateDatabase("p");
    db.transaction(() -> { var v = db.getSchema().createVertexType("V"); v.createProperty("dtn", Type.DATETIME_NANOS); v.createProperty("dec", Type.DECIMAL); v.createProperty("dt", Type.DATE); });
    db.transaction(() -> {
      MutableVertex vx = db.newVertex("V").set("id", 1).set("l", 9007199254740993L).set("dec", new BigDecimal("123456789012345678901234567890.5"))
        .set("udec", new BigDecimal("1.10")).set("dtn", LocalDateTime.of(2026,10,3,12,34,56,123456789)).set("udtn", LocalDateTime.of(1960,1,1,0,0,0,1))
        .set("dt", LocalDate.of(1969,7,20)).set("udt", LocalDate.of(1969,7,20)).set("f", Float.NaN).set("bin", new byte[]{1,(byte)255})
        .set("lst", new ArrayList<>(List.of(LocalDateTime.of(2026,1,1,0,0,0,5000), 1L)));
      vx.save();
    });
    for (String[] q : new String[][] { { "sql", "SELECT FROM V" }, { "opencypher", "MATCH (n:V) RETURN n" }, { "opencypher", "MATCH (n:V) RETURN n.dtn AS dtn, n.udtn AS udtn, n.udt AS udt, n.lst AS lst, n.dec AS dec" },
        { "sql", "SELECT dtn, udtn, udt, lst, dec, udec FROM V" } }) {
      System.out.println(q[0] + ": " + q[1]);
      for (String mode : new String[] { "json", "ndjson", "json+typeHints" })
        System.out.println("  " + mode + " -> " + post(q[0], q[1], mode));
    }
    server.stop();
    System.exit(0);
  }
  static String post(String lang, String cmd, String mode) throws Exception {
    var o = new com.google.gson.JsonObject();
    o.addProperty("language", lang); o.addProperty("command", cmd);
    if (mode.contains("typeHints")) o.addProperty("typeHints", true);
    var b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/query/p"))
        .header("Authorization", "Basic " + Base64.getEncoder().encodeToString(("root:" + PW).getBytes(StandardCharsets.UTF_8)));
    if (mode.equals("ndjson")) b.header("Accept", "application/x-ndjson");
    String body = HttpClient.newHttpClient().send(b.POST(HttpRequest.BodyPublishers.ofString(o.toString())).build(), HttpResponse.BodyHandlers.ofString()).body();
    return body.replace("\n", " \\n ");
  }
}
