import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.io.File;
import java.util.*;

/**
 * Does walking a vertex's edges cost what is live or what was ever connected? One hub vertex with N outgoing edges to
 * N target vertices; then 99% of those edges deleted; then the hub reconnected to the same targets it lost, so every
 * new edge lands on vertices whose edge-list segments the delete emptied. At each point: the time to
 * iterate the hub's OUT edges (p50 of 7), countEdges(OUT), and the size of the edge-segment files.
 *
 *   java EdgeChurn <dbDir> <n>
 */
public class EdgeChurn {
  public static void main(String[] a) {
    final String dir = a[0];
    final int n = Integer.parseInt(a[1]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n);
    final DatabaseFactory f = new DatabaseFactory(dir);
    if (f.exists())
      f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE EDGE TYPE E");
    final RID hubRid;
    final List<RID> targets = new ArrayList<>(2 * n);
    db.begin();
    final MutableVertex hub0 = db.newVertex("V").set("name", "hub").save();
    hubRid = new RID(hub0.getIdentity().getBucketId(), hub0.getIdentity().getPosition());
    for (int i = 0; i < 2 * n; i++) {
      final RID r = db.newVertex("V").set("i", i).save().getIdentity();
      targets.add(new RID(r.getBucketId(), r.getPosition()));   // not bound to this instance: used again after a reopen
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    connect(db, hubRid, targets.subList(0, n));
    report(db, hubRid, "fresh, " + n + " edges", dir);

    // delete 99 of every 100 edges
    long deleted = 0;
    final List<RID> toDelete = new ArrayList<>();
    final List<RID> orphaned = new ArrayList<>();   // the targets whose edge is deleted: reconnected at the end
    int k = 0;
    for (Edge e : db.lookupByRID(hubRid, true).asVertex().getEdges(Vertex.DIRECTION.OUT, "E"))
      if (k++ % 100 != 0) {
        toDelete.add(e.getIdentity());
        orphaned.add(new RID(e.getIn().getBucketId(), e.getIn().getPosition()));
      }
    for (int i = 0; i < toDelete.size(); i += 10_000) {
      final List<RID> part = toDelete.subList(i, Math.min(toDelete.size(), i + 10_000));
      final Database cur = db;
      cur.transaction(() -> {
        for (RID r : part)
          cur.lookupByRID(r, true).asEdge().delete();
      });
      deleted += part.size();
    }
    report(db, hubRid, "after deleting " + deleted, dir);
    db.close();
    db = f.open();
    report(db, hubRid, "after reopen", dir);
    connect(db, hubRid, orphaned);
    report(db, hubRid, "after reconnecting " + orphaned.size(), dir);
    db.close();
  }

  static void connect(Database db, RID hubRid, List<RID> to) {
    for (int i = 0; i < to.size(); i += 10_000) {
      final List<RID> part = to.subList(i, Math.min(to.size(), i + 10_000));
      db.transaction(() -> {
        final MutableVertex hub = db.lookupByRID(hubRid, true).asVertex().modify();
        for (RID t : part)
          hub.newEdge("E", t);
      });
    }
  }

  static void report(Database db, RID hubRid, String label, String dir) {
    final double[] ms = new double[7];
    long seen = 0;
    for (int it = -2; it < 7; it++) {
      final long t0 = System.nanoTime();
      seen = 0;
      for (Edge e : db.lookupByRID(hubRid, true).asVertex().getEdges(Vertex.DIRECTION.OUT, "E"))
        seen++;
      if (it >= 0)
        ms[it] = (System.nanoTime() - t0) / 1e6;
    }
    Arrays.sort(ms);
    final long t0 = System.nanoTime();
    final long count = db.lookupByRID(hubRid, true).asVertex().countEdges(Vertex.DIRECTION.OUT, "E");
    final double cms = (System.nanoTime() - t0) / 1e6;
    System.out.printf("%nRESULT %-26s iterate OUT p50 %8.2f ms over %,7d edges | countEdges %,7d in %6.2f ms | out-edge segments %5.1f MB, in-edge %5.1f MB%n",
        label, ms[3], seen, count, cms, mb(dir, "_out_edges"), mb(dir, "_in_edges"));
  }

  // edge-list segment files of one direction: V_<n>_out_edges... or V_<n>_in_edges...
  static double mb(String dir, String kind) {
    long b = 0;
    final File[] fs = new File(dir).listFiles();
    if (fs != null)
      for (File x : fs)
        if (x.getName().contains(kind))
          b += x.length();
    return b / 1048576.0;
  }
}
