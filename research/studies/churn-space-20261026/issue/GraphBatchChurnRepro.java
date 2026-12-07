// A flat live set (sliding window of 60 rounds, 30 vertices and about 90 edges per round); the oldest round is deleted with
// DELETE FROM Node, which removes its edges too. Prints the page count of the edge buckets (type Link, all buckets summed) every 500 rounds.
//   java -cp "<arcadedb lib>/*" GraphBatchChurnRepro.java <batch|tx> [rounds=2000]
//   batch: edges created through database.batch() (GraphBatch), one batch per round
//   tx   : edges created with MutableVertex.newEdge in an ordinary transaction, one transaction per round
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.engine.LocalBucket;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.schema.Schema;
import com.arcadedb.schema.Type;

import java.nio.file.Files;
import java.util.Random;

public class GraphBatchChurnRepro {
  static final int WINDOW = 60, NODES = 30, EDGES_PER_NODE = 3;

  public static void main(final String[] args) throws Exception {
    final boolean batch = args[0].equals("batch");
    final int rounds = args.length > 1 ? Integer.parseInt(args[1]) : 2000;
    try (DatabaseFactory f = new DatabaseFactory(Files.createTempDirectory("churn-").resolve("db").toString()); Database db = f.create()) {
      db.getSchema().createVertexType("Node").createProperty("id", Type.LONG);
      db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "Node", "id");
      db.getSchema().createEdgeType("Link");
      RID[] prev = new RID[0];
      for (int r = 0; r < rounds; r++) {
        final Random rnd = new Random(r);
        final RID[] fresh = new RID[NODES];
        if (batch) {
          try (GraphBatch b = db.batch().build()) {
            final Object[][] props = new Object[NODES][];
            for (int i = 0; i < NODES; i++)
              props[i] = new Object[] { "id", (long) r * NODES + i };
            System.arraycopy(b.createVertices("Node", props), 0, fresh, 0, NODES);
            for (int i = 0; i < NODES; i++)
              for (int k = 0; k < EDGES_PER_NODE; k++) {
                final RID to = pick(rnd, fresh, prev);
                if (!to.equals(fresh[i]))
                  b.newEdge(fresh[i], "Link", to, "w", rnd.nextInt(10));
              }
          }
        } else {
          db.begin();
          final MutableVertex[] vs = new MutableVertex[NODES];
          for (int i = 0; i < NODES; i++) {
            vs[i] = db.newVertex("Node").set("id", (long) r * NODES + i).save();
            fresh[i] = vs[i].getIdentity();
          }
          for (int i = 0; i < NODES; i++)
            for (int k = 0; k < EDGES_PER_NODE; k++) {
              final RID to = pick(rnd, fresh, prev);
              if (!to.equals(fresh[i]))
                vs[i].newEdge("Link", to, "w", rnd.nextInt(10));
            }
          db.commit();
        }
        prev = fresh;
        final long lo = Math.max(0, r - WINDOW + 1) * (long) NODES;
        if (lo > 0) {
          db.begin();
          db.command("sql", "DELETE FROM Node WHERE id < ?", lo).close();
          db.commit();
        }
        if ((r + 1) % 500 == 0) {
          int pages = 0;
          for (final var bucket : db.getSchema().getType("Link").getBuckets(false))
            pages += ((LocalBucket) bucket).getTotalPages();
          System.out.printf("mode=%s round=%d liveNodes=%d liveEdges=%d linkPages=%d (%.1f MiB)%n", args[0], r + 1, db.countType("Node", false),
              db.countType("Link", false), pages, pages * 64 / 1024.0);
        }
      }
    }
  }

  static RID pick(final Random rnd, final RID[] fresh, final RID[] prev) {
    final int i = rnd.nextInt(fresh.length + prev.length);
    return i < fresh.length ? fresh[i] : prev[i - fresh.length];
  }
}
