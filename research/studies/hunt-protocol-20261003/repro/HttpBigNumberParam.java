import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.DocumentType;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;

import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Map;

public class HttpBigNumberParam {
  public static void main(String[] args) throws Exception {
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "repro-password");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    Database db = server.getOrCreateDatabase("repro");
    db.transaction(() -> {
      DocumentType t = db.getSchema().createDocumentType("T");
      t.createProperty("id", Type.LONG);
      t.createProperty("dec", Type.DECIMAL);
    });

    String insert = "INSERT INTO T SET id = :id, dec = :v, u = :v";
    String[] values = { "123456789012345678901234567890", "18446744073709551617", "1.23456789012345678901234567890" };
    for (int k = 0; k < values.length; k++) {
      final int id = k + 1;
      final BigDecimal v = new BigDecimal(values[k]);
      db.transaction(() -> db.command("sql", insert, Map.of("id", id, "v", v)).close());
      post("command", "{\"language\":\"sql\",\"command\":\"" + insert + "\",\"params\":{\"id\":" + (id + 10) + ",\"v\":" + values[k] + "}}");
    }
    try (ResultSet rs = db.query("sql", "SELECT FROM T ORDER BY id")) {
      rs.stream().forEach(r -> System.out.println("embedded read: id=" + r.getProperty("id") + (((Long) r.getProperty("id")) > 10 ? " (HTTP)    " : " (embedded)")
          + " dec=" + r.getProperty("dec") + ", u=" + r.getProperty("u") + " (" + r.getProperty("u").getClass().getSimpleName() + ")"));
    }

    String lookup = "SELECT id FROM T WHERE id = :id";
    try (ResultSet rs = db.query("sql", lookup, Map.of("id", new BigDecimal("18446744073709551617")))) {
      List<Object> ids = new ArrayList<>();
      rs.stream().forEach(r -> ids.add(r.getProperty("id")));
      System.out.println("embedded:  " + lookup + " {id: 18446744073709551617} -> " + ids);
    }
    System.out.println("HTTP:      " + lookup + " {id: 18446744073709551617} -> "
        + post("query", "{\"language\":\"sql\",\"command\":\"" + lookup + "\",\"params\":{\"id\":18446744073709551617}}"));
    server.stop();
  }

  static String post(String op, String body) throws Exception {
    HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/" + op + "/repro"))
        .header("Authorization", "Basic " + Base64.getEncoder().encodeToString("root:repro-password".getBytes(StandardCharsets.UTF_8)))
        .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body)).build();
    String answer = HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString()).body();
    return answer.substring(answer.indexOf("\"result\""), answer.indexOf("]") + 1);
  }
}
