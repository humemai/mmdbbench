import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.gremlin.io.ArcadeIoRegistry;
import com.arcadedb.server.ArcadeDBServer;
import org.apache.tinkerpop.gremlin.driver.Client;
import org.apache.tinkerpop.gremlin.driver.Cluster;
import org.apache.tinkerpop.gremlin.structure.T;
import org.apache.tinkerpop.gremlin.structure.Vertex;
import org.apache.tinkerpop.gremlin.structure.io.binary.TypeSerializerRegistry;
import org.apache.tinkerpop.gremlin.util.ser.GraphBinaryMessageSerializerV1;
import java.lang.management.*;
import java.net.ServerSocket;
import java.util.*;

public class Repro12 {
  static String err(Throwable e) { Throwable c = e; while (c.getCause() != null) c = c.getCause(); return c.getClass().getSimpleName() + ": " + String.valueOf(c.getMessage()).split("\n")[0]; }

  public static void main(String[] args) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    new com.arcadedb.database.DatabaseFactory(args[0] + "/databases/graph").create().close();
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "repro-password");
    config.setValue("arcadedb.server.plugins", "GremlinServer:com.arcadedb.server.gremlin.GremlinServerPlugin");
    int port; try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
    config.setValue("gremlin.port", port);
    config.setValue("gremlin.evaluationTimeout", 3000);
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    Database db = server.getDatabase("graph");
    ArcadeGraph graph = ArcadeGraph.openShared(db);
    int n = 40;
    Vertex[] vs = new Vertex[n];
    for (int i = 0; i < n; i++) vs[i] = graph.addVertex(T.label, "N", "i", i);
    for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) if (i != j) vs[i].addEdge("E", vs[j]);
    graph.tx().commit();
    Cluster cluster = Cluster.build().enableSsl(false).addContactPoint("127.0.0.1").port(port).credentials("root", "repro-password")
        .serializer(new GraphBinaryMessageSerializerV1(new TypeSerializerRegistry.Builder().addRegistry(new ArcadeIoRegistry()))).create();
    Client client = cluster.connect();
    ThreadMXBean mx = ManagementFactory.getThreadMXBean();
    long t0 = System.currentTimeMillis();
    try { System.out.println("result: " + client.submit("g.V().repeat(both()).times(8).path().count()").all().get()); }
    catch (Exception e) { System.out.println("request failed after " + (System.currentTimeMillis() - t0) + " ms: " + err(e)); }
    // is any Gremlin worker thread still burning CPU after the timeout answer?
    Map<Long, Long> before = new HashMap<>();
    for (long id : mx.getAllThreadIds()) { ThreadInfo ti = mx.getThreadInfo(id); if (ti != null && ti.getThreadName().startsWith("arcadedb-gremlin-exec")) before.put(id, mx.getThreadCpuTime(id)); }
    Thread.sleep(5000);
    for (Map.Entry<Long, Long> e : before.entrySet()) {
      long now = mx.getThreadCpuTime(e.getKey());
      ThreadInfo ti = mx.getThreadInfo(e.getKey());
      System.out.println(ti.getThreadName() + ": CPU time used in the 5 s after the timeout answer: " + (now - e.getValue()) / 1_000_000 + " ms, state " + ti.getThreadState());
    }
    // can the server still answer a trivial query?
    t0 = System.currentTimeMillis();
    try { System.out.println("trivial query: " + client.submit("g.V().count()").all().get() + " in " + (System.currentTimeMillis() - t0) + " ms"); }
    catch (Exception e) { System.out.println("trivial query failed: " + err(e)); }
    client.close(); cluster.close(); server.stop();
    System.exit(0);
  }
}
