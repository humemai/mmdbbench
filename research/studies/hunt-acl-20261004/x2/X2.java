import java.util.*;
public class X2 {
  public static void main(String[] a) throws Exception {
    H.start(a[0], null);
    String[] r = H.serverCmd("root", H.ROOTPW, "create database acl"); System.out.println("create db " + r[0] + " " + r[1]);
    for (String s : new String[] {
        "CREATE VERTEX TYPE Pub", "CREATE VERTEX TYPE Sec", "CREATE EDGE TYPE E", "CREATE DOCUMENT TYPE D", "CREATE DOCUMENT TYPE SD",
        "CREATE PROPERTY Sec.code STRING", "CREATE INDEX ON Sec (code) UNIQUE",
        "CREATE PROPERTY Sec.body STRING", "CREATE INDEX ON Sec (body) FULL_TEXT",
        "CREATE PROPERTY Sec.emb ARRAY_OF_FLOATS", "CREATE INDEX ON Sec (emb) LSM_VECTOR METADATA {dimensions:3, similarity:'COSINE'}",
        "CREATE PROPERTY SD.code STRING", "CREATE INDEX ON SD (code) UNIQUE",
        "CREATE PROPERTY Pub.name STRING", "CREATE INDEX ON Pub (name) NOTUNIQUE",
        "INSERT INTO Pub SET name = 'p1'", "INSERT INTO Sec SET code = 'SECRET1', body = 'top secret one', emb=[0.1,0.2,0.3]",
        "INSERT INTO SD SET code = 'SDSECRET'",
        "CREATE EDGE E FROM (SELECT FROM Pub WHERE name='p1') TO (SELECT FROM Sec WHERE code='SECRET1') SET w = 5" }) {
      r = H.rootCmd("acl", "sql", s); if (!r[0].equals("200")) System.out.println("SETUP FAIL " + s + " " + r[0] + " " + H.cut(r[1], 200));
    }
    String all = "[\"createRecord\",\"readRecord\",\"updateRecord\",\"deleteRecord\"]";
    H.groupAndUser("acl", "nosec", "[]", "{\"*\":{\"access\":" + all + "},\"Sec\":{\"access\":[]},\"SD\":{\"access\":[]}}");
    H.groupAndUser("acl", "wo", "[]", "{\"*\":{\"access\":[\"readRecord\"]},\"Sec\":{\"access\":[\"createRecord\"]}}");
    r = H.rootCmd("acl", "sql", "SELECT @rid, code FROM Sec"); System.out.println("root sees " + H.cut(r[1], 200));
    r = H.rootCmd("acl", "sql", "SELECT @rid, code FROM SD"); System.out.println("root sees " + H.cut(r[1], 200));
    String[][] stmts = {
      {"sql","SELECT FROM #4:0"}, {"sql","SELECT FROM [#4:0]"}, {"sql","SELECT FROM (SELECT FROM #4:0)"}, {"sql","SELECT @rid, @type FROM #4:0"},
      {"sql","SELECT FROM index:Sec[code]"}, {"sql","SELECT FROM index:Sec[code] WHERE key = 'SECRET1'"}, {"sql","SELECT count(*) FROM index:Sec[code]"},
      {"sql","SELECT FROM index:`Sec[code]`"},
      {"sql","SELECT FROM bucket:Sec_0"}, {"sql","SELECT count(*) FROM bucket:Sec_0"}, {"sql","SELECT FROM bucket:#4"},
      {"sql","SELECT FROM Sec_0"},
      {"sql","SELECT FROM Sec WHERE SEARCH_INDEX('Sec[body]', 'secret') = true"},
      {"sql","SELECT SEARCH_INDEX('Sec[body]', 'secret') FROM Pub"},
      {"sql","SELECT expand(SEARCH_INDEX('Sec[body]', 'secret'))"},
      {"sql","SELECT expand(vectorNeighbors('Sec[emb]', [0.1,0.2,0.3], 3))"},
      {"sql","SELECT vectorNeighbors('Sec[emb]', [0.1,0.2,0.3], 3) FROM Pub"},
      {"sql","SELECT expand(vector.neighbors('Sec[emb]', [0.1,0.2,0.3], 3))"},
      {"sql","SELECT out('E')[0].@rid AS r FROM Pub"}, {"sql","SELECT outE('E').w AS w, outE('E').in AS i FROM Pub"},
      {"sql","SELECT outE('E').inV().@rid AS i FROM Pub"},
      {"sql","SELECT expand(outE('E').inV()) FROM Pub"},
      {"sql","SELECT bothE().in FROM Pub"},
      {"sql","SELECT FROM Pub WHERE out('E').size() > 0"},
      {"sql","SELECT FROM E WHERE in.code = 'SECRET1'"}, {"sql","SELECT FROM E WHERE in = #4:0"},
      {"sql","SELECT in.code FROM E"}, {"sql","SELECT in.@type FROM E"}, {"sql","SELECT in FROM E"},{"sql","SELECT expand(in) FROM E"}, {"sql","SELECT expand(inV()) FROM E"},
      {"sql","SELECT $a FROM Pub LET $a = (SELECT FROM Sec)"},
      {"sql","SELECT (SELECT code FROM Sec) AS x FROM Pub"},
      {"sql","SELECT FROM Pub WHERE (SELECT count(*) FROM Sec) > 0"},
      {"sql","SELECT FROM Pub WHERE name IN (SELECT code FROM Sec)"},
      {"sql","SELECT code FROM Sec UNION SELECT name FROM Pub"},
      {"sql","BEGIN; SELECT FROM Sec; COMMIT;"},
      {"sqlscript","LET $x = SELECT FROM Sec; RETURN $x;"},
      {"sqlscript","LET $x = SELECT FROM #4:0; RETURN $x;"},
      {"sql","MATCH {type: Sec, as: s} RETURN s.code"},
      {"sql","MATCH {type: Pub, as: p}-E->{as: s} RETURN s.code"},
      {"sql","SELECT FROM D"},
      {"opencypher","MATCH (n) WHERE id(n) = '#4:0' RETURN n.code"},
      {"opencypher","MATCH ()-[r:E]->(s) RETURN s.code, r.w"},
      {"opencypher","MATCH (p:Pub)-[r:E]->(s) RETURN id(s), labels(s)"},
      {"opencypher","MATCH (p:Pub) RETURN size((p)-[:E]->()) AS c"},
      {"opencypher","MATCH (p:Pub) RETURN [(p)-[:E]->(s) | s.code] AS c"},
      {"opencypher","MATCH (p:Pub) WHERE EXISTS { (p)-[:E]->(:Sec {code:'SECRET1'}) } RETURN p.name"},
      {"opencypher","MATCH (p:Pub) RETURN p.name, COUNT { (p)-[:E]->(:Sec) } AS c"},
      {"opencypher","CALL db.labels()"}, {"opencypher","CALL db.schema.nodeTypeProperties()"},
      {"gremlin","g.V('#4:0').values('code')"}, {"gremlin","g.V().values('code')"}, {"gremlin","g.V().outE().inV().values('code')"}, {"gremlin","g.V().count()"},
      {"gremlin","g.V().hasLabel('Sec').count()"}, {"gremlin","g.E().inV().values('code')"},{"gremlin","g.V().has('code','SECRET1').count()"},
    };
    for (String u : new String[] {"nosec", "wo"}) {
      System.out.println("=== user " + u);
      for (String[] st : stmts) {
        r = H.cmd(u, H.pw(u), "acl", st[0], st[1]);
        System.out.println(u + " [" + st[0] + "] " + st[1] + " -> " + r[0] + " " + H.cut(r[1].replaceAll("\"requestId\":\"[^\"]*\",", ""), 150));
      }
    }
    H.server.stop();
  }
}
