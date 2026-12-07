import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;
import java.util.*;

/**
 * GavLifecycle DBDIR VERTICES DEGREE: does a Graph Analytical View stay correct through its lifecycle (2026-10-10)?
 *
 * For each update mode (OFF, SYNCHRONOUS, ASYNCHRONOUS): build a graph, create the view, wait READY, then check the answer of
 * a 2-hop path count against a Java oracle (sum over edges (u,v) of outdegree(v)) after every step:
 *   built -> mutated (new vertices, new edges, deleted edges, one tx) -> closed and reopened -> mutated again -> reopened again.
 * Each check prints the view status, the answer ("ok" or the wrong pair), the first and the second query time, and the files
 * the view keeps on disk. A wrong answer, or a view that stays STALE or BUILDING for 60 s, is printed as BAD.
 */
public class GavLifecycle {
  static final String Q = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
  static int nv, deg;
  static final Random R = new Random(7);
  static final Map<Long, List<Long>> out = new HashMap<>();   // pid -> targets (with multiplicity)
  static final Map<Long, RID> ridOf = new HashMap<>();
  static final List<long[]> edges = new ArrayList<>();         // {src, dst, edgeIdx}
  static final Map<Long, RID> edgeRid = new HashMap<>();
  static long nextPid, nextEdge;
  static boolean bad;

  public static void main(final String[] a) throws Exception {
    nv = Integer.parseInt(a[1]);
    deg = Integer.parseInt(a[2]);
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", vertices " + nv + ", degree " + deg);
    for (final String mode : new String[] { "OFF", "SYNCHRONOUS", "ASYNCHRONOUS" })
      run(a[0] + "/" + mode, mode);
    System.out.println(bad ? "SUMMARY BAD" : "SUMMARY all checks ok");
  }

  static void run(final String path, final String mode) throws Exception {
    out.clear(); ridOf.clear(); edges.clear(); edgeRid.clear(); nextPid = 0; nextEdge = 0;
    final DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists())
      f.open().drop();
    Database db = f.create();
    db.getSchema().createVertexType("P");
    db.getSchema().createEdgeType("K");
    db.begin();
    for (int i = 0; i < nv; i++)
      addVertex(db);
    for (int i = 0; i < nv; i++)
      for (int k = 0; k < deg; k++)
        addEdge(db, i, (i + 1 + R.nextInt(nv - 1)) % nv);
    db.commit();
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE " + mode);
    check(db, path, mode, "built");
    mutate(db);
    check(db, path, mode, "mutated");
    db.close();
    db = f.open();
    check(db, path, mode, "reopened");
    mutate(db);
    check(db, path, mode, "mutated after reopen");
    db.close();
    db = f.open();
    check(db, path, mode, "reopened again");
    db.close();
    f.close();
  }

  static void addVertex(final Database db) {
    final MutableVertex v = db.newVertex("P").set("pid", nextPid).save();
    ridOf.put(nextPid, v.getIdentity());
    out.put(nextPid, new ArrayList<>());
    nextPid++;
  }

  static void addEdge(final Database db, final long s, final long d) {
    final RID e = db.lookupByRID(ridOf.get(s), true).asVertex().modify().newEdge("K", db.lookupByRID(ridOf.get(d), true).asVertex()).getIdentity();
    out.get(s).add(d);
    edges.add(new long[] { s, d, nextEdge });
    edgeRid.put(nextEdge++, e);
  }

  static void mutate(final Database db) {
    db.begin();
    for (int i = 0; i < 50; i++)
      addVertex(db);
    for (int i = 0; i < 400; i++)
      addEdge(db, R.nextInt((int) nextPid), R.nextInt((int) nextPid) == 0 ? 1 : R.nextInt((int) nextPid));
    for (int i = 0; i < 150; i++) {
      final int idx = R.nextInt(edges.size());
      final long[] e = edges.remove(idx);
      db.lookupByRID(edgeRid.remove(e[2]), true).asEdge().delete();
      out.get(e[0]).remove(Long.valueOf(e[1]));
    }
    db.commit();
  }

  static long expected() {
    long n = 0;
    for (final long[] e : edges)
      n += out.get(e[1]).size();
    return n;
  }

  static long run(final Database db) {
    try (ResultSet rs = db.query("opencypher", Q)) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }

  static String status(final Database db) {
    try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) {
      return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none";
    }
  }

  static void check(final Database db, final String path, final String mode, final String step) throws Exception {
    final String atOpen = status(db);
    final long t0 = System.nanoTime();
    String s = atOpen;
    while (!s.equals("READY") && System.nanoTime() - t0 < 60_000_000_000L) {
      Thread.sleep(50);
      s = status(db);
    }
    final double waitMs = (System.nanoTime() - t0) / 1e6;
    final long exp = expected();
    long q0 = System.nanoTime();
    final long got = run(db);
    final double firstMs = (System.nanoTime() - q0) / 1e6;
    q0 = System.nanoTime();
    final long got2 = run(db);
    final double secondMs = (System.nanoTime() - q0) / 1e6;
    final boolean ok = got == exp && got2 == exp && s.equals("READY") || (mode.equals("OFF") && got == exp && got2 == exp);
    if (!ok)
      bad = true;
    System.out.printf("RESULT %-12s %-22s status at check %-8s READY after %7.1f ms | answer %s | first %7.1f ms, second %7.1f ms | disk: %s%s%n",
        mode, step, atOpen, waitMs, got == exp && got2 == exp ? "ok" : "WRONG " + got + "/" + got2 + " expected " + exp, firstMs, secondMs,
        viewFiles(path), ok ? "" : "  BAD");
  }

  static String viewFiles(final String path) {
    final StringBuilder sb = new StringBuilder();
    final File[] fs = new File(path).listFiles();
    if (fs != null)
      for (final File x : fs)
        if (x.isFile() && !x.getName().matches(".*(\\.bucket|\\.sbtree|\\.dict|\\.lsm|\\.hnsw|\\.json|\\.wal|\\.txt|\\.lock).*") || x.getName().toLowerCase().contains("gav") || x.getName().toLowerCase().contains("csr") || x.getName().toLowerCase().contains("view"))
          sb.append(x.getName()).append('(').append(x.length() / 1024).append("K) ");
    return sb.length() == 0 ? "-" : sb.toString().trim();
  }
}
