import java.sql.*;
import com.arcadedb.server.grpc.*;
import io.grpc.*;
public class X12 {
  public static void main(String[] a) throws Exception { try { m(a); } finally { System.out.flush(); Runtime.getRuntime().halt(0); } }
  static void m(String[] a) throws Exception {
    int pg = H.freePort(), gport = H.freePort(), bolt = H.freePort();
    System.setProperty("arcadedb.postgres.port", String.valueOf(pg)); System.setProperty("arcadedb.postgres.host", "127.0.0.1");
    System.setProperty("arcadedb.bolt.port", String.valueOf(bolt)); System.setProperty("arcadedb.bolt.host", "127.0.0.1");
    System.setProperty("arcadedb.grpc.port", String.valueOf(gport));
    H.start(a[0], "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin,Bolt:com.arcadedb.bolt.BoltProtocolPlugin,GRPC:com.arcadedb.server.grpc.GrpcServerPlugin");
    H.serverCmd("root", H.ROOTPW, "create database acl"); H.rootCmd("acl", "sql", "CREATE DOCUMENT TYPE D"); H.rootCmd("acl", "sql", "INSERT INTO D SET v=1");
    System.out.println("create user ab via REST: " + H.http("root", H.ROOTPW, "POST", "/api/v1/server/users", "{\"name\":\"ab\",\"password\":\"abcdefgh\",\"databases\":{\"acl\":[\"admin\"]}}")[0]);
    System.out.println("HTTP query as ab: " + H.cmd("ab", "abcdefgh", "acl", "sql", "SELECT FROM D")[0]);
    try (Connection c = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:" + pg + "/acl?sslmode=disable", "ab", "abcdefgh"); Statement s = c.createStatement()) { s.execute("SELECT FROM D"); System.out.println("PG as ab: OK"); } catch (Exception e) { System.out.println("PG as ab: " + H.cut(e.getMessage(), 100)); }
    try (org.neo4j.driver.Driver d = org.neo4j.driver.GraphDatabase.driver("bolt://127.0.0.1:" + bolt, org.neo4j.driver.AuthTokens.basic("ab", "abcdefgh")); org.neo4j.driver.Session s = d.session(org.neo4j.driver.SessionConfig.forDatabase("acl"))) { s.run("MATCH (n:D) RETURN n").list(); System.out.println("Bolt as ab: OK"); } catch (Exception e) { System.out.println("Bolt as ab: " + H.cut(e.getMessage(), 100)); }
    ManagedChannel ch = ManagedChannelBuilder.forAddress("127.0.0.1", gport).usePlaintext().build();
    Metadata md = new Metadata(); md.put(Metadata.Key.of("x-arcade-user", Metadata.ASCII_STRING_MARSHALLER), "ab"); md.put(Metadata.Key.of("x-arcade-password", Metadata.ASCII_STRING_MARSHALLER), "abcdefgh"); md.put(Metadata.Key.of("x-arcade-database", Metadata.ASCII_STRING_MARSHALLER), "acl");
    var stub = ArcadeDbServiceGrpc.newBlockingStub(ch).withInterceptors(io.grpc.stub.MetadataUtils.newAttachHeadersInterceptor(md));
    DatabaseCredentials cr = DatabaseCredentials.newBuilder().setUsername("ab").setPassword("abcdefgh").build();
    try { stub.executeQuery(ExecuteQueryRequest.newBuilder().setDatabase("acl").setCredentials(cr).setQuery("SELECT FROM D").build()); System.out.println("gRPC data query as ab: OK"); } catch (StatusRuntimeException e) { System.out.println("gRPC data query as ab: " + e.getStatus()); }
    var admin = ArcadeDbAdminServiceGrpc.newBlockingStub(ch);
    try { admin.listDatabases(ListDatabasesRequest.newBuilder().setCredentials(cr).build()); System.out.println("gRPC admin ListDatabases as ab: OK"); } catch (StatusRuntimeException e) { System.out.println("gRPC admin ListDatabases as ab: " + e.getStatus()); }
    DatabaseCredentials bad = DatabaseCredentials.newBuilder().setUsername("ab").setPassword("wrongpass").build();
    try { admin.listDatabases(ListDatabasesRequest.newBuilder().setCredentials(bad).build()); } catch (StatusRuntimeException e) { System.out.println("gRPC admin ListDatabases, wrong password for ab: " + e.getStatus()); }
    DatabaseCredentials nouser = DatabaseCredentials.newBuilder().setUsername("nobody1").setPassword("wrongpass").build();
    try { admin.listDatabases(ListDatabasesRequest.newBuilder().setCredentials(nouser).build()); } catch (StatusRuntimeException e) { System.out.println("gRPC admin ListDatabases, unknown user nobody1: " + e.getStatus()); }
    // short-name user: does the error differ between "exists" and "does not exist"?
    DatabaseCredentials nouser2 = DatabaseCredentials.newBuilder().setUsername("xy").setPassword("wrongpass").build();
    try { admin.listDatabases(ListDatabasesRequest.newBuilder().setCredentials(nouser2).build()); } catch (StatusRuntimeException e) { System.out.println("gRPC admin ListDatabases, unknown short user xy: " + e.getStatus()); }
    H.server.stop();
  }
}
