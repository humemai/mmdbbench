import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * H3: graph integrity under concurrency.
 * A) supernode: T threads add edges hub->leaf and leaf->hub concurrently past the promotion threshold.
 * B) churn: T threads create edges between random vertices (Java API and SQL) while others delete vertices.
 *    Model: an edge survives iff its creating transaction committed and neither endpoint was deleted.
 * args: db threads hubEdgesPerThread churnVertices churnOpsPerThread
 */
public class H3Graph {
  static Database db;

  public static void main(String[] a) throws Exception {
    int T = Integer.parseInt(a[1]), hubPer = Integer.parseInt(a[2]), NV = Integer.parseInt(a[3]), churnOps = Integer.parseInt(a[4]);
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.id INTEGER");
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE E");
    db.command("sql", "CREATE EDGE TYPE U UNIDIRECTIONAL");
    System.out.println("engine " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version") + " T=" + T + " hubPer=" + hubPer + " NV=" + NV + " churnOps=" + churnOps);

    // ---------- A) supernode ----------
    RID hub = db.transaction(() -> {}, false) ? null : null;
    final RID[] hubRid = new RID[1];
    db.transaction(() -> hubRid[0] = db.newVertex("V").set("id", -1).save().getIdentity());
    Set<RID> outModel = ConcurrentHashMap.newKeySet(), inModel = ConcurrentHashMap.newKeySet(), uModel = ConcurrentHashMap.newKeySet();
    AtomicLong aErr = new AtomicLong();
    AtomicInteger idSeq = new AtomicInteger(1_000_000);
    run(T, tid -> {
      for (int i = 0; i < hubPer; i++) {
        final int kind = i % 3;
        final RID[] e = new RID[1];
        try {
          db.transaction(() -> {
            Vertex h = db.lookupByRID(hubRid[0], true).asVertex();
            MutableVertex leaf = db.newVertex("V").set("id", idSeq.incrementAndGet()).save();
            if (kind == 0) e[0] = h.newEdge("E", leaf).getIdentity();
            else if (kind == 1) e[0] = leaf.newEdge("E", h).getIdentity();
            else e[0] = h.newEdge("U", leaf).getIdentity();
          }, false, 100000);
          (kind == 0 ? outModel : kind == 1 ? inModel : uModel).add(e[0]);
        } catch (Exception ex) { aErr.incrementAndGet(); }
      }
    });
    Vertex h = db.lookupByRID(hubRid[0], true).asVertex();
    Set<RID> outGot = new HashSet<>(), inGot = new HashSet<>(), uGot = new HashSet<>();
    long outIter = 0, inIter = 0, uIter = 0;
    for (Edge e : h.getEdges(Vertex.DIRECTION.OUT, "E")) { outGot.add(e.getIdentity()); outIter++; }
    for (Edge e : h.getEdges(Vertex.DIRECTION.IN, "E")) { inGot.add(e.getIdentity()); inIter++; }
    for (Edge e : h.getEdges(Vertex.DIRECTION.OUT, "U")) { uGot.add(e.getIdentity()); uIter++; }
    long cOut = h.countEdges(Vertex.DIRECTION.OUT, "E"), cIn = h.countEdges(Vertex.DIRECTION.IN, "E"), cU = h.countEdges(Vertex.DIRECTION.OUT, "U");
    long sqlOut = count("SELECT out('E').size() AS c FROM V WHERE id = -1"), sqlIn = count("SELECT in('E').size() AS c FROM V WHERE id = -1");
    long cyOut = count("opencypher", "MATCH (h:V {id: -1})-[:E]->(x) RETURN count(x) AS c");
    long cyIn = count("opencypher", "MATCH (h:V {id: -1})<-[:E]-(x) RETURN count(x) AS c");
    // leaf side: each E edge appears in the leaf's list
    long leafBad = 0;
    for (RID er : outModel) { Edge e = db.lookupByRID(er, true).asEdge(); Vertex lv = e.getInVertex(); if (!contains(lv.getEdges(Vertex.DIRECTION.IN, "E"), er)) leafBad++; }
    for (RID er : inModel) { Edge e = db.lookupByRID(er, true).asEdge(); Vertex lv = e.getOutVertex(); if (!contains(lv.getEdges(Vertex.DIRECTION.OUT, "E"), er)) leafBad++; }
    boolean okA = outGot.equals(outModel) && inGot.equals(inModel) && uGot.equals(uModel) && outIter == outModel.size() && inIter == inModel.size() && uIter == uModel.size()
        && cOut == outModel.size() && cIn == inModel.size() && cU == uModel.size() && sqlOut == outModel.size() && sqlIn == inModel.size() && cyOut == outModel.size() && cyIn == inModel.size()
        && leafBad == 0 && db.countType("E", true) == outModel.size() + inModel.size() && db.countType("U", true) == uModel.size();
    System.out.println("RESULT A supernode: model out=" + outModel.size() + " in=" + inModel.size() + " u=" + uModel.size() + " | iter out=" + outIter + "/" + outGot.size() + " in=" + inIter + "/" + inGot.size() + " u=" + uIter + "/" + uGot.size()
        + " | countEdges out=" + cOut + " in=" + cIn + " u=" + cU + " | sql out=" + sqlOut + " in=" + sqlIn + " | cypher out=" + cyOut + " in=" + cyIn
        + " | countType E=" + db.countType("E", true) + " U=" + db.countType("U", true) + " | leaf-side missing=" + leafBad + " errors=" + aErr + (okA ? " OK" : " FAIL"));

    // ---------- B) churn ----------
    RID[] vs = new RID[NV];
    db.transaction(() -> { for (int i = 0; i < NV; i++) vs[i] = db.newVertex("V").set("id", i).save().getIdentity(); });
    ConcurrentHashMap<RID, RID[]> created = new ConcurrentHashMap<>(); // edge -> {out, in}
    Set<RID> deleted = ConcurrentHashMap.newKeySet();
    ConcurrentHashMap<String, AtomicLong> outcomes = new ConcurrentHashMap<>();
    run(T, tid -> {
      Random r = new Random(tid * 13L);
      for (int i = 0; i < churnOps; i++) {
        int op0 = r.nextInt(100);
        int op = op0 < 48 ? 0 : op0 < 96 ? 4 : op0 < 98 ? 8 : 9;
        int x = r.nextInt(NV), y = r.nextInt(NV);
        String name = op < 4 ? "edgeJ" : op < 8 ? "edgeSQL" : op < 9 ? "delJ" : "delSQL";
        final RID[] e = new RID[1];
        try {
          db.transaction(() -> {
            if (op < 4) {
              Vertex vx = db.lookupByRID(vs[x], true).asVertex();
              Vertex vy = db.lookupByRID(vs[y], true).asVertex();
              e[0] = vx.newEdge("E", vy).getIdentity();
            } else if (op < 8) {
              try (ResultSet rs = db.command("sql", "CREATE EDGE E FROM ? TO ?", vs[x], vs[y])) {
                if (!rs.hasNext()) throw new IllegalStateException("no edge");
                e[0] = rs.next().getIdentity().get();
              }
            } else if (op < 9) {
              db.lookupByRID(vs[x], true).asVertex().delete();
            } else {
              try (ResultSet rs = db.command("sql", "DELETE FROM " + vs[x])) {
                long c = ((Number) rs.next().getProperty("count")).longValue();
                if (c != 1) throw new RecordNotFoundException("deleted " + c, vs[x]);
              }
            }
          }, false, 100000);
          if (op < 8) created.put(e[0], new RID[] { vs[x], vs[y] });
          else deleted.add(vs[x]);
          outcomes.computeIfAbsent(name + " ok", z -> new AtomicLong()).incrementAndGet();
        } catch (Exception ex) {
          String k = name + " " + ex.getClass().getSimpleName();
          outcomes.computeIfAbsent(k, z -> new AtomicLong()).incrementAndGet();
        }
      }
    });
    System.out.println("churn outcomes " + new TreeMap<>(outcomes));
    verifyChurn(vs, created, deleted, "live");
    db.close();
    db = f.open();
    verifyChurn(vs, created, deleted, "reopen");
    db.close();
  }

  static void verifyChurn(RID[] vs, Map<RID, RID[]> created, Set<RID> deleted, String tag) {
    Set<RID> want = new HashSet<>();
    for (Map.Entry<RID, RID[]> en : created.entrySet()) if (!deleted.contains(en.getValue()[0]) && !deleted.contains(en.getValue()[1])) want.add(en.getKey());
    // scan of E restricted to churn vertices (exclude supernode phase edges by endpoints)
    Set<RID> churnV = new HashSet<>(Arrays.asList(vs));
    Set<RID> scan = new HashSet<>();
    long dangling = 0;
    Iterator<? extends Identifiable> it = db.iterateType("E", true);
    while (it.hasNext()) {
      Edge e = it.next().asEdge();
      RID o = e.getOut().getIdentity(), in = e.getIn().getIdentity();
      if (!churnV.contains(o) && !churnV.contains(in)) continue;
      scan.add(e.getIdentity());
      if (!exists(o) || !exists(in)) dangling++;
    }
    long vAlive = 0, listBad = 0, outSum = 0, inSum = 0, countSumOut = 0, countSumIn = 0;
    Set<RID> fromOutLists = new HashSet<>(), fromInLists = new HashSet<>();
    for (RID v : vs) {
      boolean ex = exists(v);
      if (ex != !deleted.contains(v)) listBad += 1000;
      if (!ex) continue;
      vAlive++;
      Vertex vx = db.lookupByRID(v, true).asVertex();
      for (Edge e : vx.getEdges(Vertex.DIRECTION.OUT, "E")) { outSum++; if (!fromOutLists.add(e.getIdentity())) listBad++; if (!e.getOut().getIdentity().equals(v)) listBad++; }
      for (Edge e : vx.getEdges(Vertex.DIRECTION.IN, "E")) { inSum++; if (!fromInLists.add(e.getIdentity())) listBad++; if (!e.getIn().getIdentity().equals(v)) listBad++; }
      countSumOut += vx.countEdges(Vertex.DIRECTION.OUT, "E");
      countSumIn += vx.countEdges(Vertex.DIRECTION.IN, "E");
    }
    Set<RID> missing = new HashSet<>(want); missing.removeAll(scan);
    Set<RID> extra = new HashSet<>(scan); extra.removeAll(want);
    boolean ok = missing.isEmpty() && extra.isEmpty() && dangling == 0 && listBad == 0 && fromOutLists.equals(want) && fromInLists.equals(want) && countSumOut == want.size() && countSumIn == want.size();
    System.out.println("RESULT B churn " + tag + ": model edges=" + want.size() + " scan=" + scan.size() + " missing=" + missing.size() + " extra=" + extra.size() + " dangling=" + dangling
        + " | out-lists=" + fromOutLists.size() + " (" + outSum + " entries) in-lists=" + fromInLists.size() + " (" + inSum + " entries) countEdges out=" + countSumOut + " in=" + countSumIn
        + " | vertices alive=" + vAlive + " deleted=" + deleted.size() + " listBad=" + listBad + (ok ? " OK" : " FAIL"));
    if (!ok) {
      int shown = 0;
      for (RID m : missing) { if (shown++ > 4) break; System.out.println("  missing " + m + " " + Arrays.toString(created.get(m))); }
      for (RID m : extra) { if (shown++ > 9) break; System.out.println("  extra " + m + " created=" + (created.containsKey(m) ? Arrays.toString(created.get(m)) : "no")); }
    }
  }

  static boolean exists(RID r) { try { db.lookupByRID(r, true); return true; } catch (RecordNotFoundException e) { return false; } }

  static boolean contains(Iterable<Edge> it, RID r) { for (Edge e : it) if (e.getIdentity().equals(r)) return true; return false; }

  static long count(String q) { return count("sql", q); }

  static long count(String lang, String q) {
    try (ResultSet rs = db.query(lang, q)) { return ((Number) rs.next().getProperty("c")).longValue(); }
  }

  interface Body { void run(int tid) throws Exception; }

  static void run(int T, Body b) throws Exception {
    ExecutorService ex = Executors.newFixedThreadPool(T);
    List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < T; t++) { final int tid = t; fs.add(ex.submit(() -> { b.run(tid); return null; })); }
    for (Future<?> fu : fs) fu.get(20, TimeUnit.MINUTES);
    ex.shutdown();
  }
}
