In the Redis protocol plugin, `redisw`: `SET k <ff fe 80 61 62 63>` is answered `+OK`, and `GET k` returns the 12 bytes `efbfbdefbfbdefbfbd616263`: each byte that is not part of a valid UTF-8 sequence became U+FFFD. A lone `80` comes back as `efbfbd`, and the start of a PNG file (`89504e47...00ff`) comes back with its first and last byte replaced and four bytes longer. Valid UTF-8 (`c3a9`) and ASCII round-trip. A real Redis (`redis:7`, 7.4.11) returns every one of the five values byte for byte (control below, run with the same program pointed at it). #5907 asked for exactly this ("Redis bulk strings are binary-safe; ArcadeDB's Redis wrapper currently is not", with the suggestion to leave values as opaque bytes); its fix decodes the bytes with the default charset, which loses nothing for valid UTF-8 and everything else for the rest.

`parseChars` reads the bytes and builds `new String(bytes, 0, read, DatabaseFactory.getDefaultCharset())` ([`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L1183-L1189)), the value is stored as that `String`, and the reply is encoded again with the same charset ([`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L1163-L1167)).

**Repro** (`RedisBinaryValue.java`; `lib/` holds the HA-free server jars of one build, `mongo-clib/` the MongoDB Java driver 5.2.1 jars where the repro uses it)

```bash
javac -cp 'lib/*' -d cls RedisBinaryValue.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' RedisBinaryValue /tmp/RedisBinaryValue-root
```

The program starts the server in-process with the Redis plugin on a free port and talks to it over a plain socket; with a second argument it skips the server and talks to the Redis on that port. On Temurin 21 use the same command without `-XX:+UseCompactObjectHeaders`.

```java
import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.server.ArcadeDBServer;

import java.io.*;
import java.net.*;

public class RedisBinaryValue {
  static InputStream in;
  static OutputStream out;

  static String hex(byte[] b) {
    StringBuilder sb = new StringBuilder();
    for (byte x : b) sb.append(String.format("%02x", x));
    return sb.toString();
  }

  static byte[] bytes(String latin1) throws Exception { return latin1.getBytes("ISO-8859-1"); }

  static void write(byte[]... parts) throws Exception {
    ByteArrayOutputStream o = new ByteArrayOutputStream();
    o.write(bytes("*" + parts.length + "\r\n"));
    for (byte[] p : parts) { o.write(bytes("$" + p.length + "\r\n")); o.write(p); o.write(bytes("\r\n")); }
    out.write(o.toByteArray());
    out.flush();
  }

  static String line() throws Exception {
    StringBuilder sb = new StringBuilder();
    for (int c; (c = in.read()) != '\n'; ) sb.append((char) c);
    return sb.toString().trim();
  }

  /** the payload bytes of a bulk string reply, or the line of any other reply */
  static String reply() throws Exception {
    String l = line();
    if (!l.startsWith("$")) return l;
    int n = Integer.parseInt(l.substring(1));
    if (n < 0) return "(nil)";
    byte[] b = in.readNBytes(n);
    in.readNBytes(2);
    return n + " bytes: " + hex(b);
  }

  public static void main(String[] args) throws Exception {
    System.out.println("ArcadeDB " + Constants.getRawVersion() + " (" + Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
    ArcadeDBServer server = null;
    int port;
    if (args.length > 1) {
      port = Integer.parseInt(args[1]);                       // a real Redis on this port: no server, no AUTH
      System.out.println("real Redis on port " + port);
    } else {
      ContextConfiguration config = new ContextConfiguration();
      config.setValue("arcadedb.server.rootPath", args[0]);
      config.setValue("arcadedb.server.rootPassword", "repro-password");
      config.setValue("arcadedb.server.plugins", "Redis:com.arcadedb.redis.RedisProtocolPlugin");
      try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
      config.setValue("arcadedb.redis.port", port);
      config.setValue("arcadedb.redis.host", "127.0.0.1");
      server = new ArcadeDBServer(config);
      server.start();
    }
    try (Socket sock = new Socket("127.0.0.1", port)) {
      sock.setSoTimeout(5000);
      in = new BufferedInputStream(sock.getInputStream());
      out = sock.getOutputStream();
      if (server != null) {
        write(bytes("AUTH"), bytes("root"), bytes("repro-password"));
        System.out.println("AUTH -> " + reply());
      }

      byte[][] values = {
          {(byte) 0x61, (byte) 0x62, (byte) 0x63},                              // plain ASCII
          {(byte) 0xc3, (byte) 0xa9},                                           // valid UTF-8 (e acute)
          {(byte) 0xff, (byte) 0xfe, (byte) 0x80, 0x61, 0x62, 0x63},            // not UTF-8
          {(byte) 0x80},                                                        // lone continuation byte
          {(byte) 0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0x00, (byte) 0xff}, // start of a PNG file, then NUL and 0xff
      };
      int i = 0;
      for (byte[] v : values) {
        byte[] key = bytes("k" + i++);
        write(bytes("SET"), key, v);
        String set = reply();
        write(bytes("GET"), key);
        String got = reply();
        System.out.println("SET " + v.length + " bytes: " + hex(v) + " -> " + set + "; GET -> " + got);
      }
    } finally {
      if (server != null) server.stop();
    }
    System.exit(0);
  }
}
```

**Output** on main at `b22b5e9954`, Temurin 25:

```
ArcadeDB 26.10.1-SNAPSHOT (b22b5e99547576dc8ce804d22fe9cdca4573cf29), Java 25.0.4
AUTH -> +OK
SET 3 bytes: 616263 -> +OK; GET -> 3 bytes: 616263
SET 2 bytes: c3a9 -> +OK; GET -> 2 bytes: c3a9
SET 6 bytes: fffe80616263 -> +OK; GET -> 12 bytes: efbfbdefbfbdefbfbd616263
SET 1 bytes: 80 -> +OK; GET -> 3 bytes: efbfbd
SET 10 bytes: 89504e470d0a1a0a00ff -> +OK; GET -> 14 bytes: efbfbd504e470d0a1a0a00efbfbd
```

**Control**: the same program against `redis:7` (7.4.11 per its `HELLO` reply):

```
ArcadeDB 26.10.1-SNAPSHOT (b22b5e99547576dc8ce804d22fe9cdca4573cf29), Java 25.0.4
real Redis on port 23356
SET 3 bytes: 616263 -> +OK; GET -> 3 bytes: 616263
SET 2 bytes: c3a9 -> +OK; GET -> 2 bytes: c3a9
SET 6 bytes: fffe80616263 -> +OK; GET -> 6 bytes: fffe80616263
SET 1 bytes: 80 -> +OK; GET -> 1 bytes: 80
SET 10 bytes: 89504e470d0a1a0a00ff -> +OK; GET -> 10 bytes: 89504e470d0a1a0a00ff
```

**Versions affected:** main `b22b5e9954` (engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), main `cecb369df9` (engine build stamp `04bb03ebec`), and the 26.9.1 release (stamp `9cea8e848f`), each on Temurin 25 with `-XX:+UseCompactObjectHeaders` and on Temurin 21: the six runs print identical lines apart from the version line.

**Expected:** the bytes sent are the bytes returned, as Redis does.

**Related:** #5907 (closed; the same problem reported for every byte at or above 0x80, fixed for valid UTF-8 only). Searches run: `redis binary`, `redis binary-safe`, `redis bulk string bytes`, `redis non-UTF-8`, `redis utf-8 value`.
