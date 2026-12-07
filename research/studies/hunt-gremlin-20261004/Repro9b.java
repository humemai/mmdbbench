import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;
public class Repro9b {
  static String g(Database db, Map<String, Object> params) {
    try (ResultSet rs = db.query("gremlin", "g.call('arcadedb#vectorNeighbors', params)", "params", params)) {
      int n = 0; while (rs.hasNext()) { var r = rs.next(); List<?> l = r.getProperty("result"); n += l.size(); } return "rows with " + n + " neighbours";
    } catch (Throwable e) { Throwable c = e; while (c.getCause() != null) c = c.getCause(); return "EXC " + c.getClass().getSimpleName() + ": " + c.getMessage(); }
  }
  static String s(Database db, Object vec, Object k) {
    try (ResultSet rs = db.query("sql", "select vectorNeighbors('Doc[emb]', ?, ?) as neighbors", vec, k)) { var r = rs.next(); List<?> l = r.getProperty("neighbors"); return l.size() + " neighbours"; }
    catch (Throwable e) { Throwable c = e; while (c.getCause() != null) c = c.getCause(); return "EXC " + c.getClass().getSimpleName() + ": " + c.getMessage(); }
  }
  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/probe8");
    Database db = (Database) graph.getDatabase();
    db.command("sql", "CREATE VERTEX TYPE Doc").close();
    db.command("sql", "CREATE PROPERTY Doc.emb LIST OF FLOAT").close();
    db.command("sql", "CREATE INDEX ON Doc (emb) LSM_VECTOR METADATA {\"dimensions\": 4, \"similarity\": \"EUCLIDEAN\"}").close();
    Random rnd = new Random(1);
    db.transaction(() -> { for (int i = 0; i < 50; i++) { List<Float> l = new ArrayList<>(); for (int d = 0; d < 4; d++) l.add(rnd.nextFloat()); db.newVertex("Doc").set("emb", l).save(); } });
    float[] f = { .1f, .2f, .3f, .4f }; double[] dd = { .1, .2, .3, .4 };
    System.out.println("vector float[]        : gremlin " + g(db, Map.of("indexName", "Doc[emb]", "vector", f, "limit", 5)) + " | sql " + s(db, f, 5));
    System.out.println("vector List<Float>    : gremlin " + g(db, Map.of("indexName", "Doc[emb]", "vector", List.of(.1f, .2f, .3f, .4f), "limit", 5)) + " | sql " + s(db, List.of(.1f, .2f, .3f, .4f), 5));
    System.out.println("vector List<Double>   : gremlin " + g(db, Map.of("indexName", "Doc[emb]", "vector", List.of(.1, .2, .3, .4), "limit", 5)) + " | sql " + s(db, List.of(.1, .2, .3, .4), 5));
    System.out.println("vector double[]       : gremlin " + g(db, Map.of("indexName", "Doc[emb]", "vector", dd, "limit", 5)) + " | sql " + s(db, dd, 5));
    System.out.println("limit as Long         : gremlin " + g(db, Map.of("indexName", "Doc[emb]", "vector", f, "limit", 5L)) + " | sql " + s(db, f, 5L));
    System.out.println("limit absent          : gremlin " + g(db, Map.of("indexName", "Doc[emb]", "vector", f)));
    System.out.println("limit 0               : gremlin " + g(db, Map.of("indexName", "Doc[emb]", "vector", f, "limit", 0)) + " | sql " + s(db, f, 0));
    System.out.println("limit 1000 (> 50 rows): gremlin " + g(db, Map.of("indexName", "Doc[emb]", "vector", f, "limit", 1000)) + " | sql " + s(db, f, 1000));
    System.out.println("wrong dimension (3)   : gremlin " + g(db, Map.of("indexName", "Doc[emb]", "vector", new float[] { .1f, .2f, .3f }, "limit", 5)) + " | sql " + s(db, new float[] { .1f, .2f, .3f }, 5));
    System.out.println("unknown index         : gremlin " + g(db, Map.of("indexName", "Doc[nope]", "vector", f, "limit", 5)));
    System.out.println("index name by type    : gremlin " + g(db, Map.of("indexName", "Doc", "vector", f, "limit", 5)));
    graph.close(); System.exit(0);
  }
}
