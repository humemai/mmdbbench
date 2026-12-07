import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ArcadeDBServer;
import com.arcadedb.server.grpc.*;
import io.grpc.ManagedChannel;
import io.grpc.ManagedChannelBuilder;

import java.net.ServerSocket;
import java.util.*;

/** Values written through the embedded API and read back through gRPC ExecuteQuery, next to the embedded read. */
public class GrpcErrors {
  static String show(GrpcValue v) {
    return switch (v.getKindCase()) {
      case BOOL_VALUE -> "bool:" + v.getBoolValue();
      case INT32_VALUE -> "int32:" + v.getInt32Value();
      case INT64_VALUE -> "int64:" + v.getInt64Value();
      case FLOAT_VALUE -> "float:" + v.getFloatValue();
      case DOUBLE_VALUE -> "double:" + v.getDoubleValue();
      case STRING_VALUE -> "string:" + v.getStringValue();
      case BYTES_VALUE -> "bytes:" + HexFormat.of().formatHex(v.getBytesValue().toByteArray());
      case TIMESTAMP_VALUE -> "timestamp:" + v.getTimestampValue().getSeconds() + "s+" + v.getTimestampValue().getNanos() + "ns";
      case LIST_VALUE -> "list" + v.getListValue().getValuesList().stream().map(GrpcErrors::show).toList();
      case MAP_VALUE -> "map" + new TreeMap<>(v.getMapValue().getEntriesMap().entrySet().stream().collect(java.util.stream.Collectors.toMap(Map.Entry::getKey, e -> show(e.getValue()))));
      case EMBEDDED_VALUE -> "embedded" + new TreeMap<>(v.getEmbeddedValue().getFieldsMap().entrySet().stream().collect(java.util.stream.Collectors.toMap(Map.Entry::getKey, e -> show(e.getValue()))));
      case LINK_VALUE -> "link:" + v.getLinkValue().getRid();
      case DECIMAL_VALUE -> "decimal:unscaled=" + v.getDecimalValue().getUnscaled() + ",scale=" + v.getDecimalValue().getScale() + (v.getDecimalValue().getUnscaledBytes().isEmpty() ? "" : ",bytes=" + HexFormat.of().formatHex(v.getDecimalValue().getUnscaledBytes().toByteArray()));
      case KIND_NOT_SET -> "(not set)";
    } + (v.getLogicalType().isEmpty() ? "" : " [" + v.getLogicalType() + "]");
  }

  public static void main(String[] args) throws Exception {
    System.out.println("ArcadeDB " + Constants.getRawVersion() + " (" + Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "repro-password");
    config.setValue("arcadedb.server.plugins", "GRPC:com.arcadedb.server.grpc.GrpcServerPlugin");
    int port;
    try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
    config.setValue("arcadedb.grpc.port", String.valueOf(port));
    config.setValue("arcadedb.server.httpIncomingPort", 0);
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    try {
      Database db = server.getOrCreateDatabase("gdb");
      db.command("sql", "CREATE DOCUMENT TYPE T").close();
      db.command("sql", "INSERT INTO T SET i = 1").close();
      ManagedChannel ch = ManagedChannelBuilder.forAddress("127.0.0.1", port).usePlaintext().build();
      io.grpc.Metadata md = new io.grpc.Metadata();
      md.put(io.grpc.Metadata.Key.of("x-arcade-user", io.grpc.Metadata.ASCII_STRING_MARSHALLER), "root");
      md.put(io.grpc.Metadata.Key.of("x-arcade-password", io.grpc.Metadata.ASCII_STRING_MARSHALLER), "repro-password");
      md.put(io.grpc.Metadata.Key.of("x-arcade-database", io.grpc.Metadata.ASCII_STRING_MARSHALLER), "gdb");
      ArcadeDbServiceGrpc.ArcadeDbServiceBlockingStub stub = ArcadeDbServiceGrpc.newBlockingStub(ch)
          .withInterceptors(io.grpc.stub.MetadataUtils.newAttachHeadersInterceptor(md)).withDeadlineAfter(10, java.util.concurrent.TimeUnit.SECONDS);
      DatabaseCredentials cred = DatabaseCredentials.newBuilder().setUsername("root").setPassword("repro-password").build();
      String[][] cases = {
          {"gdb", "SELECT FROM T", "sql"}, {"gdb", "SELEC FROM T", "sql"}, {"gdb", "SELECT FROM NoSuchType", "sql"}, {"nodb", "SELECT FROM T", "sql"},
          {"gdb", "", "sql"}, {"gdb", "SELECT FROM T", "nolang"}, {"gdb", "SELECT 1/0", "sql"}, {"gdb", "SELECT FROM T WHERE i = :missing", "sql"},
          {"gdb", "INSERT INTO T SET i = 2", "sql"}, {"gdb", "{ allT { i } }", "graphql"}, {"gdb", "MATCH (n) RETURN n", "opencypher"}, {"gdb", "RETURN 1 +", "opencypher"},
      };
      for (String[] c : cases) {
        long t0 = System.nanoTime();
        String r;
        try {
          ExecuteQueryResponse resp = stub.executeQuery(ExecuteQueryRequest.newBuilder().setDatabase(c[0]).setQuery(c[1]).setLanguage(c[2]).setCredentials(cred).build());
          int rows = 0;
          for (QueryResult qr : resp.getResultsList()) rows += qr.getRecordsCount();
          r = "ok, " + rows + " rows";
        } catch (io.grpc.StatusRuntimeException e) {
          r = e.getStatus().getCode() + ": " + String.valueOf(e.getStatus().getDescription()).replace('\n', ' ');
          if (r.length() > 230) r = r.substring(0, 230) + "...";
        }
        System.out.println("[" + c[2] + "] " + c[0] + " " + (c[1].isEmpty() ? "(empty)" : c[1]) + " -> " + r + " (" + (System.nanoTime() - t0) / 1_000_000 + " ms)");
      }
      System.out.println("after the errors, SELECT count(*): " + stub.executeQuery(ExecuteQueryRequest.newBuilder().setDatabase("gdb").setQuery("SELECT count(*) AS n FROM T").setCredentials(cred).build()).getResults(0).getRecords(0).getPropertiesMap().get("n").getInt64Value());
      ch.shutdownNow();
    } finally {
      server.stop();
    }
    System.exit(0);
  }
}
