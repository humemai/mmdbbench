import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.query.sql.executor.ResultSet;
import org.apache.tinkerpop.gremlin.structure.T;
import java.util.*;
public class Probe7 {
  static String run(ArcadeGraph g, String q, Object v) {
    try (ResultSet rs = g.gremlin(q).setParameter("v", v).execute()) { List<Object> l = new ArrayList<>(); while (rs.hasNext()) l.add(rs.next().toMap().get("result")); return l.toString(); }
    catch (Exception e) { return "EXC " + e.getMessage(); }
  }
  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph g = ArcadeGraph.open(a[0] + "/probe7");
    g.addVertex(T.label, "person", "name", "a", "val", 1, "d", 0.1d); g.addVertex(T.label, "person", "name", "b", "val", 2, "d", 0.2d); g.addVertex(T.label, "person", "name", "c", "val", "x");
    g.tx().commit();
    String q = "g.V().has('val', within(v)).values('name')";
    Object[] vs = { List.of(1, 2), new ArrayList<>(List.of(1, 2)), new Integer[] { 1, 2 }, new int[] { 1, 2 }, new long[] { 1, 2 }, List.of(1L, 2L), List.of(1.0, 2.0), List.of(1, "x"), List.of("x"), Set.of(1, 2) };
    for (Object v : vs) System.out.println(String.format("%-28s -> %s", v.getClass().getSimpleName() + " " + (v.getClass().isArray() ? "" : v), run(g, q, v)));
    g.close(); System.exit(0);
  }
}
