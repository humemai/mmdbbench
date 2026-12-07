import com.arcadedb.database.Database;
import com.arcadedb.database.RID;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

public class Repro9 {
  static List<RID> sql(Database db, float[] q, int k) {
    List<RID> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "select vectorNeighbors('Doc[emb]', ?, ?) as neighbors", q, k)) {
      while (rs.hasNext()) for (Map<String, Object> n : rs.next().<List<Map<String, Object>>>getProperty("neighbors")) out.add(((com.arcadedb.database.Document) n.get("record")).getIdentity());
    }
    return out;
  }
  static List<RID> gremlin(Database db, float[] q, int k) {
    List<RID> out = new ArrayList<>();
    try (ResultSet rs = db.query("gremlin", "g.call('arcadedb#vectorNeighbors', params)", "params", Map.of("indexName", "Doc[emb]", "vector", q, "limit", k))) {
      while (rs.hasNext()) for (Map<String, Object> n : rs.next().<List<Map<String, Object>>>getProperty("result")) out.add(((com.arcadedb.gremlin.ArcadeVertex) n.get("record")).getIdentity());
    }
    return out;
  }

  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    int buckets = Integer.parseInt(System.getProperty("buckets", "4"));
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/repro9");
    Database db = (Database) graph.getDatabase();
    db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS " + buckets).close();
    db.command("sql", "CREATE PROPERTY Doc.emb LIST OF FLOAT").close();
    db.command("sql", "CREATE PROPERTY Doc.id INTEGER").close();
    db.command("sql", "CREATE INDEX ON Doc (emb) LSM_VECTOR METADATA {\"dimensions\": 8, \"similarity\": \"EUCLIDEAN\"}").close();
    Random rnd = new Random(42);
    float[][] vecs = new float[400][8];
    db.transaction(() -> {
      for (int i = 0; i < vecs.length; i++) {
        for (int d = 0; d < 8; d++) vecs[i][d] = rnd.nextFloat();
        List<Float> l = new ArrayList<>(); for (float f : vecs[i]) l.add(f);
        db.newVertex("Doc").set("id", i).set("emb", l).save();
      }
    });
    System.out.println("Doc has " + buckets + " bucket(s), " + vecs.length + " vectors, k = 10");
    int k = 10, sqlWins = 0, gremlinMissing = 0, queries = 20;
    double sqlRecall = 0, gremlinRecall = 0;
    for (int qi = 0; qi < queries; qi++) {
      float[] q = vecs[qi * 7];
      // exact answer by brute force
      Integer[] order = new Integer[vecs.length]; for (int i = 0; i < order.length; i++) order[i] = i;
      final float[] qq = q; Arrays.sort(order, Comparator.comparingDouble(i -> { double s = 0; for (int d = 0; d < 8; d++) { double x = vecs[i][d] - qq[d]; s += x * x; } return s; }));
      Set<Integer> exact = new HashSet<>(Arrays.asList(order).subList(0, k));
      Map<RID, Integer> ridToId = new HashMap<>();
      try (ResultSet rs = db.query("sql", "select @rid as r, id from Doc")) { while (rs.hasNext()) { Result r = rs.next(); ridToId.put(r.getProperty("r"), r.getProperty("id")); } }
      List<RID> s = sql(db, q, k), g = gremlin(db, q, k);
      long sHit = s.stream().filter(r -> exact.contains(ridToId.get(r))).count(), gHit = g.stream().filter(r -> exact.contains(ridToId.get(r))).count();
      sqlRecall += sHit / (double) k; gremlinRecall += gHit / (double) k;
      if (qi < 3) System.out.println("query " + qi + ": SQL returned " + s.size() + " neighbours (" + sHit + " exact), Gremlin returned " + g.size() + " (" + gHit + " exact)");
    }
    System.out.println(String.format("mean recall@10 over %d queries: SQL vectorNeighbors %.2f, Gremlin arcadedb#vectorNeighbors %.2f", queries, sqlRecall / queries, gremlinRecall / queries));
    graph.close(); System.exit(0);
  }
}
