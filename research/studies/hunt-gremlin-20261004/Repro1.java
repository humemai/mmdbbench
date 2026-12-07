import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import org.apache.tinkerpop.gremlin.process.traversal.P;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.GraphTraversalSource;
import org.apache.tinkerpop.gremlin.process.traversal.dsl.graph.__;
import org.apache.tinkerpop.gremlin.structure.T;
import java.util.*;

public class Repro1 {
  static final int[] VALUES = { -1, 0, 1, 28, 29, 30 };

  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/repro1");
    Database db = (Database) graph.getDatabase();
    // the same six vertices in a type with an index and in a type without one, for each integral property type
    for (String t : new String[] { "INTEGER", "LONG", "SHORT" })
      for (boolean indexed : new boolean[] { false, true }) {
        String type = "V_" + t + (indexed ? "_idx" : "_scan");
        db.command("sql", "CREATE VERTEX TYPE " + type).close();
        db.command("sql", "CREATE PROPERTY " + type + ".x " + t).close();
        if (indexed)
          db.command("sql", "CREATE INDEX ON " + type + " (x) NOTUNIQUE").close();
        for (int v : VALUES)
          graph.addVertex(T.label, type, "x", t.equals("LONG") ? (Object) (long) v : t.equals("SHORT") ? (Object) (short) v : (Object) v);
      }
    graph.tx().commit();

    GraphTraversalSource g = graph.traversal();
    Object[][] preds = {
        { "lt(29.5)", P.lt(29.5) }, { "lte(29.5)", P.lte(29.5) }, { "gt(28.5)", P.gt(28.5) }, { "gte(28.5)", P.gte(28.5) },
        { "lt(0.5)", P.lt(0.5) }, { "gt(-0.5)", P.gt(-0.5) }, { "lt(-0.5)", P.lt(-0.5) }, { "gt(0.5)", P.gt(0.5) },
        { "eq(29.5)", P.eq(29.5) }, { "lt(29.5f)", P.lt(29.5f) }, { "gt(-0.5f)", P.gt(-0.5f) } };
    System.out.println("type | predicate | scan result | index result");
    int wrong = 0;
    for (String t : new String[] { "INTEGER", "LONG", "SHORT" })
      for (Object[] p : preds) {
        List<Object> scan = new ArrayList<>(g.V().hasLabel("V_" + t + "_scan").has("x", (P) p[1]).values("x").toList());
        List<Object> idx = new ArrayList<>(g.V().hasLabel("V_" + t + "_idx").has("x", (P) p[1]).values("x").toList());
        List<String> s = new ArrayList<>(), i = new ArrayList<>();
        for (Object o : scan) s.add(String.valueOf(o)); for (Object o : idx) i.add(String.valueOf(o));
        Collections.sort(s); Collections.sort(i);
        boolean ok = s.equals(i);
        if (!ok) wrong++;
        System.out.println(t + " | has('x', " + p[0] + ") | " + s + " | " + i + (ok ? "" : "   <== MISMATCH"));
      }
    // the same predicate in SQL on the indexed type, for reference
    System.out.println("SQL on indexed INTEGER type, x < 29.5:");
    try (ResultSet rs = db.query("sql", "SELECT x FROM V_INTEGER_idx WHERE x < 29.5 ORDER BY x")) {
      List<Object> l = new ArrayList<>(); while (rs.hasNext()) l.add(rs.next().getProperty("x")); System.out.println("  " + l);
    }
    System.out.println("SQL on the type without index, x < 29.5:");
    try (ResultSet rs = db.query("sql", "SELECT x FROM V_INTEGER_scan WHERE x < 29.5 ORDER BY x")) {
      List<Object> l = new ArrayList<>(); while (rs.hasNext()) l.add(rs.next().getProperty("x")); System.out.println("  " + l);
    }
    System.out.println("Gremlin has('x', lt(29.5)) on the indexed INTEGER type, hasLabel only:");
    System.out.println("  " + g.V().hasLabel("V_INTEGER_idx").has("x", P.lt(29.5)).values("x").toList());
    System.out.println("MISMATCHES=" + wrong);
    graph.close();
    System.exit(0);
  }
}
