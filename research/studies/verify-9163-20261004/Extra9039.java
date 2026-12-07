import com.arcadedb.database.*;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.graph.MutableVertex;

import java.util.*;

// Extra9039: after the failed createVertex, do the vertices created later also take edges? For each mode, a failed
// createVertex (duplicate key, rolled back), then the next vertices by createVertex or createVertices, then one edge
// 2 -> 3 through the same batch, then the stored edge read back both ways. Pre-allocation on and off, bidirectional.
public class Extra9039 {
  static void run(final String label, final String path, final boolean preAllocate, final boolean bulk) {
    System.out.println("-- " + label);
    try (Database db = new DatabaseFactory(path).create()) {
      db.command("sql", "CREATE VERTEX TYPE Person");
      db.command("sql", "CREATE PROPERTY Person.id INTEGER");
      db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
      db.command("sql", "CREATE EDGE TYPE Link");
      final Map<Integer, RID> rids = new TreeMap<>();
      try (GraphBatch batch = GraphBatch.builder(db).withPreAllocateEdgeChunks(preAllocate).build()) {
        for (final int id : new int[] { 1, 1 }) {
          try {
            db.begin();
            final MutableVertex v = batch.createVertex("Person", "id", id);
            db.commit();
            rids.put(id, v.getIdentity());
          } catch (final Exception e) {
            if (db.isTransactionActive())
              db.rollback();
            System.out.println("   createVertex(id=" + id + ") -> " + e.getClass().getSimpleName());
          }
        }
        try {
          if (bulk) {
            final RID[] r = batch.createVertices("Person", new Object[][] { { "id", 2 }, { "id", 3 } });
            rids.put(2, r[0]);
            rids.put(3, r[1]);
          } else
            for (final int id : new int[] { 2, 3 }) {
              db.begin();
              final MutableVertex v = batch.createVertex("Person", "id", id);
              db.commit();
              rids.put(id, v.getIdentity());
            }
          batch.newEdge(rids.get(2), "Link", rids.get(3));
        } catch (final Exception e) {
          if (db.isTransactionActive())
            db.rollback();
          System.out.println("   later vertices or edge -> " + e.getClass().getSimpleName() + ": " + e.getMessage().lines().findFirst().get());
        }
      } catch (final Exception e) {
        System.out.println("   batch close -> " + e.getClass().getSimpleName() + ": " + e.getMessage().lines().findFirst().get());
      }
      System.out.println("   rids " + rids);
      final List<Object> ids = new ArrayList<>();
      db.query("sql", "SELECT FROM Person ORDER BY id").forEachRemaining(r -> ids.add(r.getProperty("id")));
      System.out.println("   stored ids " + ids + ", Link count " + db.countType("Link", true));
      for (final String q : new String[] { "SELECT out('Link').id AS o, in('Link').id AS i FROM Person ORDER BY id" })
        db.query("sql", q).forEachRemaining(r -> System.out.println("   out " + r.getProperty("o") + " in " + r.getProperty("i")));
    }
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    run("pre-allocated (default), later vertices by createVertex", args[0] + "-a", true, false);
    run("pre-allocated (default), later vertices by createVertices", args[0] + "-b", true, true);
    run("withPreAllocateEdgeChunks(false), later vertices by createVertex", args[0] + "-c", false, false);
    run("withPreAllocateEdgeChunks(false), later vertices by createVertices", args[0] + "-d", false, true);
  }
}
