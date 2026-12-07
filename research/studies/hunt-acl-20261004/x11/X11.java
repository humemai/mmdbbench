import java.io.*;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.sql.*;
import java.util.*;
import org.neo4j.driver.*;
import com.mongodb.*;
import com.mongodb.client.*;
import org.bson.Document;
import com.arcadedb.server.grpc.*;
import io.grpc.*;

public class X11 {
  static String cut(String s) { return H.cut(String.valueOf(s), 150); }
  static String full = "[\"createRecord\",\"readRecord\",\"updateRecord\",\"deleteRecord\"]";
  static Connection pgc; static org.neo4j.driver.Driver bd; static MongoClient mc; static Socket rs; static OutputStream ros; static BufferedReader rin; static String token; static String sessId;
  static ArcadeDbServiceGrpc.ArcadeDbServiceBlockingStub gstub;
  static int n = 0;

  static String redis(String... cmd) throws Exception {
    StringBuilder sb = new StringBuilder("*" + cmd.length + "\r\n");
    for (String x : cmd) sb.append("$").append(x.getBytes(StandardCharsets.UTF_8).length).append("\r\n").append(x).append("\r\n");
    ros.write(sb.toString().getBytes(StandardCharsets.UTF_8)); ros.flush();
    return rin.readLine();
  }
  static void probe(String phase) {
    n++;
    String tag = "t" + n;
    try (Statement s = pgc.createStatement()) { s.execute("INSERT INTO Pub (name) VALUES ('pg-" + tag + "')"); System.out.println(phase + " PG   insert -> OK"); } catch (Exception e) { System.out.println(phase + " PG   insert -> " + cut(e.getMessage())); }
    try (org.neo4j.driver.Session s = bd.session(SessionConfig.forDatabase("acl"))) { s.run("CREATE (:Pub {name:'bolt-" + tag + "'})").consume(); System.out.println(phase + " BOLT insert -> OK"); } catch (Exception e) { System.out.println(phase + " BOLT insert -> " + cut(e.getClass().getSimpleName() + ": " + e.getMessage())); }
    try { mc.getDatabase("acl").getCollection("Dd").insertOne(new Document("name", "mongo-" + tag)); System.out.println(phase + " MONGO insert -> OK"); } catch (Exception e) { System.out.println(phase + " MONGO insert -> " + cut(e.getClass().getSimpleName() + ": " + e.getMessage())); }
    try { System.out.println(phase + " REDIS HSET -> " + cut(redis("HSET", "acl", "Pub", "{\"name\":\"redis-" + tag + "\"}"))); } catch (Exception e) { System.out.println(phase + " REDIS -> " + cut(e.toString())); }
    try { String[] r = H.http(null, null, "POST", "/api/v1/command/acl", "{\"language\":\"sql\",\"command\":\"INSERT INTO Pub SET name='http-bearer-" + tag + "'\"}", "Bearer " + token); System.out.println(phase + " HTTP bearer insert -> " + r[0] + " " + cut(r[1].replaceAll("\"requestId\":\"[^\"]*\",", ""))); } catch (Exception e) { System.out.println(phase + " HTTP bearer -> " + e); }
    try { String[] r = H.http(null, null, "POST", "/api/v1/command/acl", "{\"language\":\"sql\",\"command\":\"INSERT INTO Pub SET name='http-session-" + tag + "'\"}", "Bearer " + token, "arcadedb-session-id", sessId); System.out.println(phase + " HTTP open-tx-session insert -> " + r[0] + " " + cut(r[1].replaceAll("\"requestId\":\"[^\"]*\",", ""))); } catch (Exception e) { System.out.println(phase + " HTTP session -> " + e); }
    try { gstub.executeCommand(ExecuteCommandRequest.newBuilder().setDatabase("acl").setCommand("INSERT INTO Pub SET name='grpc-bearer-" + tag + "'").setCredentials(DatabaseCredentials.newBuilder().setUsername("u1user").setPassword("x").build()).build()); System.out.println(phase + " GRPC bearer insert -> OK"); } catch (StatusRuntimeException e) { System.out.println(phase + " GRPC bearer insert -> " + e.getStatus().getCode() + " " + cut(e.getStatus().getDescription())); }
  }
  public static void main(String[] a) throws Exception { try { main2(a); } catch (Throwable t) { t.printStackTrace(System.out); } finally { System.out.flush(); Runtime.getRuntime().halt(0); } }
  static void main2(String[] a) throws Exception {
    int pg = H.freePort(), bolt = H.freePort(), redis = H.freePort(), mongo = H.freePort(), gport = H.freePort();
    System.setProperty("arcadedb.postgres.port", String.valueOf(pg)); System.setProperty("arcadedb.postgres.host", "127.0.0.1");
    System.setProperty("arcadedb.bolt.port", String.valueOf(bolt)); System.setProperty("arcadedb.bolt.host", "127.0.0.1");
    System.setProperty("arcadedb.redis.port", String.valueOf(redis)); System.setProperty("arcadedb.redis.host", "127.0.0.1");
    System.setProperty("arcadedb.mongo.port", String.valueOf(mongo)); System.setProperty("arcadedb.mongo.host", "127.0.0.1");
    System.setProperty("arcadedb.grpc.port", String.valueOf(gport));
    H.start(a[0], "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin,Bolt:com.arcadedb.bolt.BoltProtocolPlugin,Redis:com.arcadedb.redis.RedisProtocolPlugin,MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin,GRPC:com.arcadedb.server.grpc.GrpcServerPlugin");
    H.serverCmd("root", H.ROOTPW, "create database acl");
    H.rootCmd("acl", "sql", "CREATE VERTEX TYPE Pub"); H.rootCmd("acl", "sql", "CREATE VERTEX TYPE Sec"); H.rootCmd("acl", "sql", "CREATE DOCUMENT TYPE Dd"); H.rootCmd("acl", "sql", "INSERT INTO Sec SET code='S1'");
    String u = "u1user";
    H.groupAndUser("acl", u, "[]", "{\"*\":{\"access\":" + full + "}}");
    // connect everything as u1user
    pgc = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:" + pg + "/acl?sslmode=disable&preferQueryMode=simple", u, H.pw(u));
    bd = GraphDatabase.driver("bolt://127.0.0.1:" + bolt, AuthTokens.basic(u, H.pw(u)));
    mc = MongoClients.create(MongoClientSettings.builder().applyConnectionString(new ConnectionString("mongodb://127.0.0.1:" + mongo + "/?serverSelectionTimeoutMS=5000"))
        .credential(MongoCredential.createPlainCredential(u, "acl", H.pw(u).toCharArray())).build());
    rs = new Socket("127.0.0.1", redis); rs.setSoTimeout(5000); ros = rs.getOutputStream(); rin = new BufferedReader(new InputStreamReader(rs.getInputStream()));
    System.out.println("REDIS AUTH " + redis("AUTH", u, H.pw(u))); System.out.println("REDIS SELECT " + redis("SELECT", "acl"));
    String[] lr = H.http(u, H.pw(u), "POST", "/api/v1/login", "{}"); token = new com.arcadedb.serializer.json.JSONObject(lr[1]).getString("token"); System.out.println("login " + lr[0]);
    String[] br = H.http(null, null, "POST", "/api/v1/begin/acl", null, "Bearer " + token); System.out.println("begin " + br[0]);
    sessId = null; // header id arrives in response header; use a direct request to capture
    java.net.http.HttpResponse<String> resp = java.net.http.HttpClient.newHttpClient().send(java.net.http.HttpRequest.newBuilder(java.net.URI.create("http://127.0.0.1:" + H.port + "/api/v1/begin/acl")).header("Authorization", "Bearer " + token).POST(java.net.http.HttpRequest.BodyPublishers.noBody()).build(), java.net.http.HttpResponse.BodyHandlers.ofString());
    sessId = resp.headers().firstValue("arcadedb-session-id").orElse(null); System.out.println("tx session " + resp.statusCode() + " id=" + (sessId != null));
    ManagedChannel ch = ManagedChannelBuilder.forAddress("127.0.0.1", gport).usePlaintext().build();
    Metadata md = new Metadata(); md.put(Metadata.Key.of("authorization", Metadata.ASCII_STRING_MARSHALLER), "Bearer " + token); md.put(Metadata.Key.of("x-arcade-database", Metadata.ASCII_STRING_MARSHALLER), "acl");
    gstub = ArcadeDbServiceGrpc.newBlockingStub(ch).withInterceptors(io.grpc.stub.MetadataUtils.newAttachHeadersInterceptor(md));

    String scen = System.getProperty("scen", "ALL");
    probe("A baseline (full access):          ");
    if (scen.equals("S1")) {
      System.out.println("--- S1: root deletes user u1user (group still full)");
      System.out.println(H.http("root", H.ROOTPW, "DELETE", "/api/v1/server/users?name=u1user", null)[0]);
      Thread.sleep(500);
      probe("S1 after user deleted:              ");
    } else if (scen.equals("S2")) {
      System.out.println("--- S2: root changes the password, THEN sets the group to read-only");
      System.out.println(H.http("root", H.ROOTPW, "PUT", "/api/v1/server/users?name=u1user", "{\"password\":\"another-pass-999\"}")[0]);
      Thread.sleep(300);
      System.out.println(H.http("root", H.ROOTPW, "POST", "/api/v1/server/groups", "{\"database\":\"acl\",\"name\":\"g_u1user\",\"access\":[],\"types\":{\"*\":{\"access\":[\"readRecord\"]}}}")[0]);
      Thread.sleep(500);
      probe("S2 after pw change + group read-only:");
    } else if (scen.equals("S3")) {
      System.out.println("--- S3: root removes the database grant of the user (PUT databases = {})");
      System.out.println(H.http("root", H.ROOTPW, "PUT", "/api/v1/server/users?name=u1user", "{\"databases\":{}}")[0]);
      Thread.sleep(500);
      probe("S3 after db grant removed:          ");
    }
    String[] r = H.rootCmd("acl", "sql", "SELECT name FROM Pub ORDER BY name"); System.out.println("root sees: " + cut(r[1].replace("{\"name\":", "")));
    ch.shutdownNow();
    H.server.stop();
  }
}
