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
