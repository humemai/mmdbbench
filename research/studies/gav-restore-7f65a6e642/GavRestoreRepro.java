import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Schema;

import java.io.File;
import java.util.Comparator;
import java.util.stream.Stream;

/**
 * Minimal reproducer: a Graph Analytical View that is READY with N nodes before close reports nodeCount=0 / edgeCount=0 after reopen.
 * usage: java GavRestoreRepro <dbDir> <vertices> <edgesPerVertex> [OFF|SYNCHRONOUS]
 */
public class GavRestoreRepro {
  static final long SLEEP_BEFORE_CLOSE_MS = Long.getLong("sleepBeforeCloseMs", 0L);
  public static void main(final String[] args) throws Exception {
    final String path = args[0];
    final int n = Integer.parseInt(args[1]);
    final int fanout = Integer.parseInt(args[2]);
    final String mode = args.length > 3 ? args[3] : "OFF";
    final File dir = new File(path);
    if (dir.exists())
      try (Stream<java.nio.file.Path> w = java.nio.file.Files.walk(dir.toPath())) {
        w.sorted(Comparator.reverseOrder()).map(java.nio.file.Path::toFile).forEach(File::delete);
      }

    final DatabaseFactory factory = new DatabaseFactory(path);
    final long expectedEdges;
    try (Database db = factory.create()) {
      final Schema schema = db.getSchema();
      schema.createVertexType("City");
      schema.getType("City").createProperty("code", String.class);
      schema.createEdgeType("ROAD");
      final RID[] rids = new RID[n];
      long edges = 0;
      db.begin();
      for (int i = 0; i < n; i++) {
        final MutableVertex v = db.newVertex("City").set("code", "C" + i);
        v.save();
        rids[i] = v.getIdentity();
        if (i % 1000 == 999) {
          db.commit();
          db.begin();
        }
      }
      db.commit();
      db.begin();
      for (int i = 0; i < n; i++) {
        final MutableVertex v = db.lookupByRID(rids[i], true).asVertex().modify();
        for (int k = 1; k <= fanout; k++) {
          v.newEdge("ROAD", db.lookupByRID(rids[(int) ((i + (long) k * 7919) % n)], true));
          edges++;
        }
        if (i % 500 == 499) {
          db.commit();
          db.begin();
        }
      }
      db.commit();
      expectedEdges = edges;
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW roadNet VERTEX TYPES (City) EDGE TYPES (ROAD) PROPERTIES (code) UPDATE MODE " + mode);
      System.out.println("created: vertices=" + n + " edges=" + edges);
      print(db, "before close");
      if (SLEEP_BEFORE_CLOSE_MS > 0) {
        System.out.println("sleeping " + SLEEP_BEFORE_CLOSE_MS + " ms before close");
        Thread.sleep(SLEEP_BEFORE_CLOSE_MS);
      }
    }

    try (Database db = factory.open()) {
      // the first READY read right after open is what a caller sees; then keep polling 30 s to see whether the restore ever lands
      final long t0 = System.nanoTime();
      long lastN = -2, lastE = -2;
      boolean ok = false;
      String lastStatus = null;
      while ((System.nanoTime() - t0) < 30_000_000_000L && !ok) {
        try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = 'roadNet'")) {
          if (rs.hasNext()) {
            final var r = rs.next();
            final String st = String.valueOf((Object) r.getProperty("status"));
            final long nc = ((Number) r.getProperty("nodeCount")).longValue(), ec = ((Number) r.getProperty("edgeCount")).longValue();
            if (nc != lastN || ec != lastE || !st.equals(lastStatus))
              System.out.println(String.format("after reopen +%dms: status=%s nodeCount=%d edgeCount=%d", (System.nanoTime() - t0) / 1_000_000, st, nc, ec));
            lastN = nc;
            lastE = ec;
            lastStatus = st;
            ok = nc == n && ec == expectedEdges;
          }
        }
        if (!ok)
          Thread.sleep(100);
      }
      System.out.println(ok ? "RESULT=PASS" : "RESULT=FAIL (expected " + n + " / " + expectedEdges + ", last " + lastN + " / " + lastE + " after 30 s)");
    }
    factory.close();
  }

  static long[] counts(final Database db) {
    for (int i = 0; i < 240; i++) {
      try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = 'roadNet'")) {
        if (rs.hasNext()) {
          final var r = rs.next();
          if ("READY".equals(r.getProperty("status")))
            return new long[] { ((Number) r.getProperty("nodeCount")).longValue(), ((Number) r.getProperty("edgeCount")).longValue() };
        }
      }
      try {
        Thread.sleep(250);
      } catch (final InterruptedException e) {
        throw new RuntimeException(e);
      }
    }
    throw new IllegalStateException("never READY");
  }

  static void print(final Database db, final String label) {
    final long[] c = counts(db);
    System.out.println(label + ": status=READY nodeCount=" + c[0] + " edgeCount=" + c[1]);
  }
}
