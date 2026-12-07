In the Redis protocol plugin, `redisw`: `HMGET rdb #1:999 #1:0`, where `#1:999` does not exist, is answered with `*2\r\n-ERR Record #1:999 not found\r\n`: the array header announces two elements, the error is the first, and nothing follows. A RESP client waits for the second element, so the reply to the next command (here a pipelined `PING`, whose `+PONG` follows on the wire) is consumed as the missing element and every later reply is shifted by one. With the missing RID second (`HMGET rdb #1:0 #1:999`) the reply is a complete two-element array whose second element is the error, so the shape depends on the position of the missing key. The ArcadeDB Redis page says for the index form that ["A key with no record keeps its place in the reply as a null entry, so the Nth reply is always the answer to the Nth key"](https://github.com/ArcadeData/arcadedb-docs/blob/dd1e4abaaaafe63bdc1918e645c4986d7e12b919/src/main/asciidoc/reference/redis-ql/redis.adoc#L183-L184); a missing RID has no such entry here.

The branch for a bucket name without a dot writes the `*<n>` header first and then looks each key up in the loop ([`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L542-L566)); for a RID it calls `lookupByRID(new RID(key), true)`, which throws for a record that does not exist, and the `catch` in `executeCommand` ([`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L377-L384)) appends `-ERR <message>` to the reply that is already half written. The branch for a dotted bucket (index keys) resolves every record before it writes the header ([`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L567-L575)), which is why it cannot produce this.

**Repro** (`RedisHmgetRid.java`; `lib/` holds the HA-free server jars of one build, `mongo-clib/` the MongoDB Java driver 5.2.1 jars where the repro uses it)

```bash
javac -cp 'lib/*' -d cls RedisHmgetRid.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' RedisHmgetRid /tmp/RedisHmgetRid-root
```

The program starts the server in-process with the Redis plugin on a free port and talks to it over a plain socket. On Temurin 21 use the same command without `-XX:+UseCompactObjectHeaders`.

```java
import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.server.ArcadeDBServer;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;

public class RedisHmgetRid {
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
    db.command("sql", "CREATE DOCUMENT TYPE Item").close();
    db.command("sql", "INSERT INTO Item SET n = 1").close();
    try (Socket sock = new Socket("127.0.0.1", port)) {
      sock.setSoTimeout(1500);
      in = new BufferedInputStream(sock.getInputStream());
      out = sock.getOutputStream();
      send("AUTH", "root", "repro-password");

      // The record #1:0 exists, #1:999 does not (same bucket, so it is a plain "record not found").
      System.out.println("HMGET rdb #1:0 #1:999 -> " + show(send("HMGET", "rdb", "#1:0", "#1:999")));
      System.out.println("HMGET rdb #1:999 #1:0 -> " + show(send("HMGET", "rdb", "#1:999", "#1:0")));
      System.out.println("PING -> " + show(send("PING")));
      // The missing RID first, followed by a PING in the same write: the PING's reply completes the "*2" array.
      out.write(("*4\r\n$5\r\nHMGET\r\n$3\r\nrdb\r\n$6\r\n#1:999\r\n$4\r\n#1:0\r\n*1\r\n$4\r\nPING\r\n").getBytes(StandardCharsets.UTF_8));
      out.flush();
      System.out.println("HMGET rdb #1:999 #1:0 pipelined with PING -> " + show(drain()));
    } finally {
      server.stop();
    }
    System.exit(0);
  }
}
```

**Output** on main at `b22b5e9954`, Temurin 25:

```
ArcadeDB 26.10.1-SNAPSHOT (b22b5e99547576dc8ce804d22fe9cdca4573cf29), Java 25.0.4
HMGET rdb #1:0 #1:999 -> *2\r\n$47\r\n{"n":1,"@cat":"d","@type":"Item","@rid":"#1:0"}\r\n-ERR Record #1:999 not found\r\n
HMGET rdb #1:999 #1:0 -> *2\r\n-ERR Record #1:999 not found\r\n
PING -> +PONG\r\n
HMGET rdb #1:999 #1:0 pipelined with PING -> *2\r\n-ERR Record #1:999 not found\r\n+PONG\r\n
```

**Versions affected:** main `b22b5e9954` (engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), main `cecb369df9` (engine build stamp `04bb03ebec`), and the 26.9.1 release (stamp `9cea8e848f`), each on Temurin 25 with `-XX:+UseCompactObjectHeaders` and on Temurin 21: the six runs print identical lines apart from the version line.

**Expected:** a reply whose length matches its header. Either a null entry for the RID that has no record (what the page documents for index keys), or a single error before any array header is written.

**Related:** #6757 (HMGET with a bracketed composite key threw `ClassCastException`, closed), #5911 (a `$-1` argument desynchronised the parser, closed), #6942 (a `PING` payload with CRLF desynchronised the connection, closed). Searches run: `redis HMGET`, `redis HMGET missing record`, `redis RESP desync`, `redis record not found HMGET`, plus the full list of tracker titles containing `redis` (27 issues); none is this reply shape.
