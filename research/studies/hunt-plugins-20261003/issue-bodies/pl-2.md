In the Redis protocol plugin, `redisw`: The Redis page lists `HDEL` as ["Delete one or more records by a key, a composite key or record's id"](https://github.com/ArcadeData/arcadedb-docs/blob/dd1e4abaaaafe63bdc1918e645c4986d7e12b919/src/main/asciidoc/reference/redis-ql/redis.adoc#L210), and `HGET`, `HMGET` and `HEXISTS` read a record by RID with the database name as the bucket (`HGET rdb #1:0`). `HDEL rdb #1:0` is answered `:0` and the record is still there afterwards (`records after HDEL rdb #1:0: 3`, and `HGET rdb #1:0` still returns it). The only form that deletes a record by RID is `HDEL rdb.#1:1 #1:1`, where the RID is part of the bucket argument: it deletes the record named in the bucket and ignores the keys, so `HDEL rdb.#1:0 #1:0 #1:2` answers `:1` and deletes one record, not two.

`hDel` treats a bucket name without a dot as the transient store and deletes global variables named by the keys ([`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L466-L479)), so `#1:0` is just a variable name that does not exist. The RID case exists only in the dotted branch, `if (keyType.startsWith("#"))`, and deletes the RID found in the bucket argument once ([`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L487-L489)); the loop over the keys is in the `else`.

**Repro** (`RedisHdelRid.java`; `lib/` holds the HA-free server jars of one build, `mongo-clib/` the MongoDB Java driver 5.2.1 jars where the repro uses it)

```bash
javac -cp 'lib/*' -d cls RedisHdelRid.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' RedisHdelRid /tmp/RedisHdelRid-root
```

The program starts the server in-process with the Redis plugin on a free port, creates a type with three records through the embedded API, and talks to the plugin over a plain socket. On Temurin 21 use the same command without `-XX:+UseCompactObjectHeaders`.

```java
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
```

**Output** on main at `b22b5e9954`, Temurin 25:

```
ArcadeDB 26.10.1-SNAPSHOT (b22b5e99547576dc8ce804d22fe9cdca4573cf29), Java 25.0.4
records before: 3
HGET rdb #1:0 -> $47\r\n{"n":1,"@cat":"d","@type":"Item","@rid":"#1:0"}\r\n
HDEL rdb #1:0 -> :0\r\n
records after HDEL rdb #1:0: 3
HGET rdb #1:0 -> $47\r\n{"n":1,"@cat":"d","@type":"Item","@rid":"#1:0"}\r\n
HDEL rdb.#1:1 #1:1 -> :1\r\n
records after HDEL rdb.#1:1 #1:1: 2
HDEL rdb.#1:0 #1:0 #1:2 (two RIDs) -> :1\r\n
records after the two-RID HDEL: 1
```

**Versions affected:** main `b22b5e9954` (engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), main `cecb369df9` (engine build stamp `04bb03ebec`), and the 26.9.1 release (stamp `9cea8e848f`), each on Temurin 25 with `-XX:+UseCompactObjectHeaders` and on Temurin 21: the six runs print identical lines apart from the version line.

**Expected:** `HDEL <db> <rid> [<rid> ...]` deletes those records and answers how many it deleted, the shape `HGET`/`HMGET`/`HEXISTS` read them with; if RID deletion is not meant to be supported, an error instead of a silent `:0`.

**Related:** #8037 (HDEL reply counts after an MVCC retry, closed), #8247 (a batch classified by its first command, closed), #6757 (HMGET composite key, closed). Searches run: `redis HDEL`, `redis HDEL rid`, `redis HDEL record id`; none covers RID deletion.
