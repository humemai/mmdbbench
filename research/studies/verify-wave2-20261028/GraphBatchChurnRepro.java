// Verification of ArcadeData/arcadedb#10746 (fixed by #10836). Copy of repros/churn-space-20261026/GraphBatchChurnRepro.java (1-bucket Node and Link types); the
// workload and the page count are unchanged. Added: mode `verify` (the default here) runs `tx` (the issue's control) and `batch` for ROUNDS rounds (default 2000, as in the issue) in two databases,
// records linkPages at rounds 500/1000/1500/2000, prints INFO lines, CHECK lines and a final RESULT line.
// Pass criterion (the issue's "Expected" comment in this file and its table: "stays near its first window", control `tx` holds 4 pages at 2000 rounds; before the fix `batch` holds 2000 pages, one per flush):
//   (a) batch growth of linkPages from round 500 to the last round <= 4 pages (before the fix: +1500; "file growth per flush near 0 under the flat live set");
//   (b) batch linkPages at the last round <= 16 (the control holds 4; the fix's own test bounds 200 flushes at 4 pages; 16 is slack, not a target).
//   (c) the tx control itself <= 16 (instrument sanity).
// A flat live set (modes batch|tx|verify below) of vertices + edges (sliding window of 60 rounds), 30 vertices and about 90 edges per round, the oldest round deleted with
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

  static int fails = 0;

  static void check(final String what, final boolean ok, final Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok)
      fails++;
  }

  public static void main(final String[] args) throws Exception {
    final String mode = args.length > 0 ? args[0] : "verify";
    final int rounds = args.length > 1 ? Integer.parseInt(args[1]) : mode.equals("verify") ? 2000 : 3000;
    if (!mode.equals("verify")) {
      run(mode, rounds);
      return;
    }
    final int[] tx = run("tx", rounds), batch = run("batch", rounds);
    final int last = tx.length - 1;
    check("(c) tx control linkPages at round " + rounds + " <= 16", tx[last] <= 16, tx[last]);
    check("(a) batch growth of linkPages, round 500 to " + rounds + ", <= 4", batch[last] - batch[0] <= 4, batch[last] - batch[0]);
    check("(b) batch linkPages at round " + rounds + " <= 16", batch[last] <= 16, batch[last]);
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " "
        + com.arcadedb.Constants.getBuildNumber());
    System.exit(fails == 0 ? 0 : 1);
  }

  /** @return linkPages at rounds 500, 1000, ... (every 500th round) */
  static int[] run(final String mode, final int rounds) throws Exception {
    final int[] samples = new int[rounds / 500];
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
        if ((r + 1) % 500 == 0) {
          samples[(r + 1) / 500 - 1] = pages(db, "Link");
          System.out.printf("INFO mode=%s round=%d liveNodes=%d liveEdges=%d linkPages=%d (%.1f MiB)%n", mode, r + 1, db.countType("Node", false),
              db.countType("Link", false), pages(db, "Link"), pages(db, "Link") * 64 / 1024.0);
        }
      }
    } finally {
      try (var s = Files.walk(dir)) {
        s.sorted(Comparator.reverseOrder()).map(Path::toFile).forEach(File::delete);
      }
    }
    return samples;
  }

  static RID pick(final Random rnd, final RID[] fresh, final RID[] prev) {
    final int n = fresh.length + prev.length;
    final int i = rnd.nextInt(n);
    return i < fresh.length ? fresh[i] : prev[i - fresh.length];
  }
}
