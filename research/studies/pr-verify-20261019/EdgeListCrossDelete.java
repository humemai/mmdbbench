// REMOVE WHEN: the edge-list issue is filed and verified on its fix (2026-10-18). The issue's reproduction.
// Two threads share one embedded database and commit small transactions on a 4-vertex graph: create an edge between two
// random vertices, or delete an edge that EITHER thread created earlier. A transaction that fails (concurrent
// modification) is rolled back and retried with new operations. Afterwards every vertex's OUT and IN edge lists are held
// against the E records: each entry must be an existing E record whose endpoint is that vertex, listed once, and every
// E record must be in both its endpoints' lists.
//   java EdgeListCrossDelete.java <dir> <seedFrom> <seedTo>
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;

public class EdgeListCrossDelete {
  static final int VERTICES = 4, THREADS = 2, COMMITS = 200;

  public static void main(String[] a) throws Exception {
    long from = Long.parseLong(a[1]), to = Long.parseLong(a[2]); int bad = 0;
    for (long seed = from; seed <= to; seed++) bad += run(a[0] + "/s" + seed, seed);
    System.out.println("DONE seeds " + from + ".." + to + ": " + bad + " of " + (to - from + 1) + " runs with a wrong edge list");
  }

  static int run(String path, long seed) throws Exception {
    DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V").close();
    db.command("sql", "CREATE EDGE TYPE E").close();
    List<RID> vs = new ArrayList<>();
    db.transaction(() -> { for (int i = 0; i < VERTICES; i++) vs.add(db.newVertex("V").set("id", i).save().getIdentity()); });

    List<RID> committed = Collections.synchronizedList(new ArrayList<>());   // edges a committed transaction created and none deleted
    ExecutorService pool = Executors.newFixedThreadPool(THREADS); List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < THREADS; t++) {
      Random r = new Random(seed * 7 + t);
      fs.add(pool.submit(() -> {
        for (int c = 0; c < COMMITS; c++) {
          for (int attempt = 0; attempt < 30; attempt++) {
            List<RID> made = new ArrayList<>(), gone = new ArrayList<>();
            try {
              db.begin();
              for (int op = 1 + r.nextInt(5); op > 0; op--) {
                if (r.nextInt(7) < 4) {
                  made.add(vs.get(r.nextInt(VERTICES)).asVertex().newEdge("E", vs.get(r.nextInt(VERTICES)).asVertex()).save().getIdentity());
                } else {
                  RID e; synchronized (committed) { e = committed.isEmpty() ? null : committed.get(r.nextInt(committed.size())); }
                  if (e != null && !gone.contains(e)) { gone.add(e); e.asEdge().delete(); }
                }
              }
              db.commit();
              synchronized (committed) { committed.addAll(made); committed.removeAll(gone); }
              break;
            } catch (Exception e) {
              if (db.isTransactionActive()) db.rollback();
            }
          }
        }
        return null;
      }));
    }
    for (Future<?> x : fs) x.get(10, TimeUnit.MINUTES);
    pool.shutdown();

    Map<RID, RID[]> records = new HashMap<>();
    for (var it = db.iterateType("E", true); it.hasNext(); ) { Edge e = it.next().asEdge(); records.put(e.getIdentity(), new RID[] { e.getOut(), e.getIn() }); }
    List<String> wrong = new ArrayList<>(); int outEntries = 0, inEntries = 0;
    for (RID v : vs) {
      for (Vertex.DIRECTION d : new Vertex.DIRECTION[] { Vertex.DIRECTION.OUT, Vertex.DIRECTION.IN }) {
        Set<RID> seen = new HashSet<>();
        try {
          for (Edge e : v.asVertex().getEdges(d, "E")) {
            if (d == Vertex.DIRECTION.OUT) outEntries++; else inEntries++;
            RID er = e.getIdentity(); RID[] rec = records.get(er);
            if (!seen.add(er)) wrong.add(d + " list of " + v + " holds " + er + " twice");
            else if (rec == null) wrong.add(d + " list of " + v + " holds " + er + ", which is not an E record");
            else if (!(d == Vertex.DIRECTION.OUT ? rec[0] : rec[1]).equals(v))
              wrong.add(d + " list of " + v + " holds " + er + ", an edge " + rec[0] + "->" + rec[1]);
          }
        } catch (Exception e) { wrong.add(d + " list of " + v + " throws " + e); }
      }
    }
    for (var en : records.entrySet()) {
      if (!contains(en.getValue()[0], Vertex.DIRECTION.OUT, en.getKey())) wrong.add("E record " + en.getKey() + " is not in the OUT list of " + en.getValue()[0]);
      if (!contains(en.getValue()[1], Vertex.DIRECTION.IN, en.getKey())) wrong.add("E record " + en.getKey() + " is not in the IN list of " + en.getValue()[1]);
    }
    System.out.println("RESULT seed " + seed + ": E records " + records.size() + ", OUT entries " + outEntries + ", IN entries " + inEntries
        + (wrong.isEmpty() ? " ok" : " WRONG"));
    for (String w : wrong) System.out.println("  " + w);
    db.close();
    return wrong.isEmpty() ? 0 : 1;
  }

  static boolean contains(RID v, Vertex.DIRECTION d, RID edge) {
    for (Edge e : v.asVertex().getEdges(d, "E")) if (e.getIdentity().equals(edge)) return true;
    return false;
  }
}
