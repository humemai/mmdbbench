import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** usage: java PointJava.java http OP [N] | emb OP [N].  Warm 2000 calls, then N timed; prints p50/p90 in us. */
public class PointJava {
  static final String CYR = "MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age";
  static int[] ids;
  static void report(String tag, String op, long[] lat) {
    Arrays.sort(lat); int n = lat.length;
    System.out.printf("%-8s %-10s p50=%6.1f p10=%6.1f p90=%6.1f p99=%6.1f us n=%d%n", tag, op, lat[n/2]/1e3, lat[n/10]/1e3, lat[n*9/10]/1e3, lat[n*99/100]/1e3, n);
  }
  static String json(String op, int pid) {
    switch (op) {
      case "cy.noop": return "{\"language\":\"opencypher\",\"command\":\"RETURN 1 AS x\",\"limit\":-1}";
      case "cy.read1": return "{\"language\":\"opencypher\",\"command\":\"" + CYR + "\",\"params\":{\"id\":" + pid + "},\"limit\":-1}";
      case "sql.read1": return "{\"language\":\"sql\",\"command\":\"SELECT name, age FROM Person WHERE id = :id\",\"params\":{\"id\":" + pid + "}}";
      default: throw new RuntimeException(op);
    }
  }
  public static void main(String[] a) throws Exception {
    String mode = a[0], op = a[1]; int N = a.length > 2 ? Integer.parseInt(a[2]) : 3000; int W = 2000;
    Random r = new Random(7); ids = new int[N + W]; for (int i = 0; i < ids.length; i++) ids[i] = r.nextInt(20000);
    long[] lat = new long[N];
    if (mode.equals("http")) {
      int port = a.length > 3 ? Integer.parseInt(a[3]) : 2680;
      String auth = "Basic " + Base64.getEncoder().encodeToString("root:dbbenchpass".getBytes());
      try (Socket s = new Socket("127.0.0.1", port)) {
        s.setTcpNoDelay(true);
        OutputStream out = s.getOutputStream(); InputStream in = new BufferedInputStream(s.getInputStream(), 65536);
        byte[][] pre = new byte[N + W][];
        for (int i = 0; i < pre.length; i++) {
          if (op.equals("ping")) pre[i] = ("GET /api/v1/ready HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n").getBytes();
          else { byte[] d = json(op, ids[i]).getBytes(StandardCharsets.UTF_8);
            byte[] h = ("POST /api/v1/query/bench HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: " + auth + "\r\nContent-Type: application/json\r\nContent-Length: " + d.length + "\r\n\r\n").getBytes();
            byte[] m = new byte[h.length + d.length]; System.arraycopy(h, 0, m, 0, h.length); System.arraycopy(d, 0, m, h.length, d.length); pre[i] = m; }
        }
        byte[] buf = new byte[65536];
        for (int i = 0; i < N + W; i++) {
          long t0 = System.nanoTime();
          out.write(pre[i]); out.flush();
          // read headers byte-wise to the blank line, then Content-Length body
          int cl = 0; int state = 0; StringBuilder line = new StringBuilder();
          while (true) { int c = in.read(); if (c < 0) throw new EOFException();
            if (c == '\r') continue;
            if (c == '\n') { if (line.length() == 0) break; String l = line.toString(); if (l.regionMatches(true, 0, "content-length:", 0, 15)) cl = Integer.parseInt(l.substring(15).trim()); line.setLength(0); }
            else line.append((char) c); }
          int got = 0; while (got < cl) { int k = in.read(buf, 0, Math.min(buf.length, cl - got)); if (k < 0) throw new EOFException(); got += k; }
          long t1 = System.nanoTime();
          if (i >= W) lat[i - W] = t1 - t0;
        }
      }
      report("javahttp", op, lat);
    } else {
      com.arcadedb.database.DatabaseFactory f = new com.arcadedb.database.DatabaseFactory(System.getProperty("dbpath"));
      com.arcadedb.database.Database db = f.exists() ? f.open() : f.create();
      if (!db.getSchema().existsType("Person")) {
        db.command("sql", "CREATE VERTEX TYPE Person"); db.command("sql", "CREATE PROPERTY Person.id LONG");
        db.command("sql", "CREATE PROPERTY Person.name STRING"); db.command("sql", "CREATE PROPERTY Person.age INTEGER");
        db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
        db.begin();
        for (int i = 0; i < 20000; i++) { db.newVertex("Person").set("id", (long) i).set("name", "n" + i).set("age", 18 + i % 60).save(); if (i % 5000 == 4999) { db.commit(); db.begin(); } }
        db.commit();
      }
      for (int i = 0; i < N + W; i++) {
        long t0 = System.nanoTime();
        com.arcadedb.query.sql.executor.ResultSet rs;
        switch (op) {
          case "cy.read1": rs = db.query("opencypher", CYR, Map.of("id", ids[i])); break;
          case "sql.read1": rs = db.query("sql", "SELECT name, age FROM Person WHERE id = :id", Map.of("id", ids[i])); break;
          case "cy.noop": rs = db.query("opencypher", "RETURN 1 AS x"); break;
          default: throw new RuntimeException(op);
        }
        int cnt = 0; while (rs.hasNext()) { com.arcadedb.query.sql.executor.Result x = rs.next(); x.getProperty(op.equals("cy.noop") ? "x" : "name"); cnt++; }
        rs.close();
        long t1 = System.nanoTime();
        if (cnt != 1) throw new RuntimeException("rows " + cnt);
        if (i >= W) lat[i - W] = t1 - t0;
      }
      report("embedded", op, lat);
      db.close();
    }
  }
}
