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
public class GrpcValueDiff {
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
      case LIST_VALUE -> "list" + v.getListValue().getValuesList().stream().map(GrpcValueDiff::show).toList();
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
      String[] ddl = {"CREATE DOCUMENT TYPE T", "CREATE PROPERTY T.s STRING", "CREATE PROPERTY T.i INTEGER", "CREATE PROPERTY T.l LONG", "CREATE PROPERTY T.f FLOAT",
          "CREATE PROPERTY T.d DOUBLE", "CREATE PROPERTY T.sh SHORT", "CREATE PROPERTY T.byt BYTE", "CREATE PROPERTY T.b BOOLEAN", "CREATE PROPERTY T.dec DECIMAL",
          "CREATE PROPERTY T.dt DATE", "CREATE PROPERTY T.ts DATETIME", "CREATE PROPERTY T.tss DATETIME_SECOND", "CREATE PROPERTY T.tsm DATETIME_MICROS", "CREATE PROPERTY T.tsn DATETIME_NANOS",
          "CREATE PROPERTY T.bin BINARY", "CREATE PROPERTY T.lst LIST", "CREATE PROPERTY T.mp MAP", "CREATE PROPERTY T.dbl2 DOUBLE"};
      for (String d : ddl) db.command("sql", d).close();
      String[] rows = {
          "INSERT INTO T SET s='', i=0, l=0, f=0.0, d=0.0, sh=0, byt=0, b=false, dec=0, dt='1970-01-01', ts='1970-01-01 00:00:00', tss='1970-01-01 00:00:01', tsm='1970-01-01 00:00:00.000001', tsn='1970-01-01 00:00:00.000000001', lst=[], mp={}, dbl2=-0.0",
          "INSERT INTO T SET s='héllo ☃ 😀', i=2147483647, l=9223372036854775807, f=3.4028235E38, d=1.7976931348623157E308, sh=32767, byt=127, b=true, dec=12345678901234567890.123456789, dt='2026-02-28', ts='2026-02-28 23:59:59.999', tss='2026-02-28 23:59:59', tsm='2026-02-28 23:59:59.123456', tsn='2026-02-28 23:59:59.123456789', lst=[1,'a',null,2.5,[1,2],{'k':1}], mp={'a':1,'b':[1,2],'c':{'d':null}}",
          "INSERT INTO T SET s=null, i=-2147483648, l=-9223372036854775808, f=1.4E-45, d=4.9E-324, sh=-32768, byt=-128, dec=-0.000000000000000000000000000001, dt='0001-01-01', ts='1900-01-01 00:00:00.001', lst=[null], mp={'x':null}",
          "INSERT INTO T SET i=1, dec=340282366920938463463374607431768211455.5",
      };
      for (String r : rows) db.command("sql", r).close();
      db.transaction(() -> db.newDocument("T").set("bin", new byte[] {0, 1, (byte) 255}).set("s", "binary-row").set("i", 9).save());

      ManagedChannel ch = ManagedChannelBuilder.forAddress("127.0.0.1", port).usePlaintext().build();
      io.grpc.Metadata md = new io.grpc.Metadata();
      md.put(io.grpc.Metadata.Key.of("x-arcade-user", io.grpc.Metadata.ASCII_STRING_MARSHALLER), "root");
      md.put(io.grpc.Metadata.Key.of("x-arcade-password", io.grpc.Metadata.ASCII_STRING_MARSHALLER), "repro-password");
      md.put(io.grpc.Metadata.Key.of("x-arcade-database", io.grpc.Metadata.ASCII_STRING_MARSHALLER), "gdb");
      ArcadeDbServiceGrpc.ArcadeDbServiceBlockingStub stub = ArcadeDbServiceGrpc.newBlockingStub(ch)
          .withInterceptors(io.grpc.stub.MetadataUtils.newAttachHeadersInterceptor(md));
      ExecuteQueryResponse resp = stub.executeQuery(ExecuteQueryRequest.newBuilder().setDatabase("gdb").setQuery("SELECT FROM T ORDER BY @rid")
          .setCredentials(DatabaseCredentials.newBuilder().setUsername("root").setPassword("repro-password")).build());
      List<GrpcRecord> records = new ArrayList<>();
      for (QueryResult qr : resp.getResultsList()) records.addAll(qr.getRecordsList());
      List<Result> embedded = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT FROM T ORDER BY @rid")) { while (rs.hasNext()) embedded.add(rs.next()); }
      System.out.println("rows: embedded " + embedded.size() + ", gRPC " + records.size());
      for (int n = 0; n < Math.min(records.size(), embedded.size()); n++) {
        System.out.println("--- row " + n);
        Result e = embedded.get(n);
        GrpcRecord g = records.get(n);
        TreeSet<String> names = new TreeSet<>(e.getPropertyNames());
        names.addAll(g.getPropertiesMap().keySet());
        for (String p : names) {
          if (p.startsWith("@")) continue;
          Object ev = e.getProperty(p);
          String es = ev == null ? "null" : ev.getClass().getSimpleName() + ":" + (ev instanceof byte[] b ? HexFormat.of().formatHex(b) : ev);
          String gs = g.getPropertiesMap().containsKey(p) ? show(g.getPropertiesMap().get(p)) : "(absent)";
          System.out.println("  " + p + ": embedded " + es + " | gRPC " + gs);
        }
      }
      ch.shutdownNow();
    } finally {
      server.stop();
    }
    System.exit(0);
  }
}
