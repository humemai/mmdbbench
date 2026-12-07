import java.util.*;
public class X5 {
  static void show(String label, String[] r) { System.out.println(label + " -> " + r[0] + " " + H.cut(r[1].replaceAll("\"requestId\":\"[^\"]*\",", ""), 400)); }
  public static void main(String[] a) throws Exception {
    H.start(a[0], null);
    H.serverCmd("root", H.ROOTPW, "create database acl");
    for (String s : new String[] { "CREATE VERTEX TYPE Pub", "CREATE VERTEX TYPE Sec", "CREATE EDGE TYPE E",
        "INSERT INTO Pub SET name = 'p1'", "INSERT INTO Sec SET code = 'SECRET1'" }) H.rootCmd("acl", "sql", s);
    String full = "[\"createRecord\",\"readRecord\",\"updateRecord\",\"deleteRecord\"]";
    H.groupAndUser("acl", "u", "[]", "{\"*\":{\"access\":" + full + "},\"Sec\":{\"access\":[\"readRecord\"]}}");
    show("u: batch edge Pub #1:0 -> Sec #4:0", H.http("u", H.pw("u"), "POST", "/api/v1/batch/acl", "{\"@type\":\"edge\",\"@class\":\"E\",\"@from\":\"#1:0\",\"@to\":\"#4:0\"}\n"));
    show("root: SELECT FROM E", H.rootCmd("acl", "sql", "SELECT @rid, @out, @in FROM E"));
    show("root: Pub out('E')", H.rootCmd("acl", "sql", "SELECT out('E').size() AS outs, outE('E').size() AS oute FROM Pub"));
    show("root: Sec in('E')", H.rootCmd("acl", "sql", "SELECT in('E').size() AS ins FROM Sec"));
    show("root: CHECK DATABASE", H.rootCmd("acl", "sql", "CHECK DATABASE"));
    show("root: MATCH", H.rootCmd("acl", "opencypher", "MATCH (p:Pub)-[r:E]->(s:Sec) RETURN count(r) AS c"));
    H.server.stop();
  }
}
