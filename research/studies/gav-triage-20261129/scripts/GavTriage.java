import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.*;

/**
 * GavTriage DBDIR MODE (2026-11-29): repeat the timed query of GavLifecycle / GavPlanCache long enough to separate first-run
 * work from a steady difference between two engine builds. Same graph (50000 vertices, degree 8, seed 7), same query.
 *   stale   view UPDATE MODE OFF, then one write transaction (50 vertices, 400 edges added, 150 deleted): view STALE, 20 runs
 *   noview  the same graph and write with no view at all, 20 runs
 *   early   GavPlanCache's first database (query while the ASYNCHRONOUS view rebuilds), then 100 runs once READY again
 *   late    GavPlanCache's whole first database, then its second (no query during the rebuild) and 100 runs once READY again
 */
public class GavTriage {
  static final String Q = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
  static final int NV = 50000, DEG = 8;

  public static void main(final String[] a) throws Exception {
    final String mode = a[1];
    System.out.println("# engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", cpus " + Runtime.getRuntime().availableProcessors() + ", mode " + mode);
    switch (mode) {
      case "stale" -> oltp(a[0] + "/stale", true);
      case "noview" -> oltp(a[0] + "/noview", false);
      case "early" -> view(a[0] + "/early", true, true);
      case "late" -> {
        view(a[0] + "/first", true, false);
        view(a[0] + "/second", false, true);
      }
      default -> throw new IllegalArgumentException(mode);
    }
    System.exit(0);
  }

  static Database build(final String path, final List<RID> rid, final List<RID> edges) {
    final DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.getSchema().createVertexType("P");
    db.getSchema().createEdgeType("K");
    final Random r = new Random(7);
    db.begin();
    for (int i = 0; i < NV; i++)
      rid.add(db.newVertex("P").set("pid", i).save().getIdentity());
    for (int i = 0; i < NV; i++)
      for (int k = 0; k < DEG; k++)
        edges.add(db.lookupByRID(rid.get(i), true).asVertex().modify()
            .newEdge("K", db.lookupByRID(rid.get((i + 1 + r.nextInt(NV - 1)) % NV), true).asVertex()).getIdentity());
    db.commit();
    return db;
  }

  static void oltp(final String path, final boolean withView) throws Exception {
    final List<RID> rid = new ArrayList<>(), edges = new ArrayList<>();
    final Database db = build(path, rid, edges);
    if (withView) {
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE OFF");
      waitReady(db);
      once(db);
      once(db);
    }
    final Random r = new Random(11);
    db.begin();
    for (int i = 0; i < 50; i++)
      rid.add(db.newVertex("P").set("pid", NV + i).save().getIdentity());
    for (int i = 0; i < 400; i++)
      db.lookupByRID(rid.get(r.nextInt(rid.size())), true).asVertex().modify()
          .newEdge("K", db.lookupByRID(rid.get(r.nextInt(rid.size())), true).asVertex());
    for (int i = 0; i < 150; i++)
      db.lookupByRID(edges.remove(r.nextInt(edges.size())), true).asEdge().delete();
    db.commit();
    Thread.sleep(3000);
    final String label = withView ? "stale" : "noview";
    System.out.println("# view status before the runs: " + status(db));
    final long[] answer = new long[1];
    final double[] t = new double[20];
    final long[] gc0 = gc();
    for (int i = 0; i < t.length; i++) {
      final long t0 = System.nanoTime();
      final long n = once(db);
      t[i] = (System.nanoTime() - t0) / 1e6;
      if (i == 0)
        answer[0] = n;
      else if (n != answer[0])
        throw new IllegalStateException("answer changed " + n + " vs " + answer[0]);
    }
    final long[] gc1 = gc();
    iter(label, t);
    System.out.println("# answer " + answer[0] + " gc collections " + (gc1[0] - gc0[0]) + " gc millis " + (gc1[1] - gc0[1]) + " jit millis total " + jit());
    res(label + " first", t[0]);
    res(label + " second", t[1]);
    res(label + " steady median of the last fifteen", median(t, 5, 20));
    plan(db);
    db.close();
  }

  static void view(final String path, final boolean queryDuringRebuild, final boolean measure) throws Exception {
    final List<RID> rid = new ArrayList<>(), edges = new ArrayList<>();
    final Database db = build(path, rid, edges);
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE ASYNCHRONOUS");
    waitReady(db);
    for (int i = 0; i < 3; i++)
      once(db);
    db.transaction(() -> db.lookupByRID(rid.get(0), true).asVertex().modify().newEdge("K", db.lookupByRID(rid.get(1), true).asVertex()));
    if (queryDuringRebuild)
      for (int i = 0; i < 3; i++)
        once(db);
    waitReady(db);
    final double[] t = new double[measure ? 100 : 6];
    final long[] gc0 = gc();
    final long jit0 = jit();
    for (int i = 0; i < t.length; i++) {
      final long t0 = System.nanoTime();
      once(db);
      t[i] = (System.nanoTime() - t0) / 1e6;
    }
    final long[] gc1 = gc();
    if (measure) {
      final String label = queryDuringRebuild ? "early" : "late";
      iter(label, t);
      System.out.println("# gc collections " + (gc1[0] - gc0[0]) + " gc millis " + (gc1[1] - gc0[1]) + " jit millis before " + jit0 + " after " + jit());
      res(label + " first run after ready", t[0]);
      res(label + " median of runs two to six", median(t, 1, 6));
      res(label + " steady median of the last fifty", median(t, 50, 100));
      plan(db);
    }
    db.close();
  }

  static long once(final Database db) {
    try (ResultSet rs = db.query("opencypher", Q)) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }

  static void plan(final Database db) {
    try (ResultSet rs = db.query("opencypher", "EXPLAIN " + Q)) {
      String s = rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("");
      if (s.isEmpty()) {
        final StringBuilder b = new StringBuilder();
        while (rs.hasNext()) {
          final Result row = rs.next();
          b.append(row.toJSON()).append('\n');
        }
        s = b.toString();
      }
      for (final String line : s.split("\n"))
        System.out.println("# PLAN " + line);
    }
  }

  static String status(final Database db) {
    try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) {
      return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none";
    }
  }

  static void waitReady(final Database db) throws Exception {
    for (int i = 0; i < 600 && !status(db).equals("READY"); i++)
      Thread.sleep(100);
    if (!status(db).equals("READY"))
      throw new IllegalStateException("view not READY");
  }

  static long[] gc() {
    long c = 0, m = 0;
    for (final GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) {
      c += Math.max(0, b.getCollectionCount());
      m += Math.max(0, b.getCollectionTime());
    }
    return new long[] { c, m };
  }

  static long jit() {
    return ManagementFactory.getCompilationMXBean().getTotalCompilationTime();
  }

  static double median(final double[] t, final int from, final int to) {
    final double[] s = Arrays.copyOfRange(t, from, to);
    Arrays.sort(s);
    return (s[(s.length - 1) / 2] + s[s.length / 2]) / 2;
  }

  static void iter(final String label, final double[] t) {
    final StringBuilder b = new StringBuilder("# ITER " + label + ":");
    for (final double v : t)
      b.append(String.format(" %.2f", v));
    System.out.println(b);
  }

  static void res(final String label, final double v) {
    // the form score_confirm.py of the 2026-11-29 triage reads: RESULT <name without spaces> median <value>
    System.out.printf("RESULT %s median %.3f ms%n", label.replace(' ', '-'), v);
  }
}
