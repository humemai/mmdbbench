import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;
import java.util.*;
import java.util.concurrent.*;

/**
 * GavScale DBDIR NV DEG MODE: one point of the Graph Analytical View scaling curve (2026-10-11). DBDIR/d is a fresh copy of the GavPrep base graph.
 * MODE = SYNCHRONOUS | ASYNCHRONOUS (view UPDATE MODE), NONE (no view: the mutation and commit alone, the baseline for the commit time),
 *        or <mode>_FULLONLY (view build, then only the full 2-hop count: used to find the heap it needs).
 * Two 2-hop counts, both checked against a Java oracle (sum over edges (u,v) of outdegree(v), restricted to u < ANCH for the anchored one):
 *   FULL     MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*)                      (paths = NV * DEG^2: 100 million at 1M vertices)
 *   ANCHORED the same with WHERE a.pid < 50000                                         (about 5 million paths at every size)
 * Steps: open; RID map (untimed); CREATE GRAPH ANALYTICAL VIEW -> READY; for NV <= 300,000 five FULL counts; five ANCHORED counts;
 * the mutation (1,000 new vertices, 5,000 new edges, one tx; the first 1,000 edges leave the new vertices, the next 1,000 go from an anchored vertex to a new vertex, so the
 * ANCHORED answer changes); status polled every 5 ms from commit return until READY; ANCHORED count until its answer is the new one; then the FULL counts (3; for NV > 300,000
 * only one, under a 300 s watchdog, because it needs more heap than the container has); close; files.
 */
public class GavScale {
  static final String Q = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
  static final int ANCH = 50000;
  static final String QA = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) WHERE a.pid < " + ANCH + " RETURN count(*) AS n";
  static boolean bad;

  static long run(Database db, String q) {
    try (ResultSet rs = db.query("opencypher", q)) { return ((Number) rs.next().getProperty("n")).longValue(); }
  }
  static String status(Database db) {
    try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) {
      return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none";
    }
  }
  static String viewRow(Database db) {
    try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = 'g'")) { return rs.hasNext() ? rs.next().toJSON().toString() : "none"; }
  }
  static String plan(Database db, String q) {
    try (ResultSet rs = db.query("opencypher", "EXPLAIN " + q)) { return rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2).replace("\n", " | ")).orElse("-"); } catch (Throwable t) { return "plan failed " + t; }
  }
  static long expected(int[] src, int[] dst, int ne, int[] outdeg, int srcLimit) {
    long n = 0;
    for (int e = 0; e < ne; e++) if (src[e] < srcLimit) n += outdeg[dst[e]];
    return n;
  }

  /** Runs `times` counts of q; each must equal exp. A query that throws or runs past the watchdog is reported, not fatal. */
  static void counts(Database db, String label, String q, long exp, int times, long watchdogS) {
    ExecutorService ex = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "q-" + label); t.setDaemon(true); return t; });
    StringBuilder qt = new StringBuilder(); boolean ok = true;
    final long[] gcA = Util.gc();
    for (int i = 0; i < times; i++) {
      long q0 = System.nanoTime();
      Future<Long> fu = ex.submit(() -> run(db, q));
      try {
        long got = fu.get(watchdogS, TimeUnit.SECONDS); double ms = (System.nanoTime() - q0) / 1e6;
        if (got != exp) { ok = false; qt.append(" WRONG(").append(got).append(" vs ").append(exp).append(')'); }
        qt.append(String.format(Locale.ROOT, " %.1f", ms));
        if (i == 0) System.out.printf(Locale.ROOT, "RESULT %s first_query_ms=%.1f%n", label, ms);
        if (i == 1) System.out.printf(Locale.ROOT, "RESULT %s second_query_ms=%.1f%n", label, ms);
      } catch (TimeoutException te) {
        System.out.printf(Locale.ROOT, "RESULT %s query_failed=TIMEOUT after_s=%d (query %d)%n", label, watchdogS, i + 1);
        bad = true; ok = false; fu.cancel(true); break;
      } catch (Throwable t) {
        Throwable c = t; while (c.getCause() != null && c.getCause() != c) c = c.getCause();
        System.out.printf(Locale.ROOT, "RESULT %s query_failed=%s after_ms=%.0f (query %d)%n", label, c.getClass().getSimpleName(), (System.nanoTime() - q0) / 1e6, i + 1);
        bad = true; ok = false; break;
      }
    }
    final long[] gcB = Util.gc();
    System.out.printf(Locale.ROOT, "RESULT %s gc_ms=%d gc_count=%d%n", label, gcB[0] - gcA[0], gcB[1] - gcA[1]);
    System.out.println("RESULT " + label + " query_ms x" + times + ":" + qt + " | answer " + (ok ? "ok" : "WRONG or failed") + " expected " + exp);
    if (!ok) bad = true;
    ex.shutdownNow();
  }

  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final int nv = Integer.parseInt(a[1]), deg = Integer.parseInt(a[2]); final String mode = a[3];
    final boolean none = mode.equals("NONE"), fullOnly = mode.endsWith("_FULLONLY");
    final String um = fullOnly ? mode.substring(0, mode.indexOf('_')) : mode;
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version")
        + ", nv " + nv + ", deg " + deg + ", mode " + mode + ", availableProcessors " + Runtime.getRuntime().availableProcessors() + ", maxHeap_MB " + (Runtime.getRuntime().maxMemory() >> 20));
    final int NEWV = 1000, NEWE = 5000;
    final int[] gdst = Util.genDst(nv, deg);
    final int ne0 = nv * deg;
    int[] src = new int[ne0 + NEWE], dst = new int[ne0 + NEWE], outdeg = new int[nv + NEWV];
    for (int i = 0; i < nv; i++) for (int k = 0; k < deg; k++) { src[i * deg + k] = i; dst[i * deg + k] = gdst[i * deg + k]; outdeg[i]++; }
    int ne = ne0;
    final long exp0 = expected(src, dst, ne, outdeg, Integer.MAX_VALUE), expA0 = expected(src, dst, ne, outdeg, ANCH);

    DatabaseFactory f = new DatabaseFactory(dir + "/d");
    long t0 = System.nanoTime();
    Database db = f.open();
    System.out.printf(Locale.ROOT, "RESULT open_ms=%.1f%n", (System.nanoTime() - t0) / 1e6);
    t0 = System.nanoTime();
    final RID[] rid = new RID[nv + NEWV];
    int seen = 0;
    for (java.util.Iterator<com.arcadedb.database.Record> it = db.iterateType("P", false); it.hasNext(); ) {
      Vertex v = it.next().asVertex();
      rid[((Number) v.get("pid")).intValue()] = v.getIdentity(); seen++;
    }
    System.out.printf(Locale.ROOT, "RESULT ridmap_s=%.2f vertices_seen=%d%n", (System.nanoTime() - t0) / 1e9, seen);
    long heapBefore = Util.heapUsedAfterGc();
    System.out.println(Util.mem("before-view"));
    final String tag = none ? "NONE" : um;

    if (!none) {
      t0 = System.nanoTime();
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE " + um);
      double createMs = (System.nanoTime() - t0) / 1e6;
      String s = status(db);
      while (!s.equals("READY") && System.nanoTime() - t0 < 1800_000_000_000L) { Thread.sleep(20); s = status(db); }
      double readyMs = (System.nanoTime() - t0) / 1e6;
      System.out.printf(Locale.ROOT, "RESULT %s create_cmd_ms=%.1f ready_ms=%.1f status=%s%n", tag, createMs, readyMs, s);
      System.out.println("RESULT viewrow_after_build " + viewRow(db));
      System.out.println(Util.mem("after-view-ready"));
      long heapAfter = Util.heapUsedAfterGc();
      System.out.printf(Locale.ROOT, "RESULT heap_live_before_view_MB=%d heap_live_after_view_MB=%d heap_live_delta_MB=%d%n", heapBefore >> 20, heapAfter >> 20, (heapAfter - heapBefore) >> 20);
      System.out.println("RESULT plan_full: " + plan(db, Q));
      System.out.println("RESULT plan_anchored: " + plan(db, QA));
      if (fullOnly) {
        counts(db, tag + ":full_only", Q, exp0, 1, 300);
        System.out.println(Util.mem("after-full-query"));
        System.out.println(bad ? "SUMMARY BAD" : "SUMMARY all checks ok");
        System.exit(0);
      }
      if (nv <= 300000) counts(db, tag + ":full_pre", Q, exp0, 5, 300);
      counts(db, tag + ":anch_pre", QA, expA0, 5, 300);
      System.out.println(Util.mem("after-queries"));
    }

    // ---- mutation: 1,000 vertices, 5,000 edges, one tx
    Random r = new Random(11);
    t0 = System.nanoTime();
    db.begin();
    for (int i = 0; i < NEWV; i++) {
      MutableVertex v = db.newVertex("P").set("pid", nv + i).save();
      rid[nv + i] = v.getIdentity();
    }
    final int nvAll = nv + NEWV;
    for (int e = 0; e < NEWE; e++) {
      int u, w;
      if (e < NEWV) { u = nv + e; w = r.nextInt(nvAll); }                       // leaves a new vertex
      else if (e < 2 * NEWV) { u = r.nextInt(Math.min(ANCH, nv)); w = nv + (e - NEWV); }   // anchored vertex -> new vertex
      else { u = r.nextInt(nvAll); w = r.nextInt(nvAll); }
      if (u == w) w = (w + 1) % nvAll;
      db.lookupByRID(rid[u], true).asVertex().modify().newEdge("K", db.lookupByRID(rid[w], true).asVertex());
      src[ne] = u; dst[ne] = w; ne++; outdeg[u]++;
    }
    double mutateMs = (System.nanoTime() - t0) / 1e6;
    long c0 = System.nanoTime();
    db.commit();
    final long c1 = System.nanoTime();
    double commitMs = (c1 - c0) / 1e6;
    final long expM = expected(src, dst, ne, outdeg, Integer.MAX_VALUE), expAM = expected(src, dst, ne, outdeg, ANCH);
    System.out.printf(Locale.ROOT, "RESULT %s mutate_work_ms=%.1f commit_ms=%.1f%n", tag, mutateMs, commitMs);
    if (!none) {
      String st = status(db);
      System.out.printf(Locale.ROOT, "RESULT %s status_right_after_commit=%s%n", tag, st);
      double toReadyMs = -1;
      while (System.nanoTime() - c1 < 300_000_000_000L) {
        if (st.equals("READY")) { toReadyMs = (System.nanoTime() - c1) / 1e6; break; }
        Thread.sleep(5); st = status(db);
      }
      System.out.printf(Locale.ROOT, "RESULT %s update_to_ready_ms=%.1f (polled every 5 ms from commit return)%n", tag, toReadyMs);
      // anchored count until it shows the new answer
      long got = -1; double toCorrectMs = -1; String first = "";
      for (int i = 0; System.nanoTime() - c1 < 300_000_000_000L; i++) {
        got = run(db, QA);
        if (i == 0) first = got == expAM ? "ok" : (got == expA0 ? "STALE(old answer)" : "WRONG(" + got + ")");
        if (got == expAM) { toCorrectMs = (System.nanoTime() - c1) / 1e6; break; }
        Thread.sleep(5);
      }
      System.out.printf(Locale.ROOT, "RESULT %s update_to_correct_anchored_ms=%.1f (includes one anchored query) first_anchored_answer_after_commit=%s%n", tag, toCorrectMs, first);
      if (toReadyMs < 0 || toCorrectMs < 0) { bad = true; System.out.println("BAD view not READY and correct within 300 s: status " + st + " last answer " + got + " expected " + expAM); }
      if (!first.equals("ok") && um.equals("SYNCHRONOUS")) { bad = true; System.out.println("BAD synchronous view not current right after commit: " + first); }
      counts(db, tag + ":anch_post", QA, expAM, 3, 300);
      System.out.println("RESULT viewrow_after_update " + viewRow(db));
      counts(db, tag + ":full_post", Q, expM, nv <= 300000 ? 3 : 1, nv <= 300000 ? 300 : 120);
    }
    System.out.println(Util.mem("after-mutation"));
    db.close();
    System.out.println(Util.mem("after-close"));
    System.out.println("RESULT db_dir_bytes_final=" + Util.listFiles(new File(dir + "/d"), "final"));
    System.out.println(bad ? "SUMMARY BAD" : "SUMMARY all checks ok");
    System.exit(0);
  }
}
