// A flat live set of vertices + edges (sliding window of 60 rounds), 30 vertices and about 90 edges per round, the oldest round deleted with
// DELETE FROM Node (vertices go with their edges). Prints the page count of the edge bucket (type Link) every 500 rounds.
//
//   java -cp "<arcadedb lib>/*" GraphBatchChurnRepro.java <mode> [rounds=3000]
//   mode = batch  : edges created through database.batch() (GraphBatch), one batch per round
//          tx     : edges created with MutableVertex.newEdge inside an ordinary transaction, one transaction per round
//
// Expected: the page count of Link stays near its first window (about 3 pages for 5,400 small edges, a few more with the segments).
// Observed with batch: one new 64 KiB page per round, the count grows without bound while the live edges stay at about 5,300.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.engine.LocalBucket;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.schema.Schema;
import com.arcadedb.schema.Type;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Random;

public class GraphBatchChurnRepro {
  static final int WINDOW = 60, NODES = 30, EDGES_PER_NODE = 3;

  static int pages(final Database db, final String type) {
    return ((LocalBucket) db.getSchema().getType(type).getBuckets(false).get(0)).getTotalPages();
  }

  public static void main(final String[] args) throws Exception {
    final String mode = args.length > 0 ? args[0] : "batch";
    final int rounds = args.length > 1 ? Integer.parseInt(args[1]) : 3000;
    final Path dir = Files.createTempDirectory("graphbatch-churn-");
    try (DatabaseFactory f = new DatabaseFactory(dir.resolve("db").toString()); Database db = f.create()) {
      db.getSchema().createVertexType("Node", 1).createProperty("id", Type.LONG);
      db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "Node", "id");
      db.getSchema().createEdgeType("Link", 1);
      final List<RID[]> window = new ArrayList<>();
      RID[] prev = new RID[0];
      for (int r = 0; r < rounds; r++) {
        final Random rnd = new Random(r);
        final RID[] fresh = new RID[NODES];
        if (mode.equals("batch")) {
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
        window.add(fresh);
        prev = fresh;
        final long lo = Math.max(0, r - WINDOW + 1) * (long) NODES;
        if (lo > 0) {
          db.begin();
          db.command("sql", "DELETE FROM Node WHERE id < ?", lo).close();
          db.commit();
        }
        if ((r + 1) % 500 == 0)
          System.out.printf("mode=%s round=%d liveNodes=%d liveEdges=%d linkPages=%d (%.1f MiB)%n", mode, r + 1, db.countType("Node", false),
              db.countType("Link", false), pages(db, "Link"), pages(db, "Link") * 64 / 1024.0);
      }
    } finally {
      try (var s = Files.walk(dir)) {
        s.sorted(Comparator.reverseOrder()).map(Path::toFile).forEach(File::delete);
      }
    }
  }

  static RID pick(final Random rnd, final RID[] fresh, final RID[] prev) {
    final int n = fresh.length + prev.length;
    final int i = rnd.nextInt(n);
    return i < fresh.length ? fresh[i] : prev[i - fresh.length];
  }
}
