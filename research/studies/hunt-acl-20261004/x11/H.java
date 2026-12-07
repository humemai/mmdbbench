import com.arcadedb.ContextConfiguration;
import com.arcadedb.server.ArcadeDBServer;
import java.net.*;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public class H {
  public static final String ROOTPW = "repro-password-1";
  public static ArcadeDBServer server;
  public static int port;
  static HttpClient hc = HttpClient.newHttpClient();

  public static ArcadeDBServer start(String root, String plugins) throws Exception {
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", root);
    config.setValue("arcadedb.server.rootPassword", ROOTPW);
    if (plugins != null) config.setValue("arcadedb.server.plugins", plugins);
    try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
    config.setValue("arcadedb.server.httpIncomingPort", port);
    config.setValue("arcadedb.server.httpIncomingHost", "127.0.0.1");
    server = new ArcadeDBServer(config);
    server.start();
    return server;
  }
  public static int freePort() throws Exception { try (ServerSocket s = new ServerSocket(0)) { return s.getLocalPort(); } }

  public static String[] http(String user, String pw, String method, String path, String body, String... extra) throws Exception {
    HttpRequest.Builder b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path));
    if (extra.length > 0) b.header("Authorization", extra[0]);
    for (int i = 1; i + 1 < extra.length; i += 2) b.header(extra[i], extra[i + 1]);
    if (user != null) b.header("Authorization", "Basic " + Base64.getEncoder().encodeToString((user + ":" + pw).getBytes(StandardCharsets.UTF_8)));
    b.header("Content-Type", "application/json");
    b.method(method, body == null ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofString(body));
    HttpResponse<String> r = hc.send(b.build(), HttpResponse.BodyHandlers.ofString());
    return new String[] { String.valueOf(r.statusCode()), r.body() };
  }
  public static String esc(String s) { return s.replace("\\", "\\\\").replace("\"", "\\\""); }
  public static String[] cmd(String user, String pw, String db, String lang, String text) throws Exception {
    return http(user, pw, "POST", "/api/v1/command/" + db, "{\"language\":\"" + lang + "\",\"command\":\"" + esc(text) + "\"}");
  }
  public static String[] rootCmd(String db, String lang, String text) throws Exception { return cmd("root", ROOTPW, db, lang, text); }
  public static String[] serverCmd(String user, String pw, String text) throws Exception {
    return http(user, pw, "POST", "/api/v1/server", "{\"command\":\"" + esc(text) + "\"}");
  }
  public static String cut(String s, int n) { s = s.replace('\n', ' '); return s.length() > n ? s.substring(0, n) + "..." : s; }

  /** create a group and a user with that group in database db. types: JSON of types. */
  public static void groupAndUser(String db, String user, String access, String types) throws Exception {
    String g = "{\"database\":\"" + db + "\",\"name\":\"g_" + user + "\",\"access\":" + access + ",\"types\":" + types + "}";
    String[] r = http("root", ROOTPW, "POST", "/api/v1/server/groups", g);
    if (!r[0].equals("200")) System.out.println("GROUP FAIL " + user + " " + r[0] + " " + cut(r[1], 200));
    r = http("root", ROOTPW, "POST", "/api/v1/server/users", "{\"name\":\"" + user + "\",\"password\":\"pw-" + user + "-123456\",\"databases\":{\"" + db + "\":[\"g_" + user + "\"]}}");
    if (!r[0].equals("201") && !r[0].equals("200")) System.out.println("USER FAIL " + user + " " + r[0] + " " + cut(r[1], 200));
  }
  public static String pw(String user) { return "pw-" + user + "-123456"; }
}
