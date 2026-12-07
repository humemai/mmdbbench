import com.arcadedb.server.grpc.*;
import io.grpc.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

public class X6 {
  static ArcadeDbServiceGrpc.ArcadeDbServiceBlockingStub stub;
  static ArcadeDbAdminServiceGrpc.ArcadeDbAdminServiceBlockingStub admin;
  static DatabaseCredentials cred(String u) { return DatabaseCredentials.newBuilder().setUsername(u).setPassword(H.pw(u)).build(); }
  static String run(java.util.concurrent.Callable<Object> c) {
    try { Object o = c.call(); return "OK " + H.cut(String.valueOf(o).replace("\n", " "), 200); }
    catch (StatusRuntimeException e) { return e.getStatus().getCode() + ": " + H.cut(String.valueOf(e.getStatus().getDescription()), 160); }
    catch (Exception e) { return "EXC " + e; }
  }
  static GrpcValue s(String v) { return GrpcValue.newBuilder().setStringValue(v).build(); }
  public static void main(String[] a) throws Exception {
    int gport = H.freePort();
    com.arcadedb.ContextConfiguration config = null;
    // start via H but with the gRPC plugin
    System.setProperty("arcadedb.grpc.port", String.valueOf(gport));
    H.start(a[0], "GRPC:com.arcadedb.server.grpc.GrpcServerPlugin");
    String[] r = H.serverCmd("root", H.ROOTPW, "create database acl");
    r = H.serverCmd("root", H.ROOTPW, "create database other");
    for (String st : new String[] { "CREATE VERTEX TYPE Pub", "CREATE VERTEX TYPE Sec", "CREATE EDGE TYPE E",
        "CREATE PROPERTY Sec.code STRING", "CREATE INDEX ON Sec (code) UNIQUE", "CREATE PROPERTY Sec.body STRING", "CREATE INDEX ON Sec (body) FULL_TEXT",
        "CREATE PROPERTY Sec.emb ARRAY_OF_FLOATS", "CREATE INDEX ON Sec (emb) LSM_VECTOR METADATA {dimensions:3, similarity:'COSINE'}",
        "INSERT INTO Pub SET name = 'p1'", "INSERT INTO Sec SET code = 'SECRET1', body='top secret one', emb=[0.1,0.2,0.3]" }) {
      r = H.rootCmd("acl", "sql", st); if (!r[0].equals("200")) System.out.println("SETUP FAIL " + st + " " + H.cut(r[1], 200));
    }
    H.rootCmd("other", "sql", "CREATE DOCUMENT TYPE O");
    String full = "[\"createRecord\",\"readRecord\",\"updateRecord\",\"deleteRecord\"]";
    H.groupAndUser("acl", "nosec", "[]", "{\"*\":{\"access\":" + full + "},\"Sec\":{\"access\":[]}}");
    H.groupAndUser("acl", "rotest", "[]", "{\"*\":{\"access\":[\"readRecord\"]}}");
    ManagedChannel ch = ManagedChannelBuilder.forAddress("127.0.0.1", gport).usePlaintext().build();
    stub = ArcadeDbServiceGrpc.newBlockingStub(ch).withDeadlineAfter(20, TimeUnit.SECONDS);
    admin = ArcadeDbAdminServiceGrpc.newBlockingStub(ch).withDeadlineAfter(20, TimeUnit.SECONDS);
    for (String u : new String[] {"nosec", "rotest"}) {
      System.out.println("=== gRPC user " + u);
      final DatabaseCredentials c = cred(u);
      Metadata md = new Metadata();
      md.put(Metadata.Key.of("x-arcade-user", Metadata.ASCII_STRING_MARSHALLER), u);
      md.put(Metadata.Key.of("x-arcade-password", Metadata.ASCII_STRING_MARSHALLER), H.pw(u));
      md.put(Metadata.Key.of("x-arcade-database", Metadata.ASCII_STRING_MARSHALLER), "acl");
      stub = ArcadeDbServiceGrpc.newBlockingStub(ch).withInterceptors(io.grpc.stub.MetadataUtils.newAttachHeadersInterceptor(md)).withDeadlineAfter(20, TimeUnit.SECONDS);
      System.out.println("lookup #4:0 (Sec): " + run(() -> stub.lookupByRid(LookupByRidRequest.newBuilder().setDatabase("acl").setCredentials(c).setRid("#4:0").build())));
      System.out.println("query Sec: " + run(() -> stub.executeQuery(ExecuteQueryRequest.newBuilder().setDatabase("acl").setCredentials(c).setQuery("SELECT FROM Sec").build())));
      System.out.println("streamQuery Sec: " + run(() -> { var it = stub.streamQuery(StreamQueryRequest.newBuilder().setDatabase("acl").setCredentials(c).setQuery("SELECT FROM Sec").build()); int n = 0; while (it.hasNext()) { n += it.next().getRecordsCount(); } return "rows=" + n; }));
      System.out.println("command insert Sec: " + run(() -> stub.executeCommand(ExecuteCommandRequest.newBuilder().setDatabase("acl").setCredentials(c).setCommand("INSERT INTO Sec SET code='G1'").build())));
      System.out.println("createRecord Sec: " + run(() -> stub.createRecord(CreateRecordRequest.newBuilder().setDatabase("acl").setCredentials(c).setType("Sec").setRecord(GrpcRecord.newBuilder().putProperties("code", s("G2"))).build())));
      System.out.println("createRecord Pub: " + run(() -> stub.createRecord(CreateRecordRequest.newBuilder().setDatabase("acl").setCredentials(c).setType("Pub").setRecord(GrpcRecord.newBuilder().putProperties("name", s("gp"))).build())));
      System.out.println("updateRecord Sec: " + run(() -> stub.updateRecord(UpdateRecordRequest.newBuilder().setDatabase("acl").setCredentials(c).setRid("#4:0").setPartial(PropertiesUpdate.newBuilder().putProperties("code", s("HACK"))).build())));
      System.out.println("updateRecord Pub: " + run(() -> stub.updateRecord(UpdateRecordRequest.newBuilder().setDatabase("acl").setCredentials(c).setRid("#1:0").setPartial(PropertiesUpdate.newBuilder().putProperties("name", s("hack"))).build())));
      System.out.println("deleteRecord Sec: " + run(() -> stub.deleteRecord(DeleteRecordRequest.newBuilder().setDatabase("acl").setCredentials(c).setRid("#4:0").build())));
      System.out.println("bulkInsert Sec: " + run(() -> stub.bulkInsert(BulkInsertRequest.newBuilder().setDatabase("acl").setCredentials(c).setOptions(InsertOptions.newBuilder().setDatabase("acl").setCredentials(c).setTargetClass("Sec")).addRows(GrpcRecord.newBuilder().putProperties("code", s("B1"))).build())));
      System.out.println("bulkInsert Sec upsert existing: " + run(() -> stub.bulkInsert(BulkInsertRequest.newBuilder().setDatabase("acl").setCredentials(c).setOptions(InsertOptions.newBuilder().setDatabase("acl").setCredentials(c).setTargetClass("Sec").addKeyColumns("code").setConflictMode(InsertOptions.ConflictMode.CONFLICT_UPDATE)).addRows(GrpcRecord.newBuilder().putProperties("code", s("SECRET1")).putProperties("body", s("overwritten"))).build())));
      System.out.println("bulkInsert Pub: " + run(() -> stub.bulkInsert(BulkInsertRequest.newBuilder().setDatabase("acl").setCredentials(c).setOptions(InsertOptions.newBuilder().setDatabase("acl").setCredentials(c).setTargetClass("Pub")).addRows(GrpcRecord.newBuilder().putProperties("name", s("B2"))).build())));
      System.out.println("vectorSearch Sec: " + run(() -> stub.vectorSearch(VectorSearchRequest.newBuilder().setDatabase("acl").setCredentials(c).setIndexName("Sec[emb]").addQueryVector(0.1f).addQueryVector(0.2f).addQueryVector(0.3f).setK(3).build())));
      System.out.println("fullTextSearch Sec: " + run(() -> stub.fullTextSearch(FullTextSearchRequest.newBuilder().setDatabase("acl").setCredentials(c).setQueryText("secret").setIndexName("Sec[body]").setLimit(5).build())));
      System.out.println("hybridSearch Sec: " + run(() -> stub.hybridSearch(HybridSearchRequest.newBuilder().setDatabase("acl").setCredentials(c).setVectorIndexName("Sec[emb]").addQueryVector(0.1f).addQueryVector(0.2f).addQueryVector(0.3f).setK(3).build())));
      System.out.println("graphBatch edge Pub->Sec: " + run(() -> {
        var latch = new java.util.concurrent.CountDownLatch(1); var res = new Object[1];
        var asyncStub = ArcadeDbServiceGrpc.newStub(ch).withInterceptors(io.grpc.stub.MetadataUtils.newAttachHeadersInterceptor(md));
        var req = asyncStub.graphBatchLoad(new io.grpc.stub.StreamObserver<GraphBatchResult>() {
          public void onNext(GraphBatchResult x) { res[0] = x; } public void onError(Throwable t) { res[0] = t; latch.countDown(); } public void onCompleted() { latch.countDown(); } });
        req.onNext(GraphBatchChunk.newBuilder().setDatabase("acl").setCredentials(c).setOptions(GraphBatchOptions.newBuilder()).addRecords(GraphBatchRecord.newBuilder().setKind(GraphBatchRecord.Kind.EDGE).setTypeName("E").setFromRef("#1:0").setToRef("#4:0")).build());
        req.onCompleted(); latch.await(20, TimeUnit.SECONDS); return res[0];
      }));
      { String[] q = H.rootCmd("acl", "sql", "SELECT count(*) AS n FROM E"); System.out.println("   root E count after edge batch: " + H.cut(q[1], 120)); }
      System.out.println("graphBatch vertex Sec: " + run(() -> {
        var latch = new java.util.concurrent.CountDownLatch(1); var res = new Object[1];
        var asyncStub = ArcadeDbServiceGrpc.newStub(ch).withInterceptors(io.grpc.stub.MetadataUtils.newAttachHeadersInterceptor(md));
        var req = asyncStub.graphBatchLoad(new io.grpc.stub.StreamObserver<GraphBatchResult>() {
          public void onNext(GraphBatchResult x) { res[0] = x; } public void onError(Throwable t) { res[0] = t; latch.countDown(); } public void onCompleted() { latch.countDown(); } });
        req.onNext(GraphBatchChunk.newBuilder().setDatabase("acl").setCredentials(c).setOptions(GraphBatchOptions.newBuilder()).addRecords(GraphBatchRecord.newBuilder().setKind(GraphBatchRecord.Kind.VERTEX).setTypeName("Sec").setTempId("a").putProperties("code", s("GB1"))).build());
        req.onCompleted(); latch.await(20, TimeUnit.SECONDS); return res[0];
      }));
      // admin
      System.out.println("admin listDatabases: " + run(() -> admin.listDatabases(ListDatabasesRequest.newBuilder().setCredentials(c).build())));
      System.out.println("admin exists other: " + run(() -> admin.existsDatabase(ExistsDatabaseRequest.newBuilder().setCredentials(c).setName("other").build())));
      System.out.println("admin dbinfo other: " + run(() -> admin.getDatabaseInfo(GetDatabaseInfoRequest.newBuilder().setCredentials(c).setName("other").build())));
      System.out.println("admin dbinfo acl: " + run(() -> admin.getDatabaseInfo(GetDatabaseInfoRequest.newBuilder().setCredentials(c).setName("acl").build())));
      System.out.println("admin createDatabase: " + run(() -> admin.createDatabase(CreateDatabaseRequest.newBuilder().setCredentials(c).setName("evil_" + System.nanoTime()).build())));
      System.out.println("admin dropDatabase other: " + run(() -> admin.dropDatabase(DropDatabaseRequest.newBuilder().setCredentials(c).setName("other").build())));
      System.out.println("admin listUsers: " + run(() -> admin.listUsers(ListUsersRequest.newBuilder().setCredentials(c).build())));
      System.out.println("admin serverInfo: " + run(() -> admin.getServerInfo(GetServerInfoRequest.newBuilder().setCredentials(c).build())));
      System.out.println("admin listSessions: " + run(() -> admin.listSessions(ListSessionsRequest.newBuilder().setCredentials(c).build())));
      System.out.println("admin listGroups: " + run(() -> admin.listGroups(ListGroupsRequest.newBuilder().setCredentials(c).build())));
      System.out.println("admin getProgress: " + run(() -> admin.getProgress(GetProgressRequest.newBuilder().setCredentials(c).build())));
      System.out.println("admin setServerSetting: " + run(() -> admin.setServerSetting(SetServerSettingRequest.newBuilder().setCredentials(c).setKey("arcadedb.server.name").setValue("x").build())));
      System.out.println("admin listBackups: " + run(() -> admin.listBackups(ListBackupsRequest.newBuilder().setCredentials(c).build())));
      System.out.println("admin shutdown: " + run(() -> admin.shutdown(ShutdownRequest.newBuilder().setCredentials(c).build())));
      System.out.println("deleteRecord Pub: " + run(() -> stub.deleteRecord(DeleteRecordRequest.newBuilder().setDatabase("acl").setCredentials(c).setRid("#1:0").build())));
      System.out.println("query other db (no grant): " + run(() -> stub.executeQuery(ExecuteQueryRequest.newBuilder().setDatabase("other").setCredentials(c).setQuery("SELECT FROM O").build())));
      System.out.println("command create db-type in acl: " + run(() -> stub.executeCommand(ExecuteCommandRequest.newBuilder().setDatabase("acl").setCredentials(c).setCommand("CREATE DOCUMENT TYPE Evil").build())));
    }
    r = H.rootCmd("acl", "sql", "SELECT code, body FROM Sec"); System.out.println("root Sec: " + H.cut(r[1], 300));
    r = H.rootCmd("acl", "sql", "SELECT name FROM Pub"); System.out.println("root Pub: " + H.cut(r[1], 300));
    r = H.rootCmd("acl", "sql", "SELECT count(*) AS n FROM E"); System.out.println("root E: " + H.cut(r[1], 300));
    ch.shutdownNow();
    H.server.stop();
  }
}
