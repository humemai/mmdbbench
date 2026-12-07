import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ArcadeDBServer;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.types.Node;

import java.util.Map;

public class BoltNodeId {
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
        + System.getProperty("java.version"));
    Database db = server.getOrCreateDatabase("repro");
    db.transaction(() -> {
      // two one-bucket document types first, so the two vertex types land in buckets 3 and 6
      db.getSchema().createDocumentType("Doc1", 1);
      db.getSchema().createDocumentType("Doc2", 1);
      db.getSchema().createVertexType("A", 1);
      db.getSchema().createVertexType("B", 1);
    });
    db.transaction(() -> db.command("opencypher", "CREATE (:A {name: 'a'}), (:B {name: 'b'})").close());
    try (ResultSet rs = db.query("opencypher", "MATCH (n) RETURN n.name AS name, id(n) AS id, elementId(n) AS rid ORDER BY name")) {
      rs.stream().forEach(r -> System.out.println("embedded: " + r.toJSON()));
    }
    try (Driver driver = GraphDatabase.driver("bolt://127.0.0.1:7687", AuthTokens.basic("root", "repro-password"));
        Session s = driver.session(SessionConfig.forDatabase("repro"))) {
      for (Record r : s.run("MATCH (n) RETURN n, id(n) AS id ORDER BY n.name").list()) {
        Node n = r.get("n").asNode();
        long structureId = n.id();
        System.out.println("bolt: name=" + n.get("name").asString() + " elementId=" + n.elementId() + " Node.id()=" + structureId + " id(n)="
            + r.get("id").asLong() + " | MATCH (m) WHERE id(m) = Node.id() -> "
            + s.run("MATCH (m) WHERE id(m) = $id RETURN m.name AS name", Map.of("id", structureId)).list(x -> x.get("name").asString()));
      }
    }
    server.stop();
  }
}
