In the Redis protocol plugin, `redisw`: Against a key holding `10`: `INCR n1 5` answers `:15` (Redis: `wrong number of arguments for 'incr' command`, key unchanged), `DECR n1 100` answers `:-85`, `INCRBY n1` with no amount answers `:-84` (adds 1) and `DECRBY n1` answers `:-85`. `GET n1 n2` answers the value of `n1`, and `INCR`, `GET` and `SET n2` with missing arguments answer `Index 1 out of bounds for length 1` and `Index 2 out of bounds for length 2`. Amounts and stored values that Redis refuses are accepted: `INCRBY n1 +5` and `INCRBY n1 05` apply, `INCR` on the string `+10` answers 11 and stores `11`, on `007` answers 8, on `-0` answers 1. A non-numeric amount answers `For input string: "abc"` (Redis: `value is not an integer or out of range`). The control run shows Redis's reply for every one of these lines.

The dispatcher calls the handlers without an argument-count check and each handler reads optional arguments with `list.size() > 2` ([`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L431-L441), [`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L632-L642)), so a surplus argument is the amount and a missing one defaults to 1; `Long.valueOf`/`Long.parseLong` accept a leading `+` and leading zeros, for the amount and for the stored value ([`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L632-L642), [`RedisCounterOperations.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisCounterOperations.java#L52-L68)); the generic `catch` in `executeCommand` sends `e.getMessage()` ([`RedisNetworkExecutor.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/redisw/src/main/java/com/arcadedb/redis/RedisNetworkExecutor.java#L377-L384)).

**Repro** (`RedisIncrArgs.java`; `lib/` holds the HA-free server jars of one build, `mongo-clib/` the MongoDB Java driver 5.2.1 jars where the repro uses it)

```bash
javac -cp 'lib/*' -d cls RedisIncrArgs.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' RedisIncrArgs /tmp/RedisIncrArgs-root
```

The program starts the server in-process with the Redis plugin on a free port and talks to it over a plain socket; with a second argument it skips the server and talks to the Redis on that port. On Temurin 21 use the same command without `-XX:+UseCompactObjectHeaders`.

```java
import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.server.ArcadeDBServer;

import java.io.*;
import java.net.*;

public class RedisIncrArgs {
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
          {"SET", "n1", "10"},
          {"INCR", "n1", "5"}, {"GET", "n1"},               // an extra argument is read as the amount
          {"DECR", "n1", "100"}, {"GET", "n1"},
          {"INCRBY", "n1"}, {"GET", "n1"},                  // the amount is missing
          {"DECRBY", "n1"}, {"GET", "n1"},
          {"INCR"}, {"GET"}, {"SET", "n2"}, {"GET", "n1", "n2"},
          {"INCRBY", "n1", "+5"}, {"GET", "n1"},            // not a canonical integer
          {"INCRBY", "n1", "05"}, {"GET", "n1"},
          {"SET", "z1", "+10"}, {"INCR", "z1"}, {"GET", "z1"},
          {"SET", "z2", "007"}, {"INCR", "z2"}, {"GET", "z2"},
          {"SET", "z3", "-0"}, {"INCR", "z3"},
          {"INCRBY", "n1", "abc"},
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
SET n1 10 -> +OK
INCR n1 5 -> :15
GET n1 -> "15"
DECR n1 100 -> :-85
GET n1 -> "-85"
INCRBY n1 -> :-84
GET n1 -> "-84"
DECRBY n1 -> :-85
GET n1 -> "-85"
INCR -> -ERR Index 1 out of bounds for length 1
GET -> -ERR Index 1 out of bounds for length 1
SET n2 -> -ERR Index 2 out of bounds for length 2
GET n1 n2 -> "-85"
INCRBY n1 +5 -> :-80
GET n1 -> "-80"
INCRBY n1 05 -> :-75
GET n1 -> "-75"
SET z1 +10 -> +OK
INCR z1 -> :11
GET z1 -> "11"
SET z2 007 -> +OK
INCR z2 -> :8
GET z2 -> "8"
SET z3 -0 -> +OK
INCR z3 -> :1
INCRBY n1 abc -> -ERR For input string: "abc"
```

**Control**: the same program against `redis:7` :

```
ArcadeDB 26.10.1-SNAPSHOT (b22b5e99547576dc8ce804d22fe9cdca4573cf29), Java 25.0.4
real Redis on port 27910
SET n1 10 -> +OK
INCR n1 5 -> -ERR wrong number of arguments for 'incr' command
GET n1 -> "10"
DECR n1 100 -> -ERR wrong number of arguments for 'decr' command
GET n1 -> "10"
INCRBY n1 -> -ERR wrong number of arguments for 'incrby' command
GET n1 -> "10"
DECRBY n1 -> -ERR wrong number of arguments for 'decrby' command
GET n1 -> "10"
INCR -> -ERR wrong number of arguments for 'incr' command
GET -> -ERR wrong number of arguments for 'get' command
SET n2 -> -ERR wrong number of arguments for 'set' command
GET n1 n2 -> -ERR wrong number of arguments for 'get' command
INCRBY n1 +5 -> -ERR value is not an integer or out of range
GET n1 -> "10"
INCRBY n1 05 -> -ERR value is not an integer or out of range
GET n1 -> "10"
SET z1 +10 -> +OK
INCR z1 -> -ERR value is not an integer or out of range
GET z1 -> "+10"
SET z2 007 -> +OK
INCR z2 -> -ERR value is not an integer or out of range
GET z2 -> "007"
SET z3 -0 -> +OK
INCR z3 -> -ERR value is not an integer or out of range
INCRBY n1 abc -> -ERR value is not an integer or out of range
```

**Versions affected:** main `b22b5e9954` (engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), main `cecb369df9` (engine build stamp `04bb03ebec`), and the 26.9.1 release (stamp `9cea8e848f`), each on Temurin 25 with `-XX:+UseCompactObjectHeaders` and on Temurin 21: the six runs print identical lines apart from the version line.

**Expected:** `wrong number of arguments for '<cmd>' command` for a wrong count and `value is not an integer or out of range` for a value that is not a canonical 64-bit integer, with the key unchanged, as Redis answers.

**Related:** #8271 (INCR/DECR arithmetic parity between the query engine and the wire: overflow, 64-bit amounts, refusal text, closed; none of its tests covers the argument count or the leading `+`/zeros), #6466 (INCRBY amount parsed as 32-bit, closed), #7776 (closed). Searches run: `redis wrong number of arguments`, `redis arity`, `redis INCR arguments`, `redis argument count`.
