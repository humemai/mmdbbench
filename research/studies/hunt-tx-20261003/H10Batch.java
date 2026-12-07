import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * H10: GraphBatch load with concurrent readers. Readers check: counts never decrease and never exceed the final
 * model, and no read throws. After close: exact vertex and edge counts, per-vertex out and in degree equal to the
 * model, both sides of every edge agree, every edge property present once.
 * args: db vertices edges readers batchSize
 */
public class H10Batch {
  public static void main(String[] a) throws Exception {
    int NV = Integer.parseInt(a[1]), NE = Integer.parseInt(a[2]), readers = Integer.parseInt(a[3]), batchSize = Integer.parseInt(a[4]);
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE EDGE TYPE E");
    System.out.println("engine " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version") + " NV=" + NV + " NE=" + NE + " readers=" + readers + " batchSize=" + batchSize);
    AtomicBoolean stop = new AtomicBoolean();
    AtomicLong reads = new AtomicLong(), decreases = new AtomicLong(), overshoot = new AtomicLong();
    ConcurrentHashMap<String, AtomicLong> readErrors = new ConcurrentHashMap<>();
    List<Thread> rt = new ArrayList<>();
    for (int i = 0; i < readers; i++) {
      final int rid = i;
      Thread th = new Thread(() -> {
        long lastV = 0, lastE = 0;
        Random r = new Random(rid);
        while (!stop.get()) {
          try {
            long v, e;
            try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM V")) { v = ((Number) rs.next().getProperty("c")).longValue(); }
            e = db.countType("E", true);
            if (v < lastV || e < lastE) decreases.incrementAndGet();
            if (v > NV || e > NE) overshoot.incrementAndGet();
            lastV = Math.max(lastV, v); lastE = Math.max(lastE, e);
            try (ResultSet rs = db.query("sql", "SELECT out('E').size() AS o, in('E').size() AS i FROM V SKIP " + r.nextInt(Math.max(1, (int) v)) + " LIMIT 5")) { while (rs.hasNext()) rs.next(); }
            try (ResultSet rs = db.query("opencypher", "MATCH (x:V)-[e:E]->(y:V) RETURN count(e) AS c LIMIT 1")) { while (rs.hasNext()) rs.next(); }
            reads.incrementAndGet();
          } catch (Exception ex) {
            readErrors.computeIfAbsent(ex.getClass().getSimpleName() + ": " + String.valueOf(ex.getMessage()).split("\n")[0], z -> new AtomicLong()).incrementAndGet();
          }
        }
      });
      th.start();
      rt.add(th);
    }
    int[] src = new int[NE], dst = new int[NE];
    Random r = new Random(7);
    RID[] vs;
    try (GraphBatch batch = db.batch().withBatchSize(batchSize).withBidirectional(true).build()) {
      vs = batch.createVertices("V", NV);
      for (int i = 0; i < NE; i++) {
        src[i] = r.nextInt(NV);
        dst[i] = (i % 50 == 0) ? 0 : r.nextInt(NV); // vertex 0 is a hot target
        batch.newEdge(vs[src[i]], "E", vs[dst[i]], "w", i);
      }
    }
    Thread.sleep(500);
    stop.set(true);
    for (Thread th : rt) th.join();
    int[] outModel = new int[NV], inModel = new int[NV];
    for (int i = 0; i < NE; i++) { outModel[src[i]]++; inModel[dst[i]]++; }
    Map<RID, Integer> idx = new HashMap<>();
    for (int i = 0; i < NV; i++) idx.put(vs[i], i);
    long degBad = 0, sideBad = 0, outSum = 0, inSum = 0;
    for (int i = 0; i < NV; i++) {
      Vertex v = vs[i].asVertex();
      long o = 0, in = 0;
      for (Edge e : v.getEdges(Vertex.DIRECTION.OUT, "E")) { o++; if (!e.getOut().getIdentity().equals(vs[i])) sideBad++; }
      for (Edge e : v.getEdges(Vertex.DIRECTION.IN, "E")) { in++; if (!e.getIn().getIdentity().equals(vs[i])) sideBad++; }
      outSum += o; inSum += in;
      if (o != outModel[i] || in != inModel[i] || v.countEdges(Vertex.DIRECTION.OUT, "E") != outModel[i] || v.countEdges(Vertex.DIRECTION.IN, "E") != inModel[i]) degBad++;
    }
    BitSet seen = new BitSet(NE);
    long dupW = 0, wrongEnds = 0, eScan = 0;
    Iterator<? extends Identifiable> it = db.iterateType("E", true);
    while (it.hasNext()) {
      Edge e = it.next().asEdge();
      eScan++;
      int w = e.getInteger("w");
      if (seen.get(w)) dupW++;
      seen.set(w);
      Integer s = idx.get(e.getOut().getIdentity()), d = idx.get(e.getIn().getIdentity());
      if (s == null || d == null || s != src[w] || d != dst[w]) wrongEnds++;
    }
    long vCount = db.countType("V", true), eCount = db.countType("E", true);
    boolean ok = vCount == NV && eCount == NE && eScan == NE && seen.cardinality() == NE && dupW == 0 && wrongEnds == 0 && degBad == 0 && sideBad == 0 && outSum == NE && inSum == NE
        && decreases.get() == 0 && overshoot.get() == 0 && readErrors.isEmpty();
    System.out.println("RESULT V=" + vCount + " E=" + eCount + " eScan=" + eScan + " distinctW=" + seen.cardinality() + " dupW=" + dupW + " wrongEnds=" + wrongEnds + " degBad=" + degBad + " sideBad=" + sideBad
        + " outSum=" + outSum + " inSum=" + inSum + " hotIn=" + vs[0].asVertex().countEdges(Vertex.DIRECTION.IN, "E") + "/" + inModel[0]
        + " | reads=" + reads + " decreases=" + decreases + " overshoot=" + overshoot + " readErrors=" + readErrors + (ok ? " OK" : " FAIL"));
    db.close();
  }
}
