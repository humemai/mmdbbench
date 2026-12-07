import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.server.ArcadeDBServer;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** Sends the same RESP byte sequences to ArcadeDB's Redis plugin and to a real redis:7 and compares the raw reply bytes. */
public class RedisDiff {
  static final int TIMEOUT_MS = 2500;

  static class Conn implements Closeable {
    final Socket s; final InputStream in; final OutputStream out;
    Conn(int port) throws Exception {
      s = new Socket("127.0.0.1", port); s.setSoTimeout(TIMEOUT_MS); s.setTcpNoDelay(true);
      in = new BufferedInputStream(s.getInputStream()); out = s.getOutputStream();
    }
    void send(byte[] b) throws Exception { out.write(b); out.flush(); }
    int rd() throws Exception { int b = in.read(); if (b < 0) throw new EOFException("EOF"); return b; }
    String line(StringBuilder raw) throws Exception {
      StringBuilder sb = new StringBuilder();
      while (true) { int b = rd(); raw.append((char) b); if (b == '\n') break; sb.append((char) b); }
      return sb.toString();
    }
    /** reads one RESP reply, returns its raw bytes as ISO-8859-1 */
    String reply() {
      StringBuilder raw = new StringBuilder();
      try { parse(raw); return raw.toString(); }
      catch (SocketTimeoutException e) { return raw + "<TIMEOUT>"; }
      catch (EOFException e) { return raw + "<EOF>"; }
      catch (Exception e) { return raw + "<" + e + ">"; }
    }
    void parse(StringBuilder raw) throws Exception {
      int t = rd(); raw.append((char) t);
      switch (t) {
        case '+': case '-': case ':': case ',': case '#': case '(': case '_': line(raw); break;
        case '$': case '=': case '!': { String l = line(raw); int n = Integer.parseInt(l.trim()); if (n >= 0) { for (int i = 0; i < n + 2; i++) raw.append((char) rd()); } break; }
        case '*': case '~': case '>': { String l = line(raw); int n = Integer.parseInt(l.trim()); for (int i = 0; i < n; i++) parse(raw); break; }
        case '%': { String l = line(raw); int n = Integer.parseInt(l.trim()); for (int i = 0; i < 2 * n; i++) parse(raw); break; }
        default: line(raw);
      }
    }
    public void close() throws IOException { s.close(); }
  }

  static byte[] iso(String s) { return s.getBytes(StandardCharsets.ISO_8859_1); }
  static byte[] cmd(String... a) {
    StringBuilder sb = new StringBuilder("*" + a.length + "\r\n");
    for (String x : a) sb.append("$").append(x.getBytes(StandardCharsets.ISO_8859_1).length).append("\r\n").append(x).append("\r\n");
    return iso(sb.toString());
  }
  static String show(String s) {
    StringBuilder sb = new StringBuilder();
    for (char c : s.toCharArray()) {
      if (c == '\r') sb.append("\\r"); else if (c == '\n') sb.append("\\n"); else if (c < 32 || c > 126) sb.append(String.format("\\x%02x", (int) c)); else sb.append(c);
    }
    String r = sb.toString();
    return r.length() > 300 ? r.substring(0, 300) + "...(" + r.length() + " chars)" : r;
  }
  static String kind(String r) { if (!r.startsWith("-")) return null; int i = r.indexOf(' '); return i < 0 ? r : r.substring(0, i); }

  static int same = 0, diff = 0, errkind = 0;
  static Conn A, R;
  static void raw(String label, String raw1) throws Exception { both(label, iso(raw1), 1); }
  static void both(String label, String... args) throws Exception { both(label, cmd(args), 1); }
  static void both(String label, byte[] wire, int replies) throws Exception {
    A.send(wire); R.send(wire);
    StringBuilder a = new StringBuilder(), r = new StringBuilder();
    for (int i = 0; i < replies; i++) { a.append(A.reply()); r.append(R.reply()); }
    String as = a.toString(), rs = r.toString();
    String tag;
    if (as.equals(rs)) { tag = "SAME"; same++; }
    else if (as.startsWith("-") && rs.startsWith("-") && Objects.equals(kind(as), kind(rs)) && replies == 1) { tag = "ERRTEXT"; errkind++; }
    else { tag = "DIFF"; diff++; }
    System.out.println(tag + " " + label + "\n   A=" + show(as) + "\n   R=" + show(rs));
  }
  static void all(String label, String[]... cmds) throws Exception {
    StringBuilder w = new StringBuilder();
    for (String[] c : cmds) w.append(new String(cmd(c), StandardCharsets.ISO_8859_1));
    both(label, iso(w.toString()), cmds.length);
  }
  static String rep(String s, int n) { return s.repeat(n); }

  public static void main(String[] args) throws Exception {
    System.out.println("engine " + Constants.getRawVersion() + " " + Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    int realPort = Integer.parseInt(args[1]);
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "huntplug-pw-1234");
    config.setValue("arcadedb.server.httpIncomingPort", free());
    config.setValue("arcadedb.server.plugins", "Redis:com.arcadedb.redis.RedisProtocolPlugin");
    int rport = free();
    config.setValue("arcadedb.redis.port", rport);
    config.setValue("arcadedb.redis.host", "127.0.0.1");
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    try {
      A = new Conn(rport); R = new Conn(realPort);
      A.send(cmd("AUTH", "root", "huntplug-pw-1234")); System.out.println("auth: " + show(A.reply()));
      R.send(cmd("FLUSHALL")); R.reply();
      runCases();
    } finally {
      System.out.println("TOTAL same=" + same + " errtext-only=" + errkind + " diff=" + diff);
      server.stop();
    }
    System.exit(0);
  }
  static int free() throws Exception { try (ServerSocket s = new ServerSocket(0)) { return s.getLocalPort(); } }

  static void runCases() throws Exception {
    // A: basics
    both("ping", "PING");
    both("ping arg", "PING", "hello");
    both("ping empty arg", "PING", "");
    both("ping crlf arg", "PING", "a\r\nb");
    both("get missing", "GET", "a_missing");
    both("set", "SET", "a1", "v1");
    both("get", "GET", "a1");
    both("set empty", "SET", "a2", "");
    both("get empty", "GET", "a2");
    both("exists empty val", "EXISTS", "a2");
    both("exists x2 same", "EXISTS", "a1", "a1");
    both("exists three", "EXISTS", "a1", "a2", "a_missing");
    both("set nx existing", "SET", "a1", "v2", "NX");
    both("get after nx", "GET", "a1");
    both("set nx new", "SET", "a3", "v3", "NX");
    both("set xx missing", "SET", "a_missing2", "v", "XX");
    both("set xx existing", "SET", "a3", "v33", "XX");
    both("set get new", "SET", "a4", "x", "GET");
    both("set get existing", "SET", "a4", "y", "GET");
    both("set nx get existing", "SET", "a4", "z", "NX", "GET");
    both("set xx get missing", "SET", "a_m3", "z", "XX", "GET");
    both("set lowercase opts", "SET", "a5", "v", "nx");
    both("set nx xx", "SET", "a6", "v", "NX", "XX");
    both("set unknown opt", "SET", "a6", "v", "FOO");
    both("set nx nx", "SET", "a7", "v", "NX", "NX");
    both("set get get", "SET", "a7", "v", "GET", "GET");
    both("set no value", "SET", "a8");
    both("set ex (documented unsupported)", "SET", "a8", "v", "EX", "10");
    both("getdel", "GETDEL", "a1");
    both("get after getdel", "GET", "a1");
    both("getdel missing", "GETDEL", "a1");
    both("set keepttl on existing", "SET", "a3", "v", "KEEPTTL");
    // B: binary safety
    both("set crlf", "SET", "b1", "a\r\nb");
    both("get crlf", "GET", "b1");
    both("set nul", "SET", "b2", "a\u0000b");
    both("get nul", "GET", "b2");
    both("set high bytes (invalid utf8)", "SET", "b3", "ÿþ\u0080abc");
    both("get high bytes", "GET", "b3");
    both("set valid utf8 bytes", "SET", "b4", "Ã©â\u0082¬");
    both("get valid utf8", "GET", "b4");
    both("set lone continuation", "SET", "b5", "\u0080");
    both("get lone continuation", "GET", "b5");
    both("set key binary", "SET", "k\u00ff\r\n", "v");
    both("get key binary", "GET", "k\u00ff\r\n");
    both("set empty key", "SET", "", "emptykey");
    both("get empty key", "GET", "");
    both("set 100k", "SET", "b6", rep("x", 100000));
    both("get 100k", "GET", "b6");
    both("set 1m", "SET", "b7", rep("0123456789abcdef", 65536));
    both("get 1m", "GET", "b7");
    both("exists binary key", "EXISTS", "k\u00ff\r\n");
    both("key with dot", "SET", "a.b.c", "dotted");
    both("get key with dot", "GET", "a.b.c");
    both("key with brackets", "SET", "x[id]", "br");
    both("get key brackets", "GET", "x[id]");
    both("key with hash", "SET", "#1:0", "hashkey");
    both("get key hash", "GET", "#1:0");
    // C: counters
    both("incr missing", "INCR", "c1");
    both("incr again", "INCR", "c1");
    both("get after incr", "GET", "c1");
    both("decr missing", "DECR", "c2");
    both("incrby", "INCRBY", "c3", "10");
    both("incrby neg", "INCRBY", "c3", "-25");
    both("decrby", "DECRBY", "c3", "5");
    both("decrby neg", "DECRBY", "c3", "-5");
    both("incrby 0", "INCRBY", "c3", "0");
    both("incrby max", "INCRBY", "c4", "9223372036854775807");
    both("incr overflow", "INCR", "c4");
    both("incrby min", "INCRBY", "c5", "-9223372036854775808");
    both("decr underflow", "DECR", "c5");
    both("decrby min on 0", "DECRBY", "c6", "-9223372036854775808");
    both("decrby min on 1", "DECRBY", "c7", "9223372036854775807");
    both("decrby LONG_MIN missing", "DECRBY", "c8", "-9223372036854775808");
    both("incrby too big", "INCRBY", "c9", "9223372036854775808");
    both("incrby abc", "INCRBY", "c9", "abc");
    both("incrby 1.5", "INCRBY", "c9", "1.5");
    both("incrby +5", "INCRBY", "c9", "+5");
    both("incrby 05", "INCRBY", "c9", "05");
    both("incrby space", "INCRBY", "c9", " 5");
    both("incrby empty", "INCRBY", "c9", "");
    both("incrby -0", "INCRBY", "c9", "-0");
    both("decrby +5", "DECRBY", "c9", "+5");
    both("decrby abc", "DECRBY", "c9", "abc");
    both("incr no key", "INCR");
    both("incr extra arg", "INCR", "c10", "5");
    both("decr extra arg", "DECR", "c11", "5");
    both("incrby no amount", "INCRBY", "c12");
    both("decrby no amount", "DECRBY", "c12");
    both("incr extra args 2", "INCR", "c10", "5", "6");
    for (String v : new String[] {"abc", "1.5", "+10", "010", " 10", "10 ", "-0", "00", "-", "+", "1e3", "0x10", "9223372036854775808", "-9223372036854775809", "١٢", "1_000", "", "1\u0000"}) {
      String k = "d_" + Math.abs(v.hashCode());
      both("set counter value '" + show(v) + "'", "SET", k, v);
      both("  incr on '" + show(v) + "'", "INCR", k);
      both("  get after", "GET", k);
      both("  decrby 1 on '" + show(v) + "'", "DECRBY", k, "1");
    }
    both("incrbyfloat missing 1", "INCRBYFLOAT", "f1", "1");
    both("incr after incrbyfloat int", "INCR", "f1");
    both("get f1", "GET", "f1");
    both("incrbyfloat 1.5", "INCRBYFLOAT", "f2", "1.5");
    both("incr on 1.5 float", "INCR", "f2");
    both("incrbyfloat 0.1", "INCRBYFLOAT", "f3", "0.1");
    both("incrbyfloat 0.2", "INCRBYFLOAT", "f3", "0.2");
    both("get f3", "GET", "f3");
    both("incrbyfloat 1e3", "INCRBYFLOAT", "f4", "1e3");
    both("incrbyfloat 5.0e3", "INCRBYFLOAT", "f4", "5.0e3");
    both("incrbyfloat 1e21", "INCRBYFLOAT", "f5", "1e21");
    both("incrbyfloat 1e-7", "INCRBYFLOAT", "f6", "1e-7");
    both("incrbyfloat 1e-7 again", "INCRBYFLOAT", "f6", "1e-7");
    both("incrbyfloat -1.5", "INCRBYFLOAT", "f7", "-1.5");
    both("incrbyfloat +1.5", "INCRBYFLOAT", "f7", "+1.5");
    both("incrbyfloat inf", "INCRBYFLOAT", "f8", "inf");
    both("incrbyfloat nan", "INCRBYFLOAT", "f8", "nan");
    both("incrbyfloat abc", "INCRBYFLOAT", "f8", "abc");
    both("incrbyfloat empty", "INCRBYFLOAT", "f8", "");
    both("incrbyfloat 1.0 on int-valued", "INCRBYFLOAT", "f9", "1.0");
    both("incrbyfloat 3 on string 10", "SET", "f10", "10");
    both("incrbyfloat on '10'", "INCRBYFLOAT", "f10", "0.5");
    both("incrbyfloat on 'abc'", "SET", "f11", "abc");
    both("incrbyfloat on abc", "INCRBYFLOAT", "f11", "1");
    both("incrbyfloat on ' 1.5'", "SET", "f12", " 1.5");
    both("incrbyfloat on spaced", "INCRBYFLOAT", "f12", "1");
    both("incrbyfloat on '1.5f'", "SET", "f13", "1.5f");
    both("incrbyfloat on 1.5f", "INCRBYFLOAT", "f13", "1");
    both("incrbyfloat on '1.5d'", "SET", "f14", "1.5d");
    both("incrbyfloat on 1.5d", "INCRBYFLOAT", "f14", "1");
    both("incrbyfloat on 'NaN'", "SET", "f15", "NaN");
    both("incrbyfloat on NaN", "INCRBYFLOAT", "f15", "1");
    both("incrbyfloat on '0x1p3'", "SET", "f16", "0x1p3");
    both("incrbyfloat on hexfloat", "INCRBYFLOAT", "f16", "1");
    both("incrbyfloat on 'Infinity'", "SET", "f17", "Infinity");
    both("incrbyfloat on Infinity", "INCRBYFLOAT", "f17", "1");
    both("incrbyfloat 1.5f amount", "INCRBYFLOAT", "f18", "1.5f");
    both("incrbyfloat 1.5d amount", "INCRBYFLOAT", "f18", "1.5d");
    both("incrbyfloat hexfloat amount", "INCRBYFLOAT", "f18", "0x1p3");
    both("incrbyfloat big int amount", "INCRBYFLOAT", "f19", "12345678901234567890");
    both("incrbyfloat 0.1 x3", "INCRBYFLOAT", "f20", "0.1");
    both("incrbyfloat 0.1 x3", "INCRBYFLOAT", "f20", "0.1");
    both("incrbyfloat 0.1 x3", "INCRBYFLOAT", "f20", "0.1");
    both("incrbyfloat 3.0e0", "INCRBYFLOAT", "f21", "3.0e0");
    both("incrbyfloat 1.23456789012345678", "INCRBYFLOAT", "f22", "1.23456789012345678");
    both("incrbyfloat 100000000000000000000", "INCRBYFLOAT", "f23", "100000000000000000000");
    both("incrbyfloat 1e15", "INCRBYFLOAT", "f24", "1e15");
    both("incrbyfloat 1.5e15", "INCRBYFLOAT", "f24", "1.5e15");
    // D: errors and arity
    both("unknown command", "FOOBAR", "x");
    both("unknown lower", "foobar");
    both("get no key", "GET");
    both("get extra args", "GET", "a", "b");
    both("set one arg", "SET", "a");
    both("exists no key", "EXISTS");
    both("getdel no key", "GETDEL");
    both("ping 2 args", "PING", "a", "b");
    both("select missing db", "SELECT", "nosuchdb");
    both("hello 4", "HELLO", "4");
    raw("empty array", "*0\r\n");
    both("empty command name", cmd(""), 1);
    both("lowercase get", "get", "a3");
    both("mixed case set", "SeT", "mc", "1");
    both("ping after errors", "PING");
    // E: pipelining
    all("pipeline 3", new String[]{"SET", "p1", "1"}, new String[]{"INCR", "p1"}, new String[]{"GET", "p1"});
    all("pipeline with error in middle", new String[]{"SET", "p2", "x"}, new String[]{"INCR", "p2"}, new String[]{"GET", "p2"}, new String[]{"PING"});
    all("pipeline unknown+get", new String[]{"FOO"}, new String[]{"GET", "p2"});
    byte[] w = cmd("SET", "split", "value-split");
    A.out.write(w, 0, 7); A.out.flush(); Thread.sleep(100); A.out.write(w, 7, w.length - 7); A.out.flush();
    R.out.write(w, 0, 7); R.out.flush(); Thread.sleep(100); R.out.write(w, 7, w.length - 7); R.out.flush();
    System.out.println("split-write: A=" + show(A.reply()) + " R=" + show(R.reply()));
    both("get after split", "GET", "split");
    // byte-at-a-time
    byte[] w2 = cmd("SET", "bytewise", "bw");
    for (byte b : w2) { A.out.write(b); A.out.flush(); R.out.write(b); R.out.flush(); Thread.sleep(3); }
    System.out.println("bytewise: A=" + show(A.reply()) + " R=" + show(R.reply()));
    // F: inline commands
    raw("inline PING", "PING\r\n");
    both("ping after inline", "PING");
    raw("inline SET", "SET inl 1\r\n");
    raw("inline GET", "GET inl\r\n");
    both("ping after inline 2", "PING");
    // G: protocol errors
    raw("null bulk arg", "*2\r\n$3\r\nGET\r\n$-1\r\n");
    both("ping after null bulk", "PING");
    raw("array len 0 in middle", "*0\r\n*1\r\n$4\r\nPING\r\n");
    raw("neg multibulk", "*-1\r\n");
    both("ping after neg multibulk", "PING");
    raw("bulk shorter than declared tail", "*3\r\n$3\r\nSET\r\n$1\r\nk\r\n$3\r\nabcde\r\n");
    both("ping after length mismatch", "PING");
    raw("non-numeric multibulk", "*abc\r\n");
    both("ping after non-numeric", "PING");
  }
}
