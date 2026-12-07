import com.arcadedb.ContextConfiguration;
import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.gremlin.io.ArcadeIoRegistry;
import com.arcadedb.server.ArcadeDBServer;
import org.apache.tinkerpop.gremlin.driver.*;
import org.apache.tinkerpop.gremlin.jsr223.GremlinLangScriptEngine;
import org.apache.tinkerpop.gremlin.process.traversal.Traversal;
import org.apache.tinkerpop.gremlin.process.traversal.Path;
import org.apache.tinkerpop.gremlin.structure.*;
import org.apache.tinkerpop.gremlin.structure.io.binary.TypeSerializerRegistry;
import org.apache.tinkerpop.gremlin.util.ser.*;
import javax.script.SimpleBindings;
import java.io.*;
import java.net.ServerSocket;
import java.nio.file.*;
import java.util.*;

public class ServerProbe {
  static String norm(Object o) {
    if (o == null) return "null";
    if (o instanceof Vertex v) return "v[" + v.label() + "," + v.id() + "]";
    if (o instanceof Edge e) return "e[" + e.label() + "," + e.id() + "]";
    if (o instanceof VertexProperty<?> vp) return "vp[" + vp.key() + "=" + norm(vp.value()) + "]";
    if (o instanceof Property<?> pr) return "p[" + pr.key() + "=" + norm(pr.value()) + "]";
    if (o instanceof Path pa) { StringBuilder sb = new StringBuilder("path("); for (Object x : pa.objects()) sb.append(norm(x)).append(','); return sb + ")"; }
    if (o instanceof Map<?, ?> m) { List<String> es = new ArrayList<>(); for (Map.Entry<?, ?> e : m.entrySet()) es.add(norm(e.getKey()) + "=" + norm(e.getValue())); Collections.sort(es); return "{" + String.join(", ", es) + "}"; }
    if (o instanceof Collection<?> c) { List<String> es = new ArrayList<>(); for (Object x : c) es.add(norm(x)); if (o instanceof Set) Collections.sort(es); return (o instanceof Set ? "set" : "list") + es; }
    if (o instanceof String s) return "'" + s + "'";
    return o.getClass().getSimpleName() + ":" + o;
  }

  public static void main(String[] args) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "repro-password");
    config.setValue("arcadedb.server.plugins", "GremlinServer:com.arcadedb.server.gremlin.GremlinServerPlugin");
    int port; try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
    config.setValue("gremlin.port", port);
    boolean late = System.getProperty("late") != null;
    if (!late) new com.arcadedb.database.DatabaseFactory(args[0] + "/databases/graph").create().close();
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    Database db = server.getOrCreateDatabase("graph");
    ArcadeGraph local = ArcadeGraph.openShared(db);
    Diff2.build(local);

    String ser = args.length > 2 ? args[2] : "binary";
    var ms = new GraphBinaryMessageSerializerV1(new TypeSerializerRegistry.Builder().addRegistry(new ArcadeIoRegistry()));
    Cluster cluster = Cluster.build().enableSsl(false).addContactPoint("127.0.0.1").port(port).credentials("root", "repro-password").serializer(ms).create();
    Client client = cluster.connect();
    GremlinLangScriptEngine eng = new GremlinLangScriptEngine();
    int same = 0, diff = 0;
    for (String line : Files.readAllLines(Paths.get(args[1]))) {
      line = line.trim();
      if (line.isEmpty() || line.startsWith("#")) continue;
      if (line.startsWith("sql:")) { try { db.command("sql", line.substring(4)); } catch (Throwable t) { System.out.println("SQL FAILED: " + line + " -> " + t.getMessage()); } continue; }
      String ra, rr;
      try {
        SimpleBindings b = new SimpleBindings(); b.put("g", local.traversal());
        Object r = eng.eval(line, b);
        List<Object> l = r instanceof Traversal<?, ?> t ? new ArrayList<>(((Traversal<?, ?>) t).toList()) : List.of(r);
        if (db.isTransactionActive()) db.commit();
        List<String> x = new ArrayList<>(); for (Object o : l) x.add(norm(o)); Collections.sort(x); ra = x.toString();
      } catch (Throwable t) { Throwable c = t; while (c.getCause() != null) c = c.getCause(); ra = "EXC " + c.getClass().getSimpleName() + ": " + c.getMessage(); if (db.isTransactionActive()) db.rollback(); }
      try {
        List<Result> rs = client.submit(line, RequestOptions.build().language("gremlin-lang").create()).all().get();
        List<String> x = new ArrayList<>(); for (Result o : rs) x.add(norm(o.getObject())); Collections.sort(x); rr = x.toString();
      } catch (Throwable t) { Throwable c = t; while (c.getCause() != null) c = c.getCause(); rr = "EXC " + c.getClass().getSimpleName() + ": " + c.getMessage(); if (System.getProperty("tr") != null) t.printStackTrace(System.out); }
      if (ra.equals(rr)) same++; else { diff++; System.out.println("DIFF " + line + "\n   EMBEDDED: " + ra + "\n   SERVER  : " + rr); }
    }
    System.out.println("SUMMARY same=" + same + " diff=" + diff);
    client.close(); cluster.close(); local.close(); server.stop();
    System.exit(0);
  }
}
