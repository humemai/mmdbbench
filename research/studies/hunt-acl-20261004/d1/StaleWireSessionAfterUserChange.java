import com.arcadedb.ContextConfiguration;
import com.arcadedb.server.ArcadeDBServer;
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.SessionConfig;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.Statement;
import java.util.Base64;

/**
 * One user, connected over Postgres, Bolt, MongoDB and Redis. Then the administrator deletes the user, narrows its
 * grants, or rotates its password and narrows the group. HTTP Basic (same credentials) is the oracle.
 */
public class StaleWireSessionAfterUserChange {
  static final String ROOT_PW = "repro-password-1";
  static int http, pg, bolt, redisPort, mongo;
  static final HttpClient HC = HttpClient.newHttpClient();
  static final String FULL = "[\"createRecord\",\"readRecord\",\"updateRecord\",\"deleteRecord\"]";

  static int freePort() throws Exception { try (ServerSocket s = new ServerSocket(0)) { return s.getLocalPort(); } }

  static String[] http(String user, String pw, String method, String path, String body) throws Exception {
    HttpRequest.Builder b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + http + path)).header("Content-Type", "application/json")
        .header("Authorization", "Basic " + Base64.getEncoder().encodeToString((user + ":" + pw).getBytes(StandardCharsets.UTF_8)));
    b.method(method, body == null ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofString(body));
    HttpResponse<String> r = HC.send(b.build(), HttpResponse.BodyHandlers.ofString());
    return new String[] { String.valueOf(r.statusCode()), r.body() };
  }

  static String root(String method, String path, String body) throws Exception { return http("root", ROOT_PW, method, path, body)[0]; }

  static String sql(String user, String pw, String text) throws Exception {
    String[] r = http(user, pw, "POST", "/api/v1/command/acl", "{\"language\":\"sql\",\"command\":\"" + text.replace("\"", "\\\"") + "\"}");
    String detail = r[1].replaceAll(".*\"detail\":\"([^\"]*)\".*", "$1");
    return r[0] + (r[0].equals("200") ? "" : " " + (detail.length() > 80 ? detail.substring(0, 80) : detail));
  }

  static String redis(OutputStream os, BufferedReader in, String... cmd) throws Exception {
    StringBuilder sb = new StringBuilder("*" + cmd.length + "\r\n");
    for (String x : cmd) sb.append("$").append(x.getBytes(StandardCharsets.UTF_8).length).append("\r\n").append(x).append("\r\n");
    os.write(sb.toString().getBytes(StandardCharsets.UTF_8));
    os.flush();
    return in.readLine();
  }

  static String grant(String user, String types) throws Exception {
    return root("POST", "/api/v1/server/groups", "{\"database\":\"acl\",\"name\":\"g_" + user + "\",\"access\":[],\"types\":" + types + "}");
  }

  static void scenario(String title, String user, String change) throws Exception {
    String pw = "first-password-1";
    grant(user, "{\"*\":{\"access\":" + FULL + "}}");
    root("POST", "/api/v1/server/users", "{\"name\":\"" + user + "\",\"password\":\"" + pw + "\",\"databases\":{\"acl\":[\"g_" + user + "\"]}}");
    try (Connection c = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:" + pg + "/acl?sslmode=disable&preferQueryMode=simple", user, pw);
        org.neo4j.driver.Driver bd = GraphDatabase.driver("bolt://127.0.0.1:" + bolt, AuthTokens.basic(user, pw));
        MongoClient mc = MongoClients.create(MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString("mongodb://127.0.0.1:" + mongo + "/?serverSelectionTimeoutMS=5000"))
            .credential(MongoCredential.createPlainCredential(user, "acl", pw.toCharArray())).build());
        Socket rs = new Socket("127.0.0.1", redisPort)) {
      OutputStream ros = rs.getOutputStream();
      BufferedReader rin = new BufferedReader(new InputStreamReader(rs.getInputStream(), StandardCharsets.UTF_8));
      redis(ros, rin, "AUTH", user, pw);
      redis(ros, rin, "SELECT", "acl");
      System.out.println("=== " + title);
      for (int round = 0; round < 2; round++) {
        String tag = user + "-" + (round == 0 ? "before" : "after");
        if (round == 1) {
          switch (change) {
            case "delete" -> System.out.println("admin: DELETE /api/v1/server/users -> " + root("DELETE", "/api/v1/server/users?name=" + user, null));
            case "revoke-db" -> System.out.println("admin: PUT /api/v1/server/users databases={} -> " + root("PUT", "/api/v1/server/users?name=" + user, "{\"databases\":{}}"));
            case "rotate-then-narrow" -> {
              pw = "second-password-2";
              System.out.println("admin: PUT /api/v1/server/users password -> " + root("PUT", "/api/v1/server/users?name=" + user, "{\"password\":\"" + pw + "\"}"));
              System.out.println("admin: POST /api/v1/server/groups readRecord only -> " + grant(user, "{\"*\":{\"access\":[\"readRecord\"]}}"));
            }
            case "narrow-only" -> System.out.println("admin: POST /api/v1/server/groups readRecord only -> " + grant(user, "{\"*\":{\"access\":[\"readRecord\"]}}"));
          }
          Thread.sleep(500);
        }
        String r;
        try (Statement s = c.createStatement()) { s.execute("INSERT INTO Pub (name) VALUES ('pg-" + tag + "')"); r = "OK"; } catch (Exception e) { r = "refused: " + first(e.getMessage()); }
        System.out.println("  " + (round == 0 ? "before" : "after ") + " postgres insert: " + r);
        try (org.neo4j.driver.Session s = bd.session(SessionConfig.forDatabase("acl"))) { s.run("CREATE (:Pub {name:'bolt-" + tag + "'})").consume(); r = "OK"; } catch (Exception e) { r = "refused: " + first(e.getMessage()); }
        System.out.println("  " + (round == 0 ? "before" : "after ") + " bolt     insert: " + r);
        try { mc.getDatabase("acl").getCollection("Dd").insertOne(new Document("name", "mongo-" + tag)); r = "OK"; } catch (Exception e) { r = "refused: " + first(e.getMessage()); }
        System.out.println("  " + (round == 0 ? "before" : "after ") + " mongodb  insert: " + r);
        r = redis(ros, rin, "HSET", "acl", "Pub", "{\"name\":\"redis-" + tag + "\"}");
        System.out.println("  " + (round == 0 ? "before" : "after ") + " redis    insert: " + (r.startsWith(":") ? "OK" : "refused: " + first(r)));
        System.out.println("  " + (round == 0 ? "before" : "after ") + " http     insert (Basic, same user): " + sql(user, pw, "INSERT INTO Pub SET name='http-" + tag + "'"));
      }
    }
    StringBuilder written = new StringBuilder();
    for (String type : new String[] { "Pub", "Dd" }) {
      String[] rows = http("root", ROOT_PW, "POST", "/api/v1/command/acl", "{\"language\":\"sql\",\"command\":\"SELECT name FROM " + type + " WHERE name LIKE '%" + user + "-after'\"}");
      written.append(rows[1].replaceAll(".*\"result\":\\[(.*)\\],\"limit.*", "$1").replace("{\"name\":", "").replace("}", ""));
      if (type.equals("Pub")) written.append(" ");
    }
    System.out.println("  rows written by '" + user + "' after the change: " + written.toString().trim());
  }

  static String first(String s) { s = String.valueOf(s).replace('\n', ' '); return s.length() > 90 ? s.substring(0, 90) : s; }

  public static void main(String[] args) throws Exception {
    try {
      http = freePort(); pg = freePort(); bolt = freePort(); redisPort = freePort(); mongo = freePort();
      ContextConfiguration config = new ContextConfiguration();
      config.setValue("arcadedb.server.rootPath", args[0]);
      config.setValue("arcadedb.server.rootPassword", ROOT_PW);
      config.setValue("arcadedb.server.httpIncomingHost", "127.0.0.1");
      config.setValue("arcadedb.server.httpIncomingPort", http);
      config.setValue("arcadedb.postgres.host", "127.0.0.1");
      config.setValue("arcadedb.postgres.port", pg);
      config.setValue("arcadedb.bolt.host", "127.0.0.1");
      config.setValue("arcadedb.bolt.port", bolt);
      config.setValue("arcadedb.redis.host", "127.0.0.1");
      config.setValue("arcadedb.redis.port", redisPort);
      config.setValue("arcadedb.mongo.host", "127.0.0.1");
      config.setValue("arcadedb.mongo.port", mongo);
      config.setValue("arcadedb.server.plugins", "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin,Bolt:com.arcadedb.bolt.BoltProtocolPlugin,"
          + "Redis:com.arcadedb.redis.RedisProtocolPlugin,MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin");
      ArcadeDBServer server = new ArcadeDBServer(config);
      server.start();
      http("root", ROOT_PW, "POST", "/api/v1/server", "{\"command\":\"create database acl\"}");
      sql("root", ROOT_PW, "CREATE VERTEX TYPE Pub");
      sql("root", ROOT_PW, "CREATE DOCUMENT TYPE Dd");
      System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
      scenario("1. the user is deleted while connected", "s1user", "delete");
      scenario("2. the user's database grant is removed while connected", "s2user", "revoke-db");
      scenario("3. the password is rotated, then the group is narrowed to readRecord", "s3user", "rotate-then-narrow");
      scenario("4. control: the group is narrowed to readRecord, no password change", "s4user", "narrow-only");
      server.stop();
    } finally {
      System.out.flush();
      Runtime.getRuntime().halt(0);
    }
  }
}
