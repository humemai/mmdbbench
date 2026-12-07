import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Whether a Cypher pattern written in the direction the edges were created in still returns its rows when the planner
 * walks it from the other end. 10,000 Question vertices, 20 Tag vertices, each question tagged with 2 tags, loaded four
 * ways:
 *   A  default (bidirectional) edge type, vertex.newEdge(...)
 *   B  edge type declared unidirectional (buildEdgeType().withBidirectional(false)), vertex.newEdge(...)
 *   C  default (bidirectional) edge type, GraphBatch.withBidirectional(false)   <- what our examples did
 *   D  edge type declared unidirectional, GraphBatch.withBidirectional(false)
 * Ground truth: a Java loop over each question's OUT edges.
 *
 *   java UnidirectionalReverse <dbDir>
 */
public class UnidirectionalReverse {
  static final int NQ = 10_000, NT = 20;

  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version"));
    for (String mode : new String[] { "A", "B", "C", "D" })
      run(a[0] + "/" + mode, mode);
  }

  static long count(Database db, String lang, String q) {
    long n = 0;
    try (ResultSet rs = db.query(lang, q)) {
      while (rs.hasNext()) {
        Result r = rs.next();
        Object v = r.getProperty("n");
        n += v == null ? 1 : ((Number) v).longValue();
      }
    }
    return n;
  }

  static long rows(Database db, String lang, String q) {
    long n = 0;
    try (ResultSet rs = db.query(lang, q)) {
      while (rs.hasNext()) { rs.next(); n++; }
    }
    return n;
  }

  static void run(String path, String mode) {
    try (DatabaseFactory f = new DatabaseFactory(path)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        db.getSchema().createVertexType("Question");
        db.getSchema().createVertexType("Tag");
        boolean typeBidi = mode.equals("A") || mode.equals("C");
        db.getSchema().buildEdgeType().withName("TAGGED_WITH").withBidirectional(typeBidi).create();
        List<RID> tagRids = new ArrayList<>();
        db.transaction(() -> {
          for (int t = 0; t < NT; t++) tagRids.add(db.newVertex("Tag").set("name", "t" + t).save().getIdentity());
        });
        if (mode.equals("A") || mode.equals("B")) {
          db.transaction(() -> {
            for (int i = 0; i < NQ; i++) {
              MutableVertex q = db.newVertex("Question").set("qid", i).save();
              q.newEdge("TAGGED_WITH", tagRids.get(i % NT));
              q.newEdge("TAGGED_WITH", tagRids.get((i * 7 + 3) % NT));
            }
          });
        } else {
          List<RID> qRids = new ArrayList<>();
          db.transaction(() -> {
            for (int i = 0; i < NQ; i++) qRids.add(db.newVertex("Question").set("qid", i).save().getIdentity());
          });
          try (GraphBatch batch = db.batch().withBidirectional(false).build()) {
            for (int i = 0; i < NQ; i++) {
              batch.newEdge(qRids.get(i), "TAGGED_WITH", tagRids.get(i % NT));
              batch.newEdge(qRids.get(i), "TAGGED_WITH", tagRids.get((i * 7 + 3) % NT));
            }
          } catch (RuntimeException e) {
            // #8628 makes a one-way batch refuse an edge of a two-way type, as Vertex.newEdge() does
            System.out.println();
            System.out.println(mode + " (" + (typeBidi ? "bidirectional type" : "unidirectional type")
                + ", GraphBatch bidi=false) load refused: " + e.getClass().getSimpleName() + ": " + e.getMessage());
            return;
          }
        }
        long truth = 0;
        for (Iterator<com.arcadedb.database.Record> it = db.iterateType("Question", false); it.hasNext(); )
          for (Vertex v : it.next().asVertex().getVertices(Vertex.DIRECTION.OUT, "TAGGED_WITH")) truth++;

        String label = mode + " (" + (typeBidi ? "bidirectional type" : "unidirectional type") + ", "
            + (mode.equals("A") || mode.equals("B") ? "newEdge" : "GraphBatch bidi=false") + ") ";
        System.out.println();
        System.out.println(label + "Java loop over OUT edges (ground truth): " + truth + " edges");
        String[][] qs = {
            { "opencypher", "MATCH (q:Question)-[:TAGGED_WITH]->(t:Tag) RETURN count(*) AS n", "count" },
            { "opencypher", "MATCH (q:Question)-[:TAGGED_WITH]->(t:Tag) RETURN t.name AS tag, count(q) AS n", "count" },
            { "opencypher", "MATCH (q:Question)-[:TAGGED_WITH]->(t:Tag) RETURN q.qid AS qid, t.name AS tag", "rows" },
            { "opencypher", "MATCH (t:Tag)<-[:TAGGED_WITH]-(q:Question) RETURN count(*) AS n", "count" },
            { "sql", "SELECT count(*) AS n FROM (MATCH {type: Question, as: q}-TAGGED_WITH->{type: Tag, as: t} RETURN q, t)", "count" },
        };
        for (String[] q : qs) {
          long n = q[2].equals("count") ? count(db, q[0], q[1]) : rows(db, q[0], q[1]);
          System.out.printf("%s%-10s %-80s -> %,d%s%n", label, q[0], q[1], n, n == truth ? "" : "   WRONG (expected " + truth + ")");
        }
        System.out.println(label + "plan of the first Cypher query:");
        try (ResultSet rs = db.query("opencypher", "EXPLAIN MATCH (q:Question)-[:TAGGED_WITH]->(t:Tag) RETURN count(*) AS n")) {
          while (rs.hasNext()) {
            Result r = rs.next();
            Object p = r.getProperty("executionPlanAsString");
            if (p == null) p = r.toJSON();
            System.out.println("  " + String.valueOf(p).replace("\n", "\n  "));
          }
        }
      }
    }
  }
}
