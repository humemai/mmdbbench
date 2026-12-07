import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.server.ArcadeDBServer;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;

public class RedisHdelRid {
  static InputStream in;
  static OutputStream out;

  static long count(Database db) {
    try (var rs = db.query("sql", "SELECT count(*) AS n FROM Item")) { return ((Number) rs.next().getProperty("n")).longValue(); }
  }

  static String show(String s) { return s.replace("\r", "\\r").replace("\n", "\\n"); }

  /** raw bytes available within 1.5 s */
  static String drain() throws Exception {
    StringBuilder sb = new StringBuilder();
    byte[] buf = new byte[4096];
    try {
      while (true) { int n = in.read(buf); if (n < 0) break; sb.append(new String(buf, 0, n, StandardCharsets.UTF_8)); }
    } catch (SocketTimeoutException e) { /* done */ }
    return sb.toString();
  }

  static String send(String... a) throws Exception {
    StringBuilder sb = new StringBuilder("*" + a.length + "\r\n");
    for (String x : a) sb.append("$").append(x.getBytes(StandardCharsets.UTF_8).length).append("\r\n").append(x).append("\r\n");
    out.write(sb.toString().getBytes(StandardCharsets.UTF_8));
    out.flush();
    return drain();
  }

  public static void main(String[] args) throws Exception {
    System.out.println("ArcadeDB " + Constants.getRawVersion() + " (" + Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "repro-password");
    config.setValue("arcadedb.server.plugins", "Redis:com.arcadedb.redis.RedisProtocolPlugin");
    int port;
    try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
    config.setValue("arcadedb.redis.port", port);
    config.setValue("arcadedb.redis.host", "127.0.0.1");
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    Database db = server.getOrCreateDatabase("rdb");
    db.command("sql", "CREATE DOCUMENT TYPE Item").close();
    db.command("sql", "INSERT INTO Item SET n = 1").close();
    db.command("sql", "INSERT INTO Item SET n = 2").close();
    db.command("sql", "INSERT INTO Item SET n = 3").close();
    try (Socket sock = new Socket("127.0.0.1", port)) {
      sock.setSoTimeout(1500);
      in = new BufferedInputStream(sock.getInputStream());
      out = sock.getOutputStream();
      send("AUTH", "root", "repro-password");
      System.out.println("records before: " + count(db));
      System.out.println("HGET rdb #1:0 -> " + show(send("HGET", "rdb", "#1:0")));
      System.out.println("HDEL rdb #1:0 -> " + show(send("HDEL", "rdb", "#1:0")));
      System.out.println("records after HDEL rdb #1:0: " + count(db));
      System.out.println("HGET rdb #1:0 -> " + show(send("HGET", "rdb", "#1:0")));
      System.out.println("HDEL rdb.#1:1 #1:1 -> " + show(send("HDEL", "rdb.#1:1", "#1:1")));
      System.out.println("records after HDEL rdb.#1:1 #1:1: " + count(db));
      System.out.println("HDEL rdb.#1:0 #1:0 #1:2 (two RIDs) -> " + show(send("HDEL", "rdb.#1:0", "#1:0", "#1:2")));
      System.out.println("records after the two-RID HDEL: " + count(db));
    } finally {
      server.stop();
    }
    System.exit(0);
  }
}
