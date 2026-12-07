import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ArcadeDBServer;

import java.net.ServerSocket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

public class GraphqlSupplementaryChar {
  static Database db;

  static String run(String query) {
    try (ResultSet rs = db.query("graphql", query)) {
      StringBuilder sb = new StringBuilder();
      while (rs.hasNext()) sb.append(rs.next().<String>getProperty("title")).append(' ');
      return "rows: " + sb.toString().trim();
    } catch (Exception e) {
      return e.getClass().getSimpleName() + ": " + e.getMessage().split("\n")[0];
    }
  }

  public static void main(String[] args) throws Exception {
    System.out.println("ArcadeDB " + Constants.getRawVersion() + " (" + Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "repro-password");
    int port;
    try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
    config.setValue("arcadedb.server.httpIncomingPort", port);
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    try {
      db = server.getOrCreateDatabase("gdb");
      db.command("sql", "CREATE DOCUMENT TYPE Note").close();
      db.command("sql", "CREATE PROPERTY Note.title STRING").close();
      db.command("sql", "INSERT INTO Note SET title = :t", Map.of("t", "café")).close();                  // U+00E9, one UTF-16 unit
      db.command("sql", "INSERT INTO Note SET title = :t", Map.of("t", "smile 😀")).close();          // U+1F600, a surrogate pair
      db.command("graphql", "type Query { notes(title: String): [Note] } type Note { title: String }").close();

      System.out.println("BMP character, raw:         " + run("{ notes(title: \"café\") { title } }"));
      System.out.println("U+1F600, raw in the query:  " + run("{ notes(title: \"smile 😀\") { title } }"));
      System.out.println("U+1F600, as \\uD83D\\uDE00:   " + run("{ notes(title: \"smile \\uD83D\\uDE00\") { title } }"));
      System.out.println("U+1F600 in a comment:       " + run("{ notes(title: \"café\") { title } } # 😀"));

      // the same query over HTTP
      String body = "{\"language\":\"graphql\",\"command\":" + quote("{ notes(title: \"smile 😀\") { title } }") + "}";
      HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/v1/query/gdb"))
          .header("Authorization", "Basic " + Base64.getEncoder().encodeToString("root:repro-password".getBytes(StandardCharsets.UTF_8)))
          .header("Content-Type", "application/json")
          .POST(HttpRequest.BodyPublishers.ofString(body, StandardCharsets.UTF_8)).build();
      HttpResponse<String> resp = HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
      System.out.println("HTTP POST /api/v1/query/gdb -> " + resp.statusCode() + " " + resp.body());
    } finally {
      server.stop();
    }
    System.exit(0);
  }

  static String quote(String s) {
    StringBuilder sb = new StringBuilder("\"");
    for (char c : s.toCharArray()) {
      if (c == '"' || c == '\\') sb.append('\\').append(c);
      else sb.append(c);
    }
    return sb.append('"').toString();
  }
}
