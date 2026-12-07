import com.arcadedb.database.*;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.graph.MutableVertex;

import java.util.*;

public class GraphBatchAfterFailedVertex {
  static void run(final String label, final String path, final boolean preAllocateEdgeChunks) throws Exception {
    System.out.println("-- " + label);
    try (Database db = new DatabaseFactory(path).create()) {
      db.command("sql", "CREATE VERTEX TYPE Person");
      db.command("sql", "CREATE PROPERTY Person.id INTEGER");
      db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
      try (GraphBatch batch = GraphBatch.builder(db).withPreAllocateEdgeChunks(preAllocateEdgeChunks).build()) {
        for (final int id : new int[] { 1, 1, 2, 3 }) {
          try {
            db.begin();
            final MutableVertex v = batch.createVertex("Person", "id", id);
            db.commit();
            System.out.println("   createVertex(id=" + id + ") -> " + v.getIdentity());
          } catch (final Exception e) {
            if (db.isTransactionActive())
              db.rollback();
            System.out.println("   createVertex(id=" + id + ") -> " + e.getClass().getSimpleName() + ": " + e.getMessage().lines().findFirst().get());
          }
        }
        // the batch's private caches of edge segments, read by reflection: which vertex maps to which segment, and does the segment exist
        for (final String name : new String[] { "outChunkRIDCache", "inChunkRIDCache" }) {
          final java.lang.reflect.Field cache = GraphBatch.class.getDeclaredField(name);
          cache.setAccessible(true);
          for (final Map.Entry<Long, RID> e : new TreeMap<>((Map<Long, RID>) cache.get(batch)).entrySet())
            System.out.println("   " + name + ": vertex #" + (e.getKey() >>> 40) + ":" + (e.getKey() & 0xFFFFFFFFFFL) + " -> segment "
                + e.getValue() + ", db.existsRecord(" + e.getValue() + ") = " + db.existsRecord(e.getValue()));
        }
      }
      final List<Object> ids = new ArrayList<>();
      db.query("sql", "SELECT FROM Person ORDER BY id").forEachRemaining(r -> ids.add(r.getProperty("id")));
      System.out.println("   stored ids: " + ids);
    }
  }

  public static void main(String[] args) throws Exception {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    run("GraphBatch.builder(db).build()  (pre-allocated edge chunks, the default)", args[0] + "-a", true);
    run("GraphBatch.builder(db).withPreAllocateEdgeChunks(false).build()", args[0] + "-b", false);
  }
}
