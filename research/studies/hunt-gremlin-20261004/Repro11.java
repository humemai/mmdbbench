import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.gremlin.io.ArcadeIoRegistry;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ArcadeDBServer;
import org.apache.tinkerpop.gremlin.driver.Cluster;
import org.apache.tinkerpop.gremlin.driver.remote.DriverRemoteConnection;
import org.apache.tinkerpop.gremlin.process.traversal.AnonymousTraversalSource;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.structure.Transaction;
import org.apache.tinkerpop.gremlin.structure.io.binary.TypeSerializerRegistry;
import org.apache.tinkerpop.gremlin.util.ser.GraphBinaryMessageSerializerV1;
import java.net.ServerSocket;

public class Repro11 {
  static String err(Throwable e) { Throwable c = e; while (c.getCause() != null) c = c.getCause(); return c.getClass().getSimpleName() + ": " + c.getMessage(); }
  static long persons(Database db) { try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM person")) { return rs.next().<Long>getProperty("c"); } }

  public static void main(String[] args) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    new com.arcadedb.database.DatabaseFactory(args[0] + "/databases/graph").create().close();
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "repro-password");
    config.setValue("arcadedb.server.plugins", "GremlinServer:com.arcadedb.server.gremlin.GremlinServerPlugin");
    int port; try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
    config.setValue("gremlin.port", port);
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    Database db = server.getDatabase("graph");
    db.command("sql", "CREATE VERTEX TYPE person").close();
    Cluster cluster = Cluster.build().enableSsl(false).addContactPoint("127.0.0.1").port(port).credentials("root", "repro-password")
        .serializer(new GraphBinaryMessageSerializerV1(new TypeSerializerRegistry.Builder().addRegistry(new ArcadeIoRegistry()))).create();
    GraphTraversalSource g = AnonymousTraversalSource.traversal().withRemote(DriverRemoteConnection.using(cluster, "graph"));
    System.out.println("persons at start: " + persons(db));
    // the documented pattern, with a rollback
    try {
      Transaction tx = g.tx();
      GraphTraversalSource gtx = tx.begin();
      gtx.addV("person").property("name", "rolled-back").iterate();
      System.out.println("inside the transaction, gtx sees " + gtx.V().hasLabel("person").count().next() + " person(s)");
      tx.rollback();
      System.out.println("after tx.rollback(): persons = " + persons(db));
    } catch (Exception e) { System.out.println("rollback case -> " + err(e)); }
    // the documented pattern, with a commit
    try {
      Transaction tx = g.tx();
      GraphTraversalSource gtx = tx.begin();
      gtx.addV("person").property("name", "committed").iterate();
      tx.commit();
      System.out.println("after tx.commit(): persons = " + persons(db));
    } catch (Exception e) { System.out.println("commit case -> " + err(e)); }
    // writes outside a transaction
    try {
      g.addV("person").property("name", "auto").iterate();
      System.out.println("after g.addV(...).iterate() with no transaction: persons = " + persons(db));
    } catch (Exception e) { System.out.println("auto-commit case -> " + err(e)); }
    cluster.close(); server.stop();
    System.exit(0);
  }
}
