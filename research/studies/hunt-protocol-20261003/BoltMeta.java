import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ArcadeDBServer;
import org.neo4j.driver.*;
import org.neo4j.driver.types.*;

import java.sql.Connection;
import java.sql.DriverManager;
import java.util.*;

/** Bolt node/relationship/path structures and Postgres column metadata vs embedded. */
public class BoltMeta {
  static String PW = UUID.randomUUID().toString();

  public static void main(String[] args) throws Exception {
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, PW);
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    cfg.setValue(GlobalConfiguration.SERVER_PLUGINS,
        "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin,Bolt:com.arcadedb.bolt.BoltProtocolPlugin");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    Database db = server.getOrCreateDatabase("hunt");
    db.transaction(() -> {
      db.command("opencypher", "CREATE (a:Person:Admin {name: 'a', id: 1})-[:KNOWS {since: 2020}]->(b:Person {name: 'b', id: 2}), (b)-[:KNOWS {since: 2021}]->(c:City {name: 'c'}), (c)-[:SELF {w: 1}]->(c)").close();
    });
    System.out.println("-- embedded");
    for (String q : new String[] { "MATCH (a)-[r]->(b) RETURN a, r, b, labels(a) AS la, type(r) AS t, elementId(a) AS ea, elementId(r) AS er, elementId(b) AS eb, id(a) AS ia ORDER BY ea, er",
        "MATCH p = (a:Person {id: 1})-[:KNOWS*1..2]->(x) RETURN p, length(p) AS len ORDER BY len" }) {
      try (ResultSet rs = db.query("opencypher", q)) {
        rs.stream().forEach(r -> System.out.println("  " + r.toJSON()));
      }
    }
    System.out.println("-- bolt");
    try (Driver d = GraphDatabase.driver("bolt://127.0.0.1:7687", AuthTokens.basic("root", PW)); Session s = d.session(SessionConfig.forDatabase("hunt"))) {
      for (var r : s.run("MATCH (a)-[r]->(b) RETURN a, r, b, labels(a) AS la, type(r) AS t, elementId(a) AS ea, elementId(r) AS er, elementId(b) AS eb, id(a) AS ia ORDER BY ea, er").list()) {
        Node a = r.get("a").asNode(), b = r.get("b").asNode();
        Relationship rel = r.get("r").asRelationship();
        System.out.println("  a labels=" + a.labels() + " eid=" + a.elementId() + " props=" + a.asMap() + " | la=" + r.get("la") + " ea=" + r.get("ea") + " ia=" + r.get("ia")
            + " a.id()=" + safeId(a));
        System.out.println("    r type=" + rel.type() + " eid=" + rel.elementId() + " start=" + rel.startNodeElementId() + " end=" + rel.endNodeElementId() + " props=" + rel.asMap()
            + " | t=" + r.get("t") + " er=" + r.get("er"));
        System.out.println("    b labels=" + b.labels() + " eid=" + b.elementId() + " | eb=" + r.get("eb") + " consistent=" + (rel.startNodeElementId().equals(a.elementId()) && rel.endNodeElementId().equals(b.elementId())
            && a.elementId().equals(r.get("ea").asString()) && rel.elementId().equals(r.get("er").asString())));
      }
      for (var r : s.run("MATCH p = (a:Person {id: 1})-[:KNOWS*1..2]->(x) RETURN p, length(p) AS len ORDER BY len").list()) {
        Path p = r.get("p").asPath();
        StringBuilder sb = new StringBuilder("  path len=" + r.get("len") + " size=" + p.length() + " start=" + p.start().get("name") + " end=" + p.end().get("name") + " segs=");
        for (Path.Segment seg : p)
          sb.append("(").append(seg.start().get("name")).append(")-[").append(seg.relationship().type()).append(" ").append(seg.relationship().startNodeElementId().equals(seg.start().elementId())).append("]->(")
              .append(seg.end().get("name")).append(") ");
        System.out.println(sb);
      }
      // element id round trip: use the element id from a node as a parameter
      String eid = s.run("MATCH (n:City) RETURN n").single().get("n").asNode().elementId();
      System.out.println("  lookup by elementId param: " + s.run("MATCH (n) WHERE elementId(n) = $e RETURN n.name AS name", Map.of("e", eid)).list(x -> x.get("name").asString()));
    }
    System.out.println("-- postgres metadata");
    try (Connection c = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:5432/hunt?sslmode=disable", "root", PW); var st = c.createStatement()) {
      for (String q : new String[] { "SELECT count(*) AS c, sum(id) AS s, avg(id) AS a, max(name) AS m FROM Person", "SELECT name, id, @rid AS r FROM Person ORDER BY id",
          "{cypher} MATCH (a:Person) RETURN a.name AS name, a.id AS id, count(*) AS c ORDER BY id" }) {
        try (var rs = st.executeQuery(q)) {
          var md = rs.getMetaData();
          StringBuilder sb = new StringBuilder("  " + q + "\n    cols:");
          for (int i = 1; i <= md.getColumnCount(); i++)
            sb.append(" ").append(md.getColumnLabel(i)).append(":").append(md.getColumnTypeName(i));
          while (rs.next()) {
            sb.append("\n    row:");
            for (int i = 1; i <= md.getColumnCount(); i++) {
              Object o = rs.getObject(i);
              sb.append(" ").append(o == null ? "null" : o.getClass().getSimpleName() + ":" + o);
            }
          }
          System.out.println(sb);
        } catch (Exception e) {
          System.out.println("  " + q + " ERR " + e.getMessage());
        }
      }
    }
    server.stop();
    System.exit(0);
  }

  @SuppressWarnings("deprecation")
  static String safeId(Node n) {
    try {
      return String.valueOf(n.id());
    } catch (Exception e) {
      return "ERR " + e.getClass().getSimpleName();
    }
  }
}
