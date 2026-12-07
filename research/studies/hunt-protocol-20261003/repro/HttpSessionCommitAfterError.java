import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ArcadeDBServer;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;

public class HttpSessionCommitAfterError {
  static final HttpClient HTTP = HttpClient.newHttpClient();
  static final String AUTH = "Basic " + Base64.getEncoder().encodeToString("root:repro-password".getBytes(StandardCharsets.UTF_8));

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
    db.transaction(() -> db.getSchema().createDocumentType("T"));

    // embedded: the same three statements in one transaction
    db.begin();
    db.command("sql", "INSERT INTO T SET name = 'embedded-1'").close();
    try {
      db.command("sql", "INSERT INTO T SET name = 'embedded-2' WHERE").close();
    } catch (Exception e) {
      System.out.println("embedded: second statement failed: " + e.getClass().getSimpleName() + ", transaction active=" + db.isTransactionActive());
    }
    db.command("sql", "INSERT INTO T SET name = 'embedded-3'").close();
    db.commit();
    System.out.println("embedded: commit returned normally, stored " + names(db, "embedded%"));

    // HTTP: the same three statements in one /begin session
    HttpResponse<String> begin = send("begin", null, null);
    String session = begin.headers().firstValue("arcadedb-session-id").orElseThrow();
    System.out.println("HTTP /begin -> " + begin.statusCode());
    System.out.println("HTTP /command INSERT http-1 -> " + send("command", session, "INSERT INTO T SET name = 'http-1'").statusCode());
    System.out.println("HTTP /command INSERT http-2 WHERE (syntax error) -> " + send("command", session, "INSERT INTO T SET name = 'http-2' WHERE").statusCode());
    System.out.println("HTTP /command INSERT http-3 -> " + send("command", session, "INSERT INTO T SET name = 'http-3'").statusCode());
    System.out.println("  stored before /commit: " + names(db, "http%"));
    HttpResponse<String> commit = send("commit", session, null);
    System.out.println("HTTP /commit -> " + commit.statusCode() + " " + commit.body());
    System.out.println("  stored after /commit: " + names(db, "http%"));
    server.stop();
  }

  static List<String> names(Database db, String like) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "SELECT name FROM T WHERE name LIKE ? ORDER BY name", like)) {
      rs.stream().forEach(r -> out.add(r.getProperty("name")));
    }
    return out;
  }

  static HttpResponse<String> send(String op, String session, String sql) throws Exception {
    HttpRequest.Builder b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/" + op + "/repro")).header("Authorization", AUTH);
    if (session != null)
      b.header("arcadedb-session-id", session);
    b.POST(sql == null ? HttpRequest.BodyPublishers.noBody()
        : HttpRequest.BodyPublishers.ofString("{\"language\":\"sql\",\"command\":\"" + sql + "\"}"));
    return HTTP.send(b.build(), HttpResponse.BodyHandlers.ofString());
  }
}
