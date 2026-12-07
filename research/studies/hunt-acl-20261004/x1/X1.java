import java.util.*;
public class X1 {
  public static void main(String[] a) throws Exception {
    H.start(a[0], null);
    String[] r = H.serverCmd("root", H.ROOTPW, "create database acl"); System.out.println("create db " + r[0] + " " + r[1]);
    for (String s : new String[] {
        "CREATE VERTEX TYPE Pub", "CREATE VERTEX TYPE Sec", "CREATE EDGE TYPE E", "CREATE DOCUMENT TYPE D",
        "CREATE PROPERTY Sec.code STRING", "CREATE INDEX ON Sec (code) UNIQUE",
        "CREATE PROPERTY Pub.name STRING", "CREATE INDEX ON Pub (name) NOTUNIQUE",
        "INSERT INTO Pub SET name = 'p1'", "INSERT INTO Sec SET code = 'SECRET1', body = 'top secret one'",
        "INSERT INTO D SET v = 1",
        "CREATE EDGE E FROM (SELECT FROM Pub WHERE name='p1') TO (SELECT FROM Sec WHERE code='SECRET1')" }) {
      r = H.rootCmd("acl", "sql", s); if (!r[0].equals("200")) System.out.println("SETUP FAIL " + s + " " + r[0] + " " + H.cut(r[1], 200));
    }
    H.groupAndUser("acl", "nosec", "[]", "{\"*\":{\"access\":[\"createRecord\",\"readRecord\",\"updateRecord\",\"deleteRecord\"]},\"Sec\":{\"access\":[]}}");
    H.groupAndUser("acl", "ro", "[]", "{\"*\":{\"access\":[\"readRecord\"]}}");
    r = H.rootCmd("acl", "sql", "SELECT @rid, code FROM Sec"); System.out.println("root sees " + H.cut(r[1], 200));
    String[][] stmts = {
      {"sql","SELECT FROM Sec"}, {"sql","SELECT count(*) FROM Sec"}, {"sql","SELECT code FROM Sec WHERE code = 'SECRET1'"},
      {"sql","SELECT count(*) FROM Sec WHERE code = 'SECRET1'"}, {"sql","SELECT FROM Sec WHERE code LIKE 'SEC%'"},
      {"sql","SELECT FROM bucket:Sec"}, {"sql","SELECT expand(out('E')) FROM Pub"}, {"sql","SELECT out('E').code AS c FROM Pub"},
      {"sql","SELECT out('E').size() AS c FROM Pub"},
      {"sql","SELECT FROM E"}, {"sql","SELECT count(*) FROM E"},
      {"sql","TRAVERSE out('E') FROM (SELECT FROM Pub)"},
      {"sql","SELECT FROM (SELECT FROM Sec)"}, {"sql","SELECT max(code) FROM Sec"},
      {"sql","SELECT FROM schema:types"}, {"sql","SELECT FROM schema:indexes"},
      {"opencypher","MATCH (s:Sec) RETURN s.code"}, {"opencypher","MATCH (s:Sec) RETURN count(s)"}, {"opencypher","MATCH (p:Pub)-[:E]->(s) RETURN s.code"},
      {"opencypher","MATCH (n) RETURN labels(n), n.code"},
      {"cypher","MATCH (s:Sec) RETURN s.code"},
      {"gremlin","g.V().hasLabel('Sec').values('code')"}, {"gremlin","g.V().hasLabel('Pub').out('E').values('code')"},
      {"graphql","{ Sec { code } }"},
      {"sqlscript","SELECT FROM Sec;"},
      {"sql","INSERT INTO Sec SET code='NEW1'"}, {"sql","UPDATE Sec SET body='x'"}, {"sql","DELETE FROM Sec"},
      {"sql","TRUNCATE TYPE Sec"}, {"sql","CREATE VERTEX Sec SET code='NEW2'"}, {"opencypher","CREATE (:Sec {code:'NEW3'})"},
      {"gremlin","g.addV('Sec').property('code','NEW4')"},
      {"sql","INSERT INTO Pub SET name='from_ro'"},
      {"sql","UPDATE Pub SET name='x'"},{"sql","DELETE FROM Pub"},
      {"opencypher","CREATE (:Pub {name:'cy'})"}, {"opencypher","MATCH (p:Pub) SET p.name = 'cy2'"}, {"opencypher","MATCH (p:Pub) DETACH DELETE p"},
      {"gremlin","g.addV('Pub').property('name','gr')"}, {"gremlin","g.V().hasLabel('Pub').drop()"},
      {"sql","CREATE EDGE E FROM (SELECT FROM Pub) TO (SELECT FROM Pub)"},
      {"sql","CREATE DOCUMENT TYPE Evil"}, {"sql","DROP TYPE D"}, {"sql","ALTER DATABASE `arcadedb.x` 1"},
      {"sql","CREATE USER evil IDENTIFIED BY 'x'"},
      {"sql","BACKUP DATABASE file:///tmp/acl-backup.zip"}, {"sql","EXPORT DATABASE file:///tmp/acl-export.json.gz"},
      {"sql","CHECK DATABASE"},
      {"sql","IMPORT DATABASE file:///tmp/nothing.json"},
      {"sql","DEFINE FUNCTION acl.f \"return 1\" LANGUAGE js"},
      {"sql","SELECT sleep(1)"}, {"sql","SELECT eval('1+1')"},
      {"sql","SELECT FROM #1:0"}, {"sql","SELECT FROM (SELECT FROM Sec)"},
    };
    for (String u : new String[] {"nosec", "ro"}) {
      System.out.println("=== user " + u);
      for (String[] st : stmts) {
        r = H.cmd(u, H.pw(u), "acl", st[0], st[1]);
        System.out.println(u + " [" + st[0] + "] " + st[1] + " -> " + r[0] + " " + H.cut(r[1], 170));
      }
    }
    H.server.stop();
  }
}
