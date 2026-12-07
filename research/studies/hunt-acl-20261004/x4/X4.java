import java.util.*;
public class X4 {
  static void show(String label, String[] r) { System.out.println(label + " -> " + r[0] + " " + H.cut(r[1].replaceAll("\"requestId\":\"[^\"]*\",", ""), 260)); }
  public static void main(String[] a) throws Exception {
    H.start(a[0], null);
    String[] r = H.serverCmd("root", H.ROOTPW, "create database acl"); System.out.println("create db " + r[0] + " " + r[1]);
    for (String s : new String[] { "CREATE VERTEX TYPE Pub", "CREATE VERTEX TYPE Sec", "CREATE EDGE TYPE E",
        "INSERT INTO Pub SET name = 'p1'", "INSERT INTO Sec SET code = 'SECRET1'" }) {
      r = H.rootCmd("acl", "sql", s); if (!r[0].equals("200")) System.out.println("SETUP FAIL " + s + " " + r[0] + " " + H.cut(r[1], 200));
    }
    // Sec: read only. E: full. Pub: full.
    String full = "[\"createRecord\",\"readRecord\",\"updateRecord\",\"deleteRecord\"]";
    H.groupAndUser("acl", "secro", "[]", "{\"*\":{\"access\":" + full + "},\"Sec\":{\"access\":[\"readRecord\"]}}");
    H.groupAndUser("acl", "secnone", "[]", "{\"*\":{\"access\":" + full + "},\"Sec\":{\"access\":[]}}");
    String nd = "application/x-ndjson";
    for (String u : new String[] {"secro", "secnone"}) {
      System.out.println("=== " + u + " (edge type E and Pub fully writable; Sec has no updateRecord)");
      show(u + " batch edge #1:0->#4:0 (Sec existing)", H.http(u, H.pw(u), "POST", "/api/v1/batch/acl", "{\"@type\":\"edge\",\"@class\":\"E\",\"@from\":\"#1:0\",\"@to\":\"#4:0\"}\n"));
      r = H.rootCmd("acl", "sql", "SELECT @rid, @in, @out FROM E"); System.out.println("   edges now: " + H.cut(r[1], 200)); H.rootCmd("acl", "sql", "DELETE FROM E UNSAFE");
      show(u + " batch edge #4:0->#1:0 (Sec as source)", H.http(u, H.pw(u), "POST", "/api/v1/batch/acl", "{\"@type\":\"edge\",\"@class\":\"E\",\"@from\":\"#4:0\",\"@to\":\"#1:0\"}\n"));
      r = H.rootCmd("acl", "sql", "SELECT @rid, @in, @out FROM E"); System.out.println("   edges now: " + H.cut(r[1], 200)); H.rootCmd("acl", "sql", "DELETE FROM E UNSAFE");
      show(u + " sql create edge", H.cmd(u, H.pw(u), "acl", "sql", "CREATE EDGE E FROM (SELECT FROM Pub) TO #4:0"));
      r = H.rootCmd("acl", "sql", "SELECT @rid, @in, @out FROM E"); System.out.println("   edges now: " + H.cut(r[1], 200)); H.rootCmd("acl", "sql", "DELETE FROM E UNSAFE");
      show(u + " sql create edge from sec", H.cmd(u, H.pw(u), "acl", "sql", "CREATE EDGE E FROM #4:0 TO (SELECT FROM Pub)"));
      r = H.rootCmd("acl", "sql", "SELECT @rid, @in, @out FROM E"); System.out.println("   edges now: " + H.cut(r[1], 200)); H.rootCmd("acl", "sql", "DELETE FROM E UNSAFE");
      show(u + " cypher create rel", H.cmd(u, H.pw(u), "acl", "opencypher", "MATCH (p:Pub), (s:Sec) CREATE (p)-[:E]->(s)"));
      r = H.rootCmd("acl", "sql", "SELECT @rid, @in, @out FROM E"); System.out.println("   edges now: " + H.cut(r[1], 200)); H.rootCmd("acl", "sql", "DELETE FROM E UNSAFE");
      show(u + " gremlin addE", H.cmd(u, H.pw(u), "acl", "gremlin", "g.V().hasLabel('Pub').as('a').V().hasLabel('Sec').addE('E').from('a')"));
      r = H.rootCmd("acl", "sql", "SELECT @rid, @in, @out FROM E"); System.out.println("   edges now: " + H.cut(r[1], 200)); H.rootCmd("acl", "sql", "DELETE FROM E UNSAFE");
      show(u + " sql create vertex+edge in script", H.cmd(u, H.pw(u), "acl", "sqlscript", "CREATE EDGE E FROM #1:0 TO #4:0;"));
      r = H.rootCmd("acl", "sql", "SELECT @rid, @in, @out FROM E"); System.out.println("   edges now: " + H.cut(r[1], 200)); H.rootCmd("acl", "sql", "DELETE FROM E UNSAFE");
      r = H.rootCmd("acl", "sql", "SELECT count(*) AS n FROM E"); System.out.println("root edges: " + H.cut(r[1], 200));
      r = H.rootCmd("acl", "sql", "SELECT in('E').size() AS ins, out('E').size() AS outs FROM Sec"); System.out.println("root Sec edge counts: " + H.cut(r[1], 200));
      H.rootCmd("acl", "sql", "DELETE FROM E");
    }
    H.server.stop();
  }
}
