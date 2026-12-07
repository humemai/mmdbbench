// REMOVE WHEN: the GAV-under-steady-writes probe (2026-10-20) is read and anything real filed.
// java GavWriteLoad.java DBDIR MODE STALE SECONDS WPS: 50,000 vertices P (pid indexed), 8 random K edges each (seed 7), a view in MODE
// (SYNCHRONOUS|ASYNCHRONOUS; STALE=1 sets arcadedb.gavUseWhenStale). Phase "quiet": one reader alone for 10 s. Phase "load": a writer commits WPS
// times a second (2 new edges each, every 10th commit also deletes one) for SECONDS while the reader runs; a sampler reads the view status every
// 100 ms and counts rebuilds by buildTimestamp. The reader runs the per-vertex 2-hop count from a random start, and every 2 s the whole-graph one.
// Prints latency percentiles per phase and query, the share of status samples not READY, rebuilds, the writer's commit latency, and at the end
// the whole-graph count with the view against the same count with the view dropped (must agree).
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class GavWriteLoad {
  static final String Q1 = "MATCH (a:P {pid: $p})-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
  static final String QG = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
  static final int NV = 50000;
  public static void main(String[] a) throws Exception {
    String mode = a[1]; boolean stale = a[2].equals("1"); int secs = Integer.parseInt(a[3]); int wps = Integer.parseInt(a[4]);
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    if (stale) db.getConfiguration().setValue(GlobalConfiguration.GAV_USE_WHEN_STALE, true);
    System.out.println("RESULT engine " + com.arcadedb.Constants.getBuildNumber().substring(0, 10) + " mode " + mode + " useWhenStale " + stale + " secs " + secs + " wps " + wps);
    db.getSchema().createVertexType("P").createProperty("pid", com.arcadedb.schema.Type.INTEGER); db.getSchema().createEdgeType("K");
    db.command("sql", "CREATE INDEX ON P (pid) UNIQUE");
    Random r = new Random(7); List<RID> rid = new ArrayList<>();
    db.begin(); for (int i = 0; i < NV; i++) rid.add(db.newVertex("P").set("pid", i).save().getIdentity());
    for (int i = 0; i < NV; i++) for (int k = 0; k < 8; k++) db.lookupByRID(rid.get(i), true).asVertex().modify().newEdge("K", db.lookupByRID(rid.get((i + 1 + r.nextInt(NV - 1)) % NV), true).asVertex()); db.commit();
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE " + mode); waitReady(db);
    for (int i = 0; i < 300; i++) q1(db, r.nextInt(NV)); for (int i = 0; i < 5; i++) qg(db);
    phase(db, "quiet", 10, 0, r);
    phase(db, "load", secs, wps, r);
    waitReady(db); long withView = qg(db)[1];
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW g"); long noView = qg(db)[1];
    System.out.println("RESULT final count with the view " + withView + " without " + noView + (withView == noView ? " AGREE" : " DIFFER"));
    db.close(); System.exit(0);
  }
  static long[] q1(Database db, int p) { long t0 = System.nanoTime(); long n; try (ResultSet rs = db.query("opencypher", Q1, Map.of("p", p))) { n = ((Number) rs.next().getProperty("n")).longValue(); } return new long[] { System.nanoTime() - t0, n }; }
  static long[] qg(Database db) { long t0 = System.nanoTime(); long n; try (ResultSet rs = db.query("opencypher", QG)) { n = ((Number) rs.next().getProperty("n")).longValue(); } return new long[] { System.nanoTime() - t0, n }; }
  static String status(Database db) { try (ResultSet rs = db.query("sql", "SELECT status, buildTimestamp FROM schema:graphAnalyticalViews WHERE name = 'g'")) { var x = rs.next(); return x.getProperty("status") + "|" + x.getProperty("buildTimestamp"); } catch (Exception e) { return "ERR|0"; } }
  static void waitReady(Database db) throws Exception { for (int i = 0; i < 1200 && !status(db).startsWith("READY"); i++) Thread.sleep(100); }
  static void phase(Database db, String name, int secs, int wps, Random r) throws Exception {
    AtomicBoolean stop = new AtomicBoolean(false); List<Long> l1 = Collections.synchronizedList(new ArrayList<>()), lg = Collections.synchronizedList(new ArrayList<>()), lc = Collections.synchronizedList(new ArrayList<>());
    AtomicLong notReady = new AtomicLong(), samples = new AtomicLong(), rebuilds = new AtomicLong(); final String[] lastTs = { status(db).split("\\|")[1] };
    Thread sampler = new Thread(() -> { while (!stop.get()) { String s = status(db); samples.incrementAndGet(); String[] p = s.split("\\|"); if (!p[0].equals("READY")) notReady.incrementAndGet(); if (!p[1].equals(lastTs[0])) { rebuilds.incrementAndGet(); lastTs[0] = p[1]; } sleep(100); } });
    Thread writer = new Thread(() -> { Random w = new Random(11); long period = wps > 0 ? 1_000_000_000L / wps : 0; long next = System.nanoTime(); int c = 0;
      while (wps > 0 && !stop.get()) { long t0 = System.nanoTime(); final int cc = c++;
        try { db.transaction(() -> { for (int j = 0; j < 2; j++) db.select().fromType("P").where().property("pid").eq().value(w.nextInt(NV)).vertices().next().modify().newEdge("K", db.select().fromType("P").where().property("pid").eq().value(w.nextInt(NV)).vertices().next());
          if (cc % 10 == 9) { var it = db.select().fromType("P").where().property("pid").eq().value(w.nextInt(NV)).vertices().next().getEdges(com.arcadedb.graph.Vertex.DIRECTION.OUT, "K").iterator(); if (it.hasNext()) it.next().delete(); } }); }
        catch (Exception e) { System.out.println("RESULT writer threw " + e); }
        lc.add(System.nanoTime() - t0); next += period; long s = next - System.nanoTime(); if (s > 0) sleep(s / 1_000_000); } });
    Thread reader = new Thread(() -> { long lastG = System.nanoTime(); Random q = new Random(13); while (!stop.get()) { l1.add(q1(db, q.nextInt(NV))[0]); if (System.nanoTime() - lastG > 2_000_000_000L) { lg.add(qg(db)[0]); lastG = System.nanoTime(); } } });
    sampler.start(); writer.start(); reader.start(); Thread.sleep(secs * 1000L); stop.set(true); reader.join(); writer.join(); sampler.join();
    System.out.println("RESULT phase " + name + " | 2-hop from a vertex " + pct(l1) + " | whole graph " + pct(lg) + " | commits " + pct(lc) + " | status not READY " + notReady.get() + " of " + samples.get() + " samples | rebuilds " + rebuilds.get());
  }
  static String pct(List<Long> v) { if (v.isEmpty()) return "n=0"; List<Long> s = new ArrayList<>(v); Collections.sort(s); java.util.function.IntFunction<String> p = q -> String.format("%.2f", s.get(Math.min(s.size() - 1, (int) (s.size() * q / 100.0))) / 1e6);
    return "n=" + s.size() + " p50=" + p.apply(50) + " p95=" + p.apply(95) + " p99=" + p.apply(99) + " max=" + String.format("%.2f", s.get(s.size() - 1) / 1e6) + " ms"; }
  static void sleep(long ms) { try { Thread.sleep(ms); } catch (InterruptedException e) { } }
}
