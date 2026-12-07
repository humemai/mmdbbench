import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * CrashLifecycle (write|verify) DBDIR [WATERMARK] (2026-10-10): what is left of a graph with an LSM_VECTOR index and an
 * ASYNCHRONOUS Graph Analytical View after kill -9 in the middle of a stream of one-vertex-one-edge commits?
 *
 * write: build 20,000 vertices (16-dim vectors derived from the pid), 80,000 edges, the vector index and the view (READY, so the
 *   persisted file exists), then commit one vertex + one edge per transaction forever, printing "WM <pid>" after every commit.
 *   The harness kills the JVM with SIGKILL. txWalFlush=2 (the commit is on disk when commit() returns).
 * verify: reopen (WAL recovery), then report: open time; highest pid, missing pids below it, and whether the highest pid is at least the
 *   last printed watermark (a returned commit that is missing is lost data); vector search of the last 300 pids' own vectors (the
 *   vertex itself must come back first); index count vs type count; the view's status, time to READY and whether the 2-hop count
 *   equals a Java oracle; then one more transaction and the same checks again.
 */
public class CrashLifecycle {
  static final int DIM = 16, BASE = 20000, DEG = 4;
  static long gapLo = -1, gapHi = -2;   // the pids the verifier skips on purpose when it adds its own commit
  static final String Q = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";

  static float[] vec(final long pid) {
    final Random r = new Random(pid * 7919 + 13);
    final float[] v = new float[DIM];
    for (int i = 0; i < DIM; i++)
      v[i] = r.nextFloat();
    return v;
  }

  public static void main(final String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    if (a[0].equals("write"))
      write(a[1]);
    else
      verify(a[1], Long.parseLong(a[2]));
  }

  static void write(final String dir) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(dir);
    final Database db = f.create();
    db.getSchema().createVertexType("P").createProperty("pid", com.arcadedb.schema.Type.LONG);
    db.getSchema().getType("P").createProperty("embedding", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
    db.getSchema().createEdgeType("K");
    db.command("sql", "CREATE INDEX ON P (pid) UNIQUE");
    final Random r = new Random(5);
    final List<RID> rids = new ArrayList<>();
    db.begin();
    for (int i = 0; i < BASE; i++)
      rids.add(db.newVertex("P").set("pid", (long) i).set("embedding", vec(i)).save().getIdentity());
    for (int i = 0; i < BASE; i++)
      for (int k = 0; k < DEG; k++)
        db.lookupByRID(rids.get(i), true).asVertex().modify().newEdge("K", db.lookupByRID(rids.get((i + 1 + r.nextInt(BASE - 1)) % BASE), true).asVertex());
    db.commit();
    db.command("sql", "CREATE INDEX ON P (embedding) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 16, \"beamWidth\": 64 }");
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE ASYNCHRONOUS");
    for (int i = 0; i < 600; i++) {
      try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) {
        if (rs.hasNext() && "READY".equals(String.valueOf(rs.next().<Object>getProperty("status"))))
          break;
      }
      Thread.sleep(100);
    }
    System.out.println("READY-TO-KILL");
    System.out.flush();
    for (long pid = BASE; ; pid++) {
      final long p = pid;
      final RID src = rids.get(r.nextInt(BASE));
      db.transaction(() -> {
        final MutableVertex v = db.newVertex("P").set("pid", p).set("embedding", vec(p)).save();
        db.lookupByRID(src, true).asVertex().modify().newEdge("K", v);
      });
      System.out.println("WM " + pid);
      System.out.flush();
    }
  }

  static long oracle(final Database db) {
    final Map<RID, Long> deg = new HashMap<>();
    final Iterator<com.arcadedb.database.Record> it = db.iterateType("P", true);
    final List<Vertex> vs = new ArrayList<>();
    while (it.hasNext()) {
      final Vertex v = it.next().asVertex();
      vs.add(v);
      deg.put(v.getIdentity(), v.countEdges(Vertex.DIRECTION.OUT, "K"));
    }
    long n = 0;
    for (final Vertex v : vs)
      for (final Vertex w : v.getVertices(Vertex.DIRECTION.OUT, "K"))
        n += deg.getOrDefault(w.getIdentity(), 0L);
    return n;
  }

  static void verify(final String dir, final long wm) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(dir);
    long o0 = System.nanoTime();
    Database db = f.open();
    final double openMs = (System.nanoTime() - o0) / 1e6;
    System.out.printf("RESULT open after kill -9: %.0f ms, last watermark %d%n", openMs, wm);
    check(db, "after recovery", wm);
    final long next = wm + 1000;
    gapLo = -1;
    try (ResultSet rs = db.query("sql", "SELECT max(pid) AS m FROM P")) {
      gapLo = ((Number) rs.next().getProperty("m")).longValue() + 1;
    }
    gapHi = next - 1;
    final Database dbf = db;
    dbf.transaction(() -> dbf.newVertex("P").set("pid", next).set("embedding", vec(next)).save());
    check(db, "after one more commit", -1);
    db.close();
    db = f.open();
    check(db, "after clean close and reopen", -1);
    db.close();
    System.exit(0);
  }

  static void check(final Database db, final String step, final long wm) throws Exception {
    long maxPid = -1, total = 0;
    final Set<Long> present = new HashSet<>();
    try (ResultSet rs = db.query("sql", "SELECT pid FROM P")) {
      while (rs.hasNext()) {
        final long p = ((Number) rs.next().getProperty("pid")).longValue();
        present.add(p);
        maxPid = Math.max(maxPid, p);
        total++;
      }
    }
    int missing = 0;
    for (long p = 0; p <= maxPid; p++)
      if (!present.contains(p) && !(p >= gapLo && p <= gapHi))
        missing++;
    final String lost = wm >= 0 && maxPid < wm ? "LOST (max pid " + maxPid + " < watermark " + wm + ")" : "none";
    // vector search: each of the last 300 pids' own vector returns itself first
    int selfMiss = 0, probes = 0;
    final List<Long> tail = new ArrayList<>(present);
    Collections.sort(tail);
    for (final long p : tail.subList(Math.max(0, tail.size() - 300), tail.size())) {
      probes++;
      try (ResultSet rs = db.query("sql", "SELECT pid, distance FROM (SELECT expand(vectorNeighbors('P[embedding]', ?, 3, 64))) ORDER BY distance", (Object) vec(p))) {
        if (!rs.hasNext() || ((Number) rs.next().getProperty("pid")).longValue() != p)
          selfMiss++;
      }
    }
    int idxProbe = 0;
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM P WHERE pid >= 0")) {
      idxProbe = ((Number) rs.next().getProperty("n")).intValue();
    }
    final long t0 = System.nanoTime();
    String st = "-";
    for (int i = 0; i < 1200; i++) {
      try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) {
        st = rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none";
      }
      if (st.equals("READY"))
        break;
      Thread.sleep(50);
    }
    final double readyMs = (System.nanoTime() - t0) / 1e6;
    long q0 = System.nanoTime();
    long got;
    try (ResultSet rs = db.query("opencypher", Q)) {
      got = ((Number) rs.next().getProperty("n")).longValue();
    }
    final double qMs = (System.nanoTime() - q0) / 1e6;
    final long exp = oracle(db);
    final boolean bad = !lost.equals("none") || missing > 0 || selfMiss > 0 || got != exp || !st.equals("READY") || idxProbe != total;
    System.out.printf("RESULT %-30s vertices %d, max pid %d, missing %d, returned commits lost: %s | vector self-miss %d/%d | view %s (READY after %.0f ms), 2-hop %s (%d, oracle %d, %.0f ms)%s%n",
        step, total, maxPid, missing, lost, selfMiss, probes, st, readyMs, got == exp ? "ok" : "WRONG", got, exp, qMs, bad ? "  BAD" : "");
  }
}
