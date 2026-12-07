import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.server.ArcadeDBServer;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.types.Node;
import org.neo4j.driver.types.Relationship;

import java.util.Map;

// Extra9010: the relationship side of #9010 over Bolt (Relationship.id(), startNodeId(), endNodeId() against id(r), id(a),
// id(b), and the WHERE id(r) = $id round trip), plus the configured bucket bits (run with -Darcadedb.opencypher.idBucketBits=N).
public class Extra9010 {
  @SuppressWarnings("deprecation")
  public static void main(String[] args) throws Exception {
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "repro-password");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    cfg.setValue(GlobalConfiguration.SERVER_PLUGINS, "Bolt:com.arcadedb.bolt.BoltProtocolPlugin");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version") + ", idBucketBits " + GlobalConfiguration.OPENCYPHER_ID_BUCKET_BITS.getValueAsInteger());
    Database db = server.getOrCreateDatabase("repro");
    db.transaction(() -> {
      db.getSchema().createDocumentType("Doc1", 1);
      db.getSchema().createDocumentType("Doc2", 1);
      db.getSchema().createVertexType("A", 1);
      db.getSchema().createVertexType("B", 1);
      db.getSchema().createEdgeType("R", 1);
    });
    db.transaction(() -> db.command("opencypher", "CREATE (a:A {name: 'a'}), (b:B {name: 'b'}), (a)-[:R {k: 1}]->(b), (b)-[:R {k: 2}]->(a)").close());
    try (Driver driver = GraphDatabase.driver("bolt://127.0.0.1:7687", AuthTokens.basic("root", "repro-password"));
        Session s = driver.session(SessionConfig.forDatabase("repro"))) {
      for (Record r : s.run("MATCH (x)-[r]->(y) RETURN r, x, y, id(r) AS rid, id(x) AS xid, id(y) AS yid ORDER BY r.k").list()) {
        Relationship rel = r.get("r").asRelationship();
        Node x = r.get("x").asNode();
        System.out.println("rel k=" + rel.get("k").asInt() + " elementId=" + rel.elementId() + " Relationship.id()=" + rel.id() + " id(r)="
            + r.get("rid").asLong() + " startNodeId()=" + rel.startNodeId() + " id(x)=" + r.get("xid").asLong() + " endNodeId()="
            + rel.endNodeId() + " id(y)=" + r.get("yid").asLong() + " Node.id() of x=" + x.id());
        System.out.println("   MATCH ()-[m]->() WHERE id(m) = Relationship.id() -> "
            + s.run("MATCH ()-[m]->() WHERE id(m) = $id RETURN m.k AS k", Map.of("id", rel.id())).list(z -> z.get("k").asInt())
            + "; MATCH (m) WHERE id(m) = startNodeId() -> "
            + s.run("MATCH (m) WHERE id(m) = $id RETURN m.name AS name", Map.of("id", rel.startNodeId())).list(z -> z.get("name").asString()));
      }
    }
    server.stop();
  }
}
