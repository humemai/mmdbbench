import com.arcadedb.server.grpc.*;
import com.arcadedb.server.security.ServerSecurityException;
import com.arcadedb.server.security.credential.DefaultCredentialsValidator;
import io.grpc.*;
import java.util.concurrent.TimeUnit;

public class X7 {
  static void show(String label, String[] r) { System.out.println(label + " -> " + r[0] + " " + H.cut(r[1], 200)); }
  public static void main(String[] a) throws Exception {
    int gport = H.freePort();
    System.setProperty("arcadedb.grpc.port", String.valueOf(gport));
    H.start(a[0], "GRPC:com.arcadedb.server.grpc.GrpcServerPlugin");
    H.serverCmd("root", H.ROOTPW, "create database acl");
    System.out.println("--- default policy: user name 4..256, password 8..256 (docs: how-to/operations/policy.adoc)");
    show("HTTP POST /server/users name='ab' pw='abcdefgh'", H.http("root", H.ROOTPW, "POST", "/api/v1/server/users", "{\"name\":\"ab\",\"password\":\"abcdefgh\"}"));
    show("HTTP command 'create user' name='cd' pw='abcdefgh'", H.serverCmd("root", H.ROOTPW, "create user {\"name\":\"cd\",\"password\":\"abcdefgh\"}"));
    ManagedChannel ch = ManagedChannelBuilder.forAddress("127.0.0.1", gport).usePlaintext().build();
    var admin = ArcadeDbAdminServiceGrpc.newBlockingStub(ch).withDeadlineAfter(20, TimeUnit.SECONDS);
    DatabaseCredentials root = DatabaseCredentials.newBuilder().setUsername("root").setPassword(H.ROOTPW).build();
    try { admin.createUser(CreateUserRequest.newBuilder().setCredentials(root).setUser("ef").setPassword("abcdefgh").build()); System.out.println("gRPC CreateUser name='ef' -> OK"); }
    catch (StatusRuntimeException e) { System.out.println("gRPC CreateUser name='ef' -> " + e.getStatus()); }
    System.out.println("users now: " + H.cut(H.http("root", H.ROOTPW, "GET", "/api/v1/server/users", null)[1], 300));
    System.out.println("--- login of the user the REST route created ('ab') through each door");
    show("HTTP GET /api/v1/server?mode=basic as ab", H.http("ab", "abcdefgh", "GET", "/api/v1/server?mode=basic", null));
    DatabaseCredentials ab = DatabaseCredentials.newBuilder().setUsername("ab").setPassword("abcdefgh").build();
    try { System.out.println("gRPC admin ListDatabases as ab -> OK " + admin.listDatabases(ListDatabasesRequest.newBuilder().setCredentials(ab).build()).getDatabasesList()); }
    catch (StatusRuntimeException e) { System.out.println("gRPC admin ListDatabases as ab -> " + e.getStatus()); }

    System.out.println("--- custom policy (docs example shape): reject password 'password1'");
    H.server.getSecurity().setCredentialsValidator(new DefaultCredentialsValidator() {
      @Override public void validateCredentials(String u, String p) throws ServerSecurityException {
        if ("password1".equals(p)) throw new ServerSecurityException("Guess who was not attending security lesson!");
        super.validateCredentials(u, p);
      }
    });
    show("HTTP POST /server/users name='custom1' pw='password1'", H.http("root", H.ROOTPW, "POST", "/api/v1/server/users", "{\"name\":\"custom1\",\"password\":\"password1\"}"));
    show("HTTP command 'create user' name='custom2' pw='password1'", H.serverCmd("root", H.ROOTPW, "create user {\"name\":\"custom2\",\"password\":\"password1\"}"));
    try { admin.createUser(CreateUserRequest.newBuilder().setCredentials(root).setUser("custom3").setPassword("password1").build()); System.out.println("gRPC CreateUser name='custom3' -> OK"); }
    catch (StatusRuntimeException e) { System.out.println("gRPC CreateUser name='custom3' -> " + e.getStatus()); }
    System.out.println("users now: " + H.cut(H.http("root", H.ROOTPW, "GET", "/api/v1/server/users", null)[1], 400));
    ch.shutdownNow();
    H.server.stop();
  }
}
