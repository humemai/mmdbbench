import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.query.sql.executor.ResultSet;
import org.apache.tinkerpop.gremlin.structure.T;
import org.apache.tinkerpop.gremlin.tinkergraph.structure.TinkerGraph;
import java.math.BigInteger;

public class Repro6 {
  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    BigInteger[] values = { new BigInteger("1"), new BigInteger("9007199254740993"), new BigInteger("9223372036854775807"), new BigInteger("9223372036854775808"),
        new BigInteger("12345678901234567890"), new BigInteger("-9223372036854775809") };
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/repro6");
    Database db = (Database) graph.getDatabase();
    TinkerGraph tg = TinkerGraph.open();
    // one vertex per type, so that no earlier record decides anything for the next one
    for (int i = 0; i < values.length; i++) {
      graph.addVertex(T.label, "Num" + i, "big", values[i]);
      tg.addVertex(T.label, "Num" + i, "big", values[i]);
    }
    graph.tx().commit();
    System.out.println("BigInteger written | TinkerGraph reads back | ArcadeDB reads back through Gremlin | SQL big.type()");
    for (int i = 0; i < values.length; i++) {
      Object t = tg.traversal().V().hasLabel("Num" + i).values("big").next();
      Object g = graph.traversal().V().hasLabel("Num" + i).values("big").next();
      String sqlType;
      try (ResultSet rs = db.query("sql", "SELECT big.type() AS t FROM Num" + i)) { sqlType = String.valueOf(rs.next().<Object>getProperty("t")); }
      String exact = g instanceof Double d ? ", exactly " + new java.math.BigDecimal(d).toBigInteger() : "";
      System.out.println(values[i] + " | " + t + " (" + t.getClass().getSimpleName() + ") | " + g + " (" + g.getClass().getSimpleName() + exact + ") | " + sqlType
          + (t.equals(g) ? "" : "   <== CHANGED"));
    }
    // the same value through the Document API, with no Gremlin involved
    db.getSchema().createVertexType("Plain");
    db.transaction(() -> db.newVertex("Plain").set("big", new BigInteger("12345678901234567890")).save());
    try (ResultSet rs = db.query("sql", "SELECT big, big.type() AS t FROM Plain")) {
      var r = rs.next();
      Object v = r.getProperty("big");
      System.out.println("Document API set('big', BigInteger 12345678901234567890) reads back as " + v + " (" + v.getClass().getSimpleName() + "), SQL big.type() = " + r.getProperty("t"));
    }
    graph.close(); System.exit(0);
  }
}
