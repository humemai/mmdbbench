import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;

/**
 * LSQB q4 and q7 shapes (a tagged message with a creator, likers and replies) on a small synthetic
 * social graph. Prints the count and the median latency of each query, with and without a Graph
 * Analytical View. Args: dbPath messages iterations
 */
public class LsqbQ4Q7 {
  static final String Q4 = "MATCH (:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person), "
      + "(message)<-[:LIKES]-(liker:Person), (message)<-[:REPLY_OF]-(comment:Message) RETURN count(*) AS n";
  static final String Q7 = "MATCH (:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person) "
      + "OPTIONAL MATCH (message)<-[:LIKES]-(liker:Person) "
      + "OPTIONAL MATCH (message)<-[:REPLY_OF]-(comment:Message) RETURN count(*) AS n";
  // the same question with the three branches written as one chain, for contrast
  static final String Q4_ONE_PATTERN = "MATCH (message:Message)-[:HAS_CREATOR]->(creator:Person) "
      + "MATCH (:Tag)<-[:HAS_TAG]-(message) MATCH (message)<-[:LIKES]-(liker:Person) "
      + "MATCH (message)<-[:REPLY_OF]-(comment:Message) RETURN count(*) AS n";

  public static void main(String[] args) throws Exception {
    String path = args[0];
    int messages = Integer.parseInt(args[1]);
    int iters = Integer.parseInt(args[2]);
    deleteTree(new File(path));
    try (DatabaseFactory f = new DatabaseFactory(path)) {
      try (Database db = f.create()) {
        load(db, messages);
        System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
        if (System.getenv("EXPLAIN") != null) {
          try (ResultSet rs = db.query("opencypher", "PROFILE " + Q4)) {
            while (rs.hasNext()) rs.next();
            System.out.println("PROFILE q4:\n" + rs.getExecutionPlan().map(pl -> pl.prettyPrint(0, 2)).orElse("(none)"));
          }
          return;
        }
        for (String q : new String[] { "q4", "q7", "q4_one_pattern" })
          run(db, q, iters);
        db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (Tag, Message, Person) "
            + "EDGE TYPES (HAS_TAG, HAS_CREATOR, LIKES, REPLY_OF) UPDATE MODE OFF");
        waitForView(db);
        for (String q : new String[] { "q4", "q7" })
          run(db, q + " (view)", iters);
      }
    }
  }

  static void waitForView(Database db) throws InterruptedException {
    for (int i = 0; i < 600; i++) {
      try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews")) {
        if (rs.hasNext()) {
          Object st = rs.next().getProperty("status");
          if (st != null && "READY".equalsIgnoreCase(st.toString()))
            return;
        }
      }
      Thread.sleep(100);
    }
  }

  static void run(Database db, String name, int iters) {
    String q = name.startsWith("q4_one") ? Q4_ONE_PATTERN : name.startsWith("q4") ? Q4 : Q7;
    long n = -1;
    for (int i = 0; i < 3; i++)
      n = count(db, q);
    double[] t = new double[iters];
    for (int i = 0; i < iters; i++) {
      long s = System.nanoTime();
      n = count(db, q);
      t[i] = (System.nanoTime() - s) / 1e6;
    }
    Arrays.sort(t);
    System.out.printf("%-16s n=%d median_ms=%.2f min_ms=%.2f%n", name, n, t[iters / 2], t[0]);
  }

  static long count(Database db, String q) {
    try (ResultSet rs = db.query("opencypher", q)) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }

  static void load(Database db, int messages) {
    Random r = new Random(42);
    int tags = 1000, persons = 2000;
    db.transaction(() -> {
      db.getSchema().createVertexType("Tag");
      db.getSchema().createVertexType("Person");
      db.getSchema().createVertexType("Message");
      for (String e : new String[] { "HAS_TAG", "HAS_CREATOR", "LIKES", "REPLY_OF" })
        db.getSchema().createEdgeType(e);
    });
    List<Vertex> tagV = new ArrayList<>(), personV = new ArrayList<>(), msgV = new ArrayList<>();
    db.transaction(() -> {
      for (int i = 0; i < tags; i++) {
        MutableVertex v = db.newVertex("Tag").set("id", i);
        v.save();
        tagV.add(v);
      }
      for (int i = 0; i < persons; i++) {
        MutableVertex v = db.newVertex("Person").set("id", i);
        v.save();
        personV.add(v);
      }
    });
    int batch = 2000;
    for (int start = 0; start < messages; start += batch) {
      final int s0 = start;
      db.transaction(() -> {
        for (int i = s0; i < Math.min(messages, s0 + batch); i++) {
          MutableVertex m = db.newVertex("Message").set("id", i);
          m.save();
          msgV.add(m);
          int nt = 1 + r.nextInt(3);
          for (int k = 0; k < nt; k++)
            m.newEdge("HAS_TAG", tagV.get(r.nextInt(tags)));
          m.newEdge("HAS_CREATOR", personV.get(r.nextInt(persons)));
          int nl = r.nextInt(6);
          for (int k = 0; k < nl; k++)
            personV.get(r.nextInt(persons)).asVertex().modify().newEdge("LIKES", m);
          // half the messages are replies (comments) to an earlier message
          if (i > 0 && r.nextBoolean())
            m.newEdge("REPLY_OF", msgV.get(r.nextInt(i)));
        }
      });
    }
  }

  static void deleteTree(File f) {
    File[] c = f.listFiles();
    if (c != null)
      for (File x : c)
        deleteTree(x);
    f.delete();
  }
}
