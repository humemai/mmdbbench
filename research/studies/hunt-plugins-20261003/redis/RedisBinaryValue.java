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
