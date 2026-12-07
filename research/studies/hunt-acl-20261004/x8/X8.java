import java.io.*;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.sql.*;
import java.util.*;
import org.neo4j.driver.*;
import com.mongodb.*;
import com.mongodb.client.*;
import org.bson.Document;

public class X8 {
  static String cut(String s) { return H.cut(String.valueOf(s), 170); }
  public static void main(String[] a) throws Exception {
    int pg = H.freePort(), bolt = H.freePort(), redis = H.freePort(), mongo = H.freePort();
    System.setProperty("arcadedb.postgres.port", String.valueOf(pg)); System.setProperty("arcadedb.postgres.host", "127.0.0.1");
    System.setProperty("arcadedb.bolt.port", String.valueOf(bolt)); System.setProperty("arcadedb.bolt.host", "127.0.0.1");
    System.setProperty("arcadedb.redis.port", String.valueOf(redis)); System.setProperty("arcadedb.redis.host", "127.0.0.1");
    System.setProperty("arcadedb.mongo.port", String.valueOf(mongo)); System.setProperty("arcadedb.mongo.host", "127.0.0.1");
    H.start(a[0], "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin,Bolt:com.arcadedb.bolt.BoltProtocolPlugin,Redis:com.arcadedb.redis.RedisProtocolPlugin,MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin");
    H.serverCmd("root", H.ROOTPW, "create database acl");
    for (String st : new String[] { "CREATE VERTEX TYPE Pub", "CREATE VERTEX TYPE Sec", "CREATE EDGE TYPE E", "CREATE DOCUMENT TYPE Doc",
        "CREATE PROPERTY Sec.code STRING", "CREATE INDEX ON Sec (code) UNIQUE",
        "INSERT INTO Pub SET name = 'p1'", "INSERT INTO Sec SET code = 'SECRET1', body='top secret one'", "INSERT INTO Doc SET v = 1" }) {
      String[] r = H.rootCmd("acl", "sql", st); if (!r[0].equals("200")) System.out.println("SETUP FAIL " + st + " " + H.cut(r[1], 200));
    }
    String full = "[\"createRecord\",\"readRecord\",\"updateRecord\",\"deleteRecord\"]";
    H.groupAndUser("acl", "nosec", "[]", "{\"*\":{\"access\":" + full + "},\"Sec\":{\"access\":[]}}");
    H.groupAndUser("acl", "rotest", "[]", "{\"*\":{\"access\":[\"readRecord\"]}}");
    for (String u : new String[] {"nosec", "rotest"}) {
      System.out.println("=== user " + u);
      // ---- Postgres
      String[] pgs = { "SELECT code FROM Sec", "SELECT count(*) FROM Sec", "INSERT INTO Sec (code) VALUES ('PG1')", "UPDATE Sec SET code='PGX'", "DELETE FROM Sec",
          "INSERT INTO Pub (name) VALUES ('pg')", "UPDATE Pub SET name='pgx'", "DELETE FROM Pub", "CREATE DOCUMENT TYPE PgEvil", "SELECT FROM Doc" };
      try (Connection c = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:" + pg + "/acl?sslmode=disable&preferQueryMode=simple", u, H.pw(u))) {
        for (String q : pgs) {
          try (Statement s = c.createStatement()) {
            boolean rs = s.execute(q);
            String res;
            if (rs) { ResultSet r = s.getResultSet(); int n = 0; String first = ""; while (r.next()) { if (n++ == 0) first = r.getString(1); } res = "rows=" + n + " first=" + first; } else res = "updateCount=" + s.getUpdateCount();
            System.out.println("PG  " + q + " -> OK " + res);
          } catch (SQLException e) { System.out.println("PG  " + q + " -> " + e.getSQLState() + " " + cut(e.getMessage())); }
        }
      } catch (Exception e) { System.out.println("PG connect: " + cut(e.toString())); }
      // ---- Bolt
      try (org.neo4j.driver.Driver d = GraphDatabase.driver("bolt://127.0.0.1:" + bolt, AuthTokens.basic(u, H.pw(u))); org.neo4j.driver.Session s = d.session(SessionConfig.forDatabase("acl"))) {
        for (String q : new String[] { "MATCH (s:Sec) RETURN s.code", "MATCH (s:Sec) RETURN count(s)", "MATCH (p:Pub)-[r:E]->(s) RETURN labels(s)", "CREATE (:Sec {code:'B1'})", "MATCH (s:Sec) SET s.code='BX'", "MATCH (s:Sec) DELETE s",
            "CREATE (:Pub {name:'bolt'})", "MATCH (p:Pub) SET p.name='bx'", "MATCH (p:Pub) DETACH DELETE p", "CALL db.labels()" }) {
          try { var rs = s.run(q).list(); System.out.println("BOLT " + q + " -> OK rows=" + rs.size() + (rs.isEmpty() ? "" : " first=" + cut(rs.get(0).asMap().toString()))); }
          catch (Exception e) { System.out.println("BOLT " + q + " -> " + cut(e.getClass().getSimpleName() + ": " + e.getMessage())); }
        }
      } catch (Exception e) { System.out.println("BOLT connect: " + cut(e.toString())); }
      // ---- Mongo
      try (MongoClient mc = MongoClients.create(MongoClientSettings.builder().applyConnectionString(new ConnectionString("mongodb://127.0.0.1:" + mongo + "/?serverSelectionTimeoutMS=5000"))
          .credential(MongoCredential.createPlainCredential(u, "acl", H.pw(u).toCharArray())).build())) {
        MongoDatabase md = mc.getDatabase("acl");
        String[] ops = { "find Sec", "count Sec", "insert Sec", "update Sec", "delete Sec", "find Pub", "insert Pub", "update Pub", "delete Pub", "listCollections", "insert NewColl", "drop Doc" };
        for (String op : ops) {
          try {
            String[] p = op.split(" ");
            String res = switch (p[0]) {
              case "find" -> { var l = md.getCollection(p[1]).find().into(new ArrayList<>()); yield "docs=" + l.size() + (l.isEmpty() ? "" : " first=" + cut(l.get(0).toJson())); }
              case "count" -> "count=" + md.getCollection(p[1]).countDocuments();
              case "insert" -> { md.getCollection(p[1]).insertOne(new Document("code", "M1").append("name", "m")); yield "inserted"; }
              case "update" -> "modified=" + md.getCollection(p[1]).updateMany(new Document(), new Document("$set", new Document("name", "mx"))).getModifiedCount();
              case "delete" -> "deleted=" + md.getCollection(p[1]).deleteMany(new Document()).getDeletedCount();
              case "listCollections" -> "colls=" + md.listCollectionNames().into(new ArrayList<>());
              case "drop" -> { md.getCollection(p[1]).drop(); yield "dropped"; }
              default -> "?";
            };
            System.out.println("MONGO " + op + " -> OK " + res);
          } catch (Exception e) { System.out.println("MONGO " + op + " -> " + cut(e.getClass().getSimpleName() + ": " + e.getMessage())); }
        }
      } catch (Exception e) { System.out.println("MONGO connect: " + cut(e.toString())); }
      // ---- Redis (RESP2 by hand)
      try (Socket so = new Socket("127.0.0.1", redis)) {
        so.setSoTimeout(5000);
        OutputStream os = so.getOutputStream(); BufferedReader in = new BufferedReader(new InputStreamReader(so.getInputStream(), StandardCharsets.UTF_8));
        String[][] cmds = { {"AUTH", u, H.pw(u)}, {"SELECT", "acl"}, {"HGET", "acl.Sec[code]", "SECRET1"}, {"HEXISTS", "acl.Sec[code]", "SECRET1"}, {"HGET", "acl.#4:0", "x"}, {"HMGET", "acl", "#4:0"},
            {"HSET", "acl", "Sec", "{\"code\":\"R1\"}"}, {"HSET", "acl", "Pub", "{\"name\":\"R2\"}"}, {"HDEL", "acl.#4:0", "x"}, {"HDEL", "acl.Sec[code]", "SECRET1"}, {"HDEL", "acl.Pub[name]", "p1"} };
        for (String[] cmd : cmds) {
          StringBuilder sb = new StringBuilder("*" + cmd.length + "\r\n");
          for (String x : cmd) sb.append("$").append(x.getBytes(StandardCharsets.UTF_8).length).append("\r\n").append(x).append("\r\n");
          os.write(sb.toString().getBytes(StandardCharsets.UTF_8)); os.flush();
          String l = in.readLine(); String rep = l;
          if (l != null && l.startsWith("$") && !l.equals("$-1")) rep = l + " " + in.readLine();
          else if (l != null && l.startsWith("*")) { StringBuilder b = new StringBuilder(l); int n = Integer.parseInt(l.substring(1)); for (int i = 0; i < n; i++) { String h = in.readLine(); b.append(" ").append(h); if (h.startsWith("$") && !h.equals("$-1")) b.append(" ").append(in.readLine()); } rep = b.toString(); }
          System.out.println("REDIS " + String.join(" ", cmd) + " -> " + cut(rep));
        }
      } catch (Exception e) { System.out.println("REDIS: " + cut(e.toString())); }
    }
    for (String q : new String[] {"SELECT code FROM Sec", "SELECT name FROM Pub", "SELECT count(*) AS e FROM E", "SELECT FROM Doc"}) System.out.println("root " + q + ": " + H.cut(H.rootCmd("acl", "sql", q)[1], 220));
    H.server.stop();
  }
}
