import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import org.apache.tinkerpop.gremlin.process.traversal.P;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.structure.T;
import java.util.*;
import java.util.concurrent.Callable;

public class Repro13 {
  static String r(Callable<Object> c) {
    try { Object o = c.call(); if (o instanceof List<?> l) { List<Object> s = new ArrayList<>(l); Collections.sort((List) s); return s.toString(); } return String.valueOf(o); }
    catch (Throwable e) { Throwable x = e; while (x.getCause() != null) x = x.getCause(); return "EXC " + x; }
  }

  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/repro13");
    Database db = (Database) graph.getDatabase();
    for (String ddl : new String[] { "CREATE VERTEX TYPE P", "CREATE PROPERTY P.plain INTEGER", "CREATE PROPERTY P.h INTEGER", "CREATE PROPERTY P.u INTEGER", "CREATE PROPERTY P.l INTEGER",
        "CREATE INDEX ON P (h) NOTUNIQUE_HASH", "CREATE INDEX ON P (u) UNIQUE_HASH", "CREATE INDEX ON P (l) NOTUNIQUE" })
      db.command("sql", ddl).close();
    for (int i = 0; i < 10; i++) graph.addVertex(T.label, "P", "plain", i, "h", i, "u", i, "l", i);
    graph.tx().commit();
    GraphTraversalSource g = graph.traversal();
    System.out.println("Ten P vertices; plain, h, u and l all hold 0..9. plain has no index, h has NOTUNIQUE_HASH, u has UNIQUE_HASH, l has an LSM_TREE index (NOTUNIQUE).");
    String[] props = { "plain", "h", "u", "l" };
    Object[][] preds = { { "eq(7)", P.eq(7) }, { "gt(7)", P.gt(7) }, { "gte(7)", P.gte(7) }, { "lt(2)", P.lt(2) }, { "lte(2)", P.lte(2) } };
    for (Object[] p : preds)
      for (String prop : props)
        System.out.println(String.format("g.V().hasLabel('P').has('%s', %-8s).values('plain')  ->  %s", prop, p[0], r(() -> g.V().hasLabel("P").has(prop, (P) p[1]).values("plain").toList())));
    System.out.println("SQL, the same range on the hash-indexed property:");
    System.out.println("SELECT plain FROM P WHERE h > 7  ->  " + r(() -> { List<Object> l = new ArrayList<>(); try (var rs = db.query("sql", "SELECT plain FROM P WHERE h > 7")) { while (rs.hasNext()) l.add(rs.next().getProperty("plain")); } return l; }));
    graph.close(); System.exit(0);
  }
}
