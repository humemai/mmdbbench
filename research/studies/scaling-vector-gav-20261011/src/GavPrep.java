import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.GraphBatch;

import java.io.File;
import java.util.*;

/** GavPrep DBDIR NV DEG: builds the base graph for the GAV scaling runs (vertex type P with pid, edge type K, degree DEG) through GraphBatch; no view. Not timed. */
public class GavPrep {
  public static void main(String[] a) throws Exception {
    final int nv = Integer.parseInt(a[1]), deg = Integer.parseInt(a[2]);
    final int[] dst = Util.genDst(nv, deg);
    DatabaseFactory f = new DatabaseFactory(a[0] + "/d");
    Database db = f.create();
    db.getSchema().createVertexType("P");
    db.getSchema().getType("P").createProperty("pid", com.arcadedb.schema.Type.INTEGER);
    db.getSchema().createEdgeType("K");
    final RID[] rid = new RID[nv];
    long t0 = System.nanoTime();
    try (GraphBatch gb = db.batch().withBatchSize(50000).withCommitEvery(50000).withWAL(false).build()) {
      for (int s = 0; s < nv; s += 50000) {
        int e = Math.min(nv, s + 50000); Object[][] rows = new Object[e - s][];
        for (int i = s; i < e; i++) rows[i - s] = new Object[] { "pid", i };
        RID[] r = gb.createVertices("P", rows);
        System.arraycopy(r, 0, rid, s, r.length);
      }
      for (int i = 0; i < nv; i++)
        for (int k = 0; k < deg; k++)
          gb.newEdge(rid[i], "K", rid[dst[i * deg + k]]);
    }
    System.out.printf(Locale.ROOT, "RESULT prep_s=%.2f nv=%d edges=%d%n", (System.nanoTime() - t0) / 1e9, nv, (long) nv * deg);
    long cnt = db.countType("P", false), ecnt = db.countType("K", false);
    System.out.println("RESULT countP=" + cnt + " countK=" + ecnt);
    db.close();
    System.out.println(Util.mem("prep"));
    System.out.println("RESULT base_dir_bytes=" + Util.listFiles(new File(a[0] + "/d"), "base"));
    System.exit(0);
  }
}
