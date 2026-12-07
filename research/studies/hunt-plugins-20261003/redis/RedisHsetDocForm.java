import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.server.ArcadeDBServer;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;

public class RedisHsetDocForm {
  static InputStream in;
  static OutputStream out;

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
    db.command("sql", "CREATE DOCUMENT TYPE Account").close();
    db.command("sql", "CREATE PROPERTY Account.id LONG").close();
    db.command("sql", "CREATE INDEX ON Account (id) UNIQUE").close();
    try (Socket sock = new Socket("127.0.0.1", port)) {
      sock.setSoTimeout(1500);
      in = new BufferedInputStream(sock.getInputStream());
      out = sock.getOutputStream();
      send("AUTH", "root", "repro-password");
      String json = "{'id':123,'email':'jay.miner@commodore.com','firstName':'Jay','lastName':'Miner'}";
      // the form on the Redis page: HSET MyDatabase.Account "{...}"
      System.out.println("HSET rdb.Account <json> -> " + show(send("HSET", "rdb.Account", json)));
      System.out.println("HGET rdb.Account[id] 123 -> " + show(send("HGET", "rdb.Account[id]", "123")));
      // the form the plugin implements, and that its own tests use: HSET <database> <type> <json>
      System.out.println("HSET rdb Account <json> -> " + show(send("HSET", "rdb", "Account", json)));
      System.out.println("HGET rdb.Account[id] 123 -> " + show(send("HGET", "rdb.Account[id]", "123")));
    } finally {
      server.stop();
    }
    System.exit(0);
  }
}
