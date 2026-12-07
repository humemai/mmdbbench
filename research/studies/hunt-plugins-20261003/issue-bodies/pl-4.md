In the Redis protocol plugin, `redisw`: `INCRBYFLOAT f1 1` on a missing key answers `"1.0"` (Redis: `"1"`), and `INCR f1` then fails with `value is not an integer or out of range` (Redis: `:2`). `INCRBYFLOAT f2 1.5` twice answers `"3.0"` and `INCR f2` fails (Redis: `"3"`, then `:4`). The reply text is Java's `Double.toString`: `0.1` then `0.2` answers `0.30000000000000004` (Redis: `0.3`), `1e3` answers `1000.0` (Redis: `1000`), `1e21` answers `1.0E21` (Redis: `1000000000000000000000`), `1e-7` answers `1.0E-7` (Redis: `0.0000001`). When the key holds the string `10` and the increment is `5`, the answer is `15.0` and `GET` returns `15.0`; with `0.5` both agree (`10.5`).

`incrementByFloat` returns `Type.increment(number, delta)` ([`RedisCounterOperations.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisCounterOperations.java#L110-L136)), a `Double`, and that object is what the key then holds; the reply is `newValue.toString()` ([`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L649-L658)). `INCR` on a stored `Double` is refused because `requireIntegralValue` accepts only `Long`/`Integer`/`Short`/`Byte` objects or a string `Long.parseLong` can read ([`RedisCounterOperations.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisCounterOperations.java#L52-L68)). The test of #8271 that asserts "INCR after INCRBYFLOAT is refused" ([`Issue8271RedisIncrDecrParityTest.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/test/java/com/arcadedb/redis/Issue8271RedisIncrDecrParityTest.java#L78-L91)) uses `1.5`, which real Redis also refuses; an integral result is not refused by Redis because Redis stores the reply text.

**Repro** (`RedisIncrByFloat.java`; `lib/` holds the HA-free server jars of one build, `mongo-clib/` the MongoDB Java driver 5.2.1 jars where the repro uses it)

```bash
javac -cp 'lib/*' -d cls RedisIncrByFloat.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' RedisIncrByFloat /tmp/RedisIncrByFloat-root
```

The program starts the server in-process with the Redis plugin on a free port and talks to it over a plain socket; with a second argument it skips the server and talks to the Redis on that port. On Temurin 21 use the same command without `-XX:+UseCompactObjectHeaders`.

```java
import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.server.ArcadeDBServer;

import java.io.*;
import java.net.*;

public class RedisIncrByFloat {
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
    return "\"" + new String(b, "ISO-8859-1") + "\"";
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

      String[][] cmds = {
          {"INCRBYFLOAT", "f1", "1"}, {"GET", "f1"}, {"INCR", "f1"},
          {"INCRBYFLOAT", "f2", "1.5"}, {"INCRBYFLOAT", "f2", "1.5"}, {"INCR", "f2"},
          {"INCRBYFLOAT", "f3", "0.1"}, {"INCRBYFLOAT", "f3", "0.2"},
          {"INCRBYFLOAT", "f4", "1e3"},
          {"INCRBYFLOAT", "f5", "1e21"},
          {"INCRBYFLOAT", "f6", "1e-7"},
          {"SET", "f7", "10"}, {"INCRBYFLOAT", "f7", "0.5"}, {"GET", "f7"},
          {"SET", "f8", "10"}, {"INCRBYFLOAT", "f8", "5"}, {"GET", "f8"},
      };
      for (String[] c : cmds) {
        byte[][] parts = new byte[c.length][];
        for (int k = 0; k < c.length; k++) parts[k] = bytes(c[k]);
        write(parts);
        System.out.println(String.join(" ", c) + " -> " + reply());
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
INCRBYFLOAT f1 1 -> "1.0"
GET f1 -> "1.0"
INCR f1 -> -ERR value is not an integer or out of range
INCRBYFLOAT f2 1.5 -> "1.5"
INCRBYFLOAT f2 1.5 -> "3.0"
INCR f2 -> -ERR value is not an integer or out of range
INCRBYFLOAT f3 0.1 -> "0.1"
INCRBYFLOAT f3 0.2 -> "0.30000000000000004"
INCRBYFLOAT f4 1e3 -> "1000.0"
INCRBYFLOAT f5 1e21 -> "1.0E21"
INCRBYFLOAT f6 1e-7 -> "1.0E-7"
SET f7 10 -> +OK
INCRBYFLOAT f7 0.5 -> "10.5"
GET f7 -> "10.5"
SET f8 10 -> +OK
INCRBYFLOAT f8 5 -> "15.0"
GET f8 -> "15.0"
```

**Control**: the same program against `redis:7` :

```
ArcadeDB 26.10.1-SNAPSHOT (b22b5e99547576dc8ce804d22fe9cdca4573cf29), Java 25.0.4
real Redis on port 28183
INCRBYFLOAT f1 1 -> "1"
GET f1 -> "1"
INCR f1 -> :2
INCRBYFLOAT f2 1.5 -> "1.5"
INCRBYFLOAT f2 1.5 -> "3"
INCR f2 -> :4
INCRBYFLOAT f3 0.1 -> "0.1"
INCRBYFLOAT f3 0.2 -> "0.3"
INCRBYFLOAT f4 1e3 -> "1000"
INCRBYFLOAT f5 1e21 -> "1000000000000000000000"
INCRBYFLOAT f6 1e-7 -> "0.0000001"
SET f7 10 -> +OK
INCRBYFLOAT f7 0.5 -> "10.5"
GET f7 -> "10.5"
SET f8 10 -> +OK
INCRBYFLOAT f8 5 -> "15"
GET f8 -> "15"
```

**Versions affected:** main `b22b5e9954` (engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), main `cecb369df9` (engine build stamp `04bb03ebec`), and the 26.9.1 release (stamp `9cea8e848f`), each on Temurin 25 with `-XX:+UseCompactObjectHeaders` and on Temurin 21: the six runs print identical lines apart from the version line.

**Expected:** the reply and the stored value are the decimal text Redis produces (no `.0` on an integral result, no exponent form), and `INCR` on an integral result works.

**Related:** #7776 (non-atomic INCR family, closed), #8271 (INCR/DECR parity between the query engine and the wire, closed), #8248 (closed), #6942 (INCR on a float key emitted invalid reply types, closed). Searches run: `redis INCRBYFLOAT`, `redis DECR`.
