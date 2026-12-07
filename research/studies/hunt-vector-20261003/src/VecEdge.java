import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import com.arcadedb.utility.Pair;
import java.util.*;

/** Edge cases of LSM_VECTOR search, each printed with what the three APIs answered. java VecEdge <dbDir> */
public class VecEdge {
  static Database db;
  static int DIM = 4;

  public static void main(String[] args) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber()
        + " java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    for (String sim : List.of("COSINE", "EUCLIDEAN", "DOT_PRODUCT")) {
      final String t = "T" + sim.charAt(0);
      db.command("sql", "CREATE VERTEX TYPE " + t + " BUCKETS 1");
      db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
      db.command("sql", "CREATE PROPERTY " + t + ".emb ARRAY_OF_FLOATS");
      db.command("sql", "CREATE INDEX ON " + t + " (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"" + sim + "\" }");
      final float[] q = { 1, 0.5f, -0.25f, 0.1f };
      show(sim + " empty index", t, q, 10);
      // five records
      db.begin();
      for (int i = 0; i < 5; i++)
        db.newVertex(t).set("id", i, "emb", new float[] { i + 1, 1, 0, 0 }).save();
      db.commit();
      show(sim + " 5 records k=10", t, q, 10);
      show(sim + " k=0", t, q, 0);
      show(sim + " k=-1", t, q, -1);
      show(sim + " zero query", t, new float[DIM], 3);
      show(sim + " NaN query", t, new float[] { Float.NaN, 0, 0, 0 }, 3);
      show(sim + " Inf query", t, new float[] { Float.POSITIVE_INFINITY, 0, 0, 0 }, 3);
      show(sim + " wrong-dim query", t, new float[] { 1, 2, 3 }, 3);
      tryInsert(sim + " insert zero vector", t, 100, new float[DIM]);
      show(sim + " after zero vector", t, q, 10);
      tryInsert(sim + " insert NaN vector", t, 101, new float[] { Float.NaN, 1, 0, 0 });
      show(sim + " after NaN vector", t, q, 10);
      tryInsert(sim + " insert Inf vector", t, 102, new float[] { Float.POSITIVE_INFINITY, 1, 0, 0 });
      show(sim + " after Inf vector", t, q, 10);
      tryInsert(sim + " insert 3-dim vector", t, 103, new float[] { 1, 2, 3 });
      tryInsert(sim + " insert 5-dim vector", t, 104, new float[] { 1, 2, 3, 4, 5 });
      show(sim + " after wrong-dim inserts", t, q, 10);
      tryInsert(sim + " insert double[]", t, 105, new double[] { 0.5, 0.5, 0.5, 0.5 });
      tryInsert(sim + " insert List<Double>", t, 106, List.of(0.25, 0.5, 0.5, 0.5));
      show(sim + " after double inserts", t, q, 10);
      // delete everything
      db.begin();
      db.command("sql", "DELETE FROM " + t);
      db.commit();
      show(sim + " after deleting all", t, q, 10);
    }
    db.close();
  }

  static void tryInsert(String label, String t, int id, Object v) {
    try {
      db.begin();
      db.newVertex(t).set("id", id, "emb", v).save();
      db.commit();
      System.out.println("RESULT " + label + ": accepted");
    } catch (Throwable e) {
      if (db.isTransactionActive())
        db.rollback();
      System.out.println("RESULT " + label + ": rejected " + e.getClass().getSimpleName() + ": " + first(e.getMessage()));
    }
  }

  static String first(String s) {
    if (s == null)
      return "null";
    s = s.replace('\n', ' ');
    return s.length() > 160 ? s.substring(0, 160) + "..." : s;
  }

  static void show(String label, String t, float[] q, int k) {
    final StringBuilder sb = new StringBuilder("RESULT " + label + "\n");
    // java
    try {
      final TypeIndex ti = db.getSchema().getType(t).getPolymorphicIndexByProperties("emb");
      final List<Pair<RID, Float>> res = ((LSMVectorIndex) ti.getIndexesOnBuckets()[0]).findNeighborsFromVector(q, k, -1, null);
      sb.append("    java   ").append(fmt(res)).append("\n");
    } catch (Throwable e) {
      sb.append("    java   threw ").append(e.getClass().getSimpleName()).append(": ").append(first(e.getMessage())).append(cause(e)).append("\n");
    }
    try (ResultSet rs = db.query("sql", "SELECT id, distance FROM (SELECT expand(vectorNeighbors('" + t + "[emb]', ?, ?)))", q, k)) {
      final List<String> l = new ArrayList<>();
      while (rs.hasNext()) {
        final Result r = rs.next();
        l.add(r.getProperty("id") + "@" + r.getProperty("distance"));
      }
      sb.append("    sql    ").append(l).append("\n");
    } catch (Throwable e) {
      sb.append("    sql    threw ").append(e.getClass().getSimpleName()).append(": ").append(first(e.getMessage())).append(cause(e)).append("\n");
    }
    try (ResultSet rs = db.query("opencypher", "CALL db.index.vector.queryNodes('" + t + "[emb]', $k, $v) YIELD node, score RETURN node.id AS id, score",
        Map.of("k", k, "v", q))) {
      final List<String> l = new ArrayList<>();
      while (rs.hasNext()) {
        final Result r = rs.next();
        l.add(r.getProperty("id") + "@" + r.getProperty("score"));
      }
      sb.append("    cypher ").append(l).append(" (score)");
    } catch (Throwable e) {
      sb.append("    cypher threw ").append(e.getClass().getSimpleName()).append(": ").append(first(e.getMessage())).append(cause(e));
    }
    System.out.println(sb);
  }

  static String cause(Throwable e) {
    Throwable c = e.getCause();
    String s = "";
    while (c != null) {
      s = " <- " + c.getClass().getSimpleName() + ": " + first(c.getMessage());
      c = c.getCause();
    }
    return s;
  }

  static String fmt(List<Pair<RID, Float>> res) {
    final List<String> l = new ArrayList<>();
    for (Pair<RID, Float> p : res) {
      Object id = null;
      try {
        id = p.getFirst().asVertex().get("id");
      } catch (Throwable e) {
        id = "?" + p.getFirst();
      }
      l.add(id + "@" + p.getSecond());
    }
    return l.toString();
  }
}
