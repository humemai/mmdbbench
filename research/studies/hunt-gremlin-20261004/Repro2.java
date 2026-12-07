import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.gremlin.io.ArcadeIoRegistry;
import com.arcadedb.server.ArcadeDBServer;
import org.apache.tinkerpop.gremlin.driver.Client;
import org.apache.tinkerpop.gremlin.driver.Cluster;
import org.apache.tinkerpop.gremlin.driver.RequestOptions;
import org.apache.tinkerpop.gremlin.driver.Result;
import org.apache.tinkerpop.gremlin.driver.remote.DriverRemoteConnection;
import org.apache.tinkerpop.gremlin.process.traversal.AnonymousTraversalSource;
import org.apache.tinkerpop.gremlin.structure.io.binary.TypeSerializerRegistry;
import org.apache.tinkerpop.gremlin.util.ser.GraphBinaryMessageSerializerV1;
import java.net.ServerSocket;
import java.util.List;

public class Repro2 {
  public static void main(String[] args) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "repro-password");
    config.setValue("arcadedb.server.plugins", "GremlinServer:com.arcadedb.server.gremlin.GremlinServerPlugin");
    int port; try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
    config.setValue("gremlin.port", port);
    boolean early = System.getProperty("early") != null;
    if (early)
      new com.arcadedb.database.DatabaseFactory(args[0] + "/databases/mydb").create().close();  // control: the database exists when the plugin starts
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    System.out.println(early ? "database 'mydb' existed before the server started" : "no database existed when the server started; 'mydb' is created afterwards");
    Database db = server.getOrCreateDatabase("mydb");
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.transaction(() -> db.newVertex("Person").set("name", "a").save());

    Cluster cluster = Cluster.build().enableSsl(false).addContactPoint("127.0.0.1").port(port).credentials("root", "repro-password")
        .serializer(new GraphBinaryMessageSerializerV1(new TypeSerializerRegistry.Builder().addRegistry(new ArcadeIoRegistry()))).create();
    Client client = cluster.connect();
    String q = "g.V().hasLabel('Person').count()";
    for (String language : new String[] { "gremlin-groovy (the default for a script)", "gremlin-lang" }) {
      try {
        List<Result> r = (language.startsWith("gremlin-lang") ? client.submit(q, RequestOptions.build().language("gremlin-lang").create()) : client.submit(q)).all().get();
        System.out.println("script, " + language + ": " + q + " -> " + r);
      } catch (Exception e) {
        Throwable c = e; while (c.getCause() != null) c = c.getCause();
        System.out.println("script, " + language + ": " + q + " -> " + c.getClass().getSimpleName() + ": " + c.getMessage());
      }
    }
    // the bytecode path, by database name and by the 'g' alias, is documented to work for every database
    for (String alias : new String[] { "mydb", "g" }) {
      try {
        System.out.println("bytecode alias '" + alias + "' -> count = "
            + AnonymousTraversalSource.traversal().withRemote(DriverRemoteConnection.using(cluster, alias)).V().hasLabel("Person").count().next());
      } catch (Exception e) {
        Throwable c = e; while (c.getCause() != null) c = c.getCause();
        System.out.println("bytecode alias '" + alias + "' -> " + c.getClass().getSimpleName() + ": " + c.getMessage());
      }
    }
    // the same script after the Gremlin plugin has seen the database through the bytecode path
    try {
      System.out.println("script again after bytecode use -> " + client.submit("g.V().hasLabel('Person').count()").all().get());
    } catch (Exception e) {
      Throwable c = e; while (c.getCause() != null) c = c.getCause();
      System.out.println("script again after bytecode use -> " + c.getClass().getSimpleName() + ": " + c.getMessage());
    }
    client.close(); cluster.close(); server.stop();
    System.exit(0);
  }
}
