// REMOVE WHEN: PR ArcadeData/arcadedb#10344 is merged or closed and its pre-verify comment is posted.
// Server in-process; CREATE INDEX ... UNIQUE through POST /api/v1/command: explicit SORTED and DEFAULT, 20k records each.
// java HttpSorted.java <dir>
import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.server.ArcadeDBServer;
import java.net.URI;
import java.net.http.*;
import java.util.*;

public class HttpSorted {
  public static void main(String[] a) throws Exception {
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, a[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, a[0] + "/databases");
    cfg.setValue(GlobalConfiguration.HA_ENABLED, false);
    cfg.setValue(GlobalConfiguration.SERVER_HTTP_INCOMING_PORT, 2491);
    cfg.setValue(GlobalConfiguration.SERVER_HTTP_INCOMING_HOST, "127.0.0.1");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "ibprobe12345");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    List<String> lines = new ArrayList<>();
    try {
      HttpClient c = HttpClient.newHttpClient();
      String auth = "Basic " + Base64.getEncoder().encodeToString("root:ibprobe12345".getBytes());
      for (String mode : new String[] { "SORTED", "DEFAULT" }) {
        String name = "ib" + mode.toLowerCase();
        Database db = server.getOrCreateDatabase(name);
        db.getSchema().createDocumentType("WORK");
        db.getSchema().getType("WORK").createProperty("id", com.arcadedb.schema.Type.STRING);
        db.transaction(() -> { for (int i = 0; i < 20000; i++) db.newDocument("WORK").set("id", "id-" + (i * 7919L % 1000003)).save(); });
        String cmd = "CREATE INDEX ON WORK (id) UNIQUE" + (mode.equals("SORTED") ? " METADATA {buildMode: 'SORTED'}" : "");
        var req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2491/api/v1/command/" + name)).header("Authorization", auth)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString("{\"language\":\"sql\",\"command\":\"" + cmd + "\"}")).build();
        var r = c.send(req, HttpResponse.BodyHandlers.ofString());
        boolean ex = db.getSchema().existsIndex("WORK[id]");
        String body = r.body().replace("\n", " "); if (body.length() > 220) body = body.substring(0, 220);
        lines.add("HTTPRESULT mode " + mode + " status " + r.statusCode() + " index exists " + ex
            + (ex ? " entries " + db.getSchema().getIndexByName("WORK[id]").countEntries() : "") + " body " + body);
      }
    } finally { server.stop(); }
    lines.forEach(System.out::println);
  }
}
