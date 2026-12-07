import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.gremlin.io.ArcadeIoRegistry;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ArcadeDBServer;
import org.apache.tinkerpop.gremlin.driver.Client;
import org.apache.tinkerpop.gremlin.driver.Cluster;
import org.apache.tinkerpop.gremlin.driver.remote.DriverRemoteConnection;
import org.apache.tinkerpop.gremlin.process.traversal.AnonymousTraversalSource;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.structure.T;
import org.apache.tinkerpop.gremlin.structure.Vertex;
import org.apache.tinkerpop.gremlin.structure.io.binary.TypeSerializerRegistry;
import org.apache.tinkerpop.gremlin.util.ser.GraphBinaryMessageSerializerV1;
import java.net.ServerSocket;

public class Repro3b {
  static final String Q = "g.V().has('name','a').out().drop()";
  static String err(Throwable e) { Throwable c = e; while (c.getCause() != null) c = c.getCause(); return c.getClass().getSimpleName() + ": " + c.getMessage(); }

  public static void main(String[] args) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    new com.arcadedb.database.DatabaseFactory(args[0] + "/databases/graph").create().close();   // the default database exists at start
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "repro-password");
    config.setValue("arcadedb.server.plugins", "GremlinServer:com.arcadedb.server.gremlin.GremlinServerPlugin");
    int port; try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
    config.setValue("gremlin.port", port);
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    Database db = server.getDatabase("graph");
    ArcadeGraph graph = ArcadeGraph.openShared(db);
    Vertex a = graph.addVertex(T.label, "N", "name", "a"), b = graph.addVertex(T.label, "N", "name", "b"), c = graph.addVertex(T.label, "N", "name", "c"),
        d = graph.addVertex(T.label, "N", "name", "d");
    a.addEdge("E", b); a.addEdge("E", b); a.addEdge("E", c); b.addEdge("E", d); c.addEdge("E", d);
    graph.tx().commit();
    System.out.println("before: " + state(db));

    Cluster cluster = Cluster.build().enableSsl(false).addContactPoint("127.0.0.1").port(port).credentials("root", "repro-password")
        .serializer(new GraphBinaryMessageSerializerV1(new TypeSerializerRegistry.Builder().addRegistry(new ArcadeIoRegistry()))).create();
    Client client = cluster.connect();
    // 1. a script request, in a single request
    try {
      System.out.println("script   " + Q + " -> " + client.submit(Q).all().get());
    } catch (Exception e) { System.out.println("script   " + Q + " -> " + err(e)); }
    System.out.println("after the failed script request: " + state(db));

    // 2. the same traversal through the bytecode path
    GraphTraversalSource g = AnonymousTraversalSource.traversal().withRemote(DriverRemoteConnection.using(cluster, "graph"));
    try {
      g.V().has("name","a").out().drop().iterate();
      System.out.println("bytecode drop -> ok");
    } catch (Exception e) { System.out.println("bytecode " + Q + " -> " + err(e)); }
    System.out.println("after the failed bytecode request: " + state(db));

    // 3. the embedded Gremlin entry point of ArcadeDB (graph.gremlin(...).execute(), the one the HTTP command endpoint uses)
    try (ResultSet rs = graph.gremlin(Q).execute()) {
      while (rs.hasNext()) rs.next();
      System.out.println("graph.gremlin(...).execute() -> ok");
    } catch (Exception e) { System.out.println("graph.gremlin(...).execute() -> " + err(e)); }
    System.out.println("after the failed graph.gremlin().execute(): " + state(db) + "   (transaction still open on this thread: " + db.isTransactionActive() + ")");
    final String[] other = new String[1];
    Thread t = new Thread(() -> other[0] = state(db)); t.start(); t.join();
    System.out.println("what another thread sees (committed data only): " + other[0]);
    client.close(); cluster.close(); server.stop();
    System.exit(0);
  }

  static String state(Database db) {
    StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.query("sql", "SELECT name FROM N ORDER BY name")) { while (rs.hasNext()) sb.append(rs.next().<String>getProperty("name")).append(' '); }
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM E")) { sb.append("| edges=").append(rs.next().<Object>getProperty("c")); }
    return sb.toString();
  }
}
