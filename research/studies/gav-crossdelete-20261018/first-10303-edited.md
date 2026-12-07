**Update:** the view result below is not from this PR. Main has it too, and it is now #10305; see my comment further down.

Pre-verified the head `95fb7a8079` against main `cdaade99c1`, CI-built jars, embedded, eclipse-temurin 25 (`-XX:+UseCompactObjectHeaders`) and 21. **#10263 is fixed, but with a Graph Analytical View the view now ends one edge short in a few runs, which main does not show. Worth a look before merging.**

The edge lists, `EdgeListCrossDelete.java` from #10263 (seeds 1 to 40): runs with a wrong edge list, main 4 (JDK 25) and 1 (JDK 21), head 0 and 0. The same workload at 40 vertices with vertex updates in the mix: head 0 and 0 of 40.

The same workload with a view created before it (`CREATE GRAPH ANALYTICAL VIEW gv VERTEX TYPES (V) EDGE TYPES (E) PROPERTIES (flag) UPDATE MODE <mode>`). Afterwards, `MATCH (a:V)-[:E]->(b:V) RETURN count(*)` (served by the view) is compared with the E records, and the edge lists are checked as in #10263. JDK 25, 90 seeds per mode:

| | view edges < E records | runs with a wrong edge list |
|---|---|---|
| main, SYNCHRONOUS | 0 of 90 | 9 |
| main, ASYNCHRONOUS | 0 of 90 | 4 |
| head, SYNCHRONOUS | 3 of 90 | 0 |
| head, ASYNCHRONOUS | 4 of 90 | 0 |

On main every failing run is the edge-list bug, and the view always matches the E records. On the head the edge lists are always right, but in those runs the view misses one existing edge, for example:

```
RESULT seed 18 mode ASYNCHRONOUS view | edges 177 (records 178), 2-hop 796 (records 802) BAD
RESULT seed 17 mode SYNCHRONOUS view | edges 176 (records 177), 2-hop 787 (records 796) BAD
```

A guess, not checked in the code: a delete that now raises the new retryable `ConcurrentModificationException` (and is rolled back and retried) has already been passed on to the view. The program, with the view mode as the second argument (`none`, `SYNCHRONOUS` or `ASYNCHRONOUS`):

<details><summary>GavCrossDelete.java</summary>

```java
// Two threads commit small transactions on one graph: create an edge between random vertices, delete an edge EITHER thread
// created (a shared pool), or update a vertex property. Then, with no view involved, the edge records are held against the
// vertices' adjacency lists in both directions: every adjacency entry must be an existing edge record whose endpoint is that
// vertex, once, and every edge record must appear in both its endpoints' lists. With a view (mode SYNCHRONOUS|ASYNCHRONOUS)
// the view's answers are also held against the records.
//   java GavCrossDelete.java <dir> <none|SYNCHRONOUS|ASYNCHRONOUS> <seedFrom> <seedTo> [threads=2] [commits=200] [vertices=40] [updates=1]
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;

public class GavCrossDelete {
  static Database db; static int NV = 40; static boolean UPDATES = true;

  public static void main(String[] a) throws Exception {
    String dir = a[0], mode = a[1]; long s0 = Long.parseLong(a[2]), s1 = Long.parseLong(a[3]);
    int threads = a.length > 4 ? Integer.parseInt(a[4]) : 2, commits = a.length > 5 ? Integer.parseInt(a[5]) : 200;
    NV = a.length > 6 ? Integer.parseInt(a[6]) : 40; UPDATES = a.length > 7 ? Integer.parseInt(a[7]) != 0 : true;
    int bad = 0;
    for (long seed = s0; seed <= s1; seed++) bad += run(dir + "/s" + seed + "-" + mode, mode, seed, threads, commits);
    System.out.println("DONE mode " + mode + " seeds " + s0 + ".." + s1 + " threads " + threads + " vertices " + NV + " updates " + UPDATES + " bad runs " + bad);
  }

  static int run(String path, String mode, long seed, int threads, int commits) throws Exception {
    DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists()) f.open().drop();
    Database g = f.create(); db = g;
    sql("CREATE VERTEX TYPE V"); sql("CREATE EDGE TYPE E"); sql("CREATE PROPERTY V.id INTEGER"); sql("CREATE PROPERTY V.flag INTEGER");
    final List<RID> vs = new ArrayList<>(); Random br = new Random(seed);
    g.transaction(() -> { for (int i = 0; i < NV; i++) vs.add(g.newVertex("V").set("id", i).set("flag", br.nextInt(2)).save().getIdentity()); });
    boolean view = !mode.equals("none");
    if (view) { sql("CREATE GRAPH ANALYTICAL VIEW gv VERTEX TYPES (V) EDGE TYPES (E) PROPERTIES (flag) UPDATE MODE " + mode); ready(); }
    final List<RID> shared = Collections.synchronizedList(new ArrayList<>());
    ExecutorService ex = Executors.newFixedThreadPool(threads); List<Future<int[]>> fu = new ArrayList<>();
    for (int t = 0; t < threads; t++) { final int th = t; fu.add(ex.submit(() -> {
      Random r = new Random(seed * 7 + th); int ok = 0, retried = 0, gave = 0;
      for (int c = 0; c < commits; c++) {
        boolean done = false;
        for (int att = 0; att < 30 && !done; att++) {
          List<RID> made = new ArrayList<>(), gone = new ArrayList<>();
          try {
            g.begin();
            int ops = 1 + r.nextInt(5);
            for (int o = 0; o < ops; o++) {
              int code = UPDATES ? r.nextInt(8) : r.nextInt(7);
              if (code < 4) { RID x = vs.get(r.nextInt(NV)), y = vs.get(r.nextInt(NV)); made.add(x.asVertex().newEdge("E", y.asVertex()).save().getIdentity()); }
              else if (code < 7) { RID e; synchronized (shared) { e = shared.isEmpty() ? null : shared.get(r.nextInt(shared.size())); } if (e != null && !gone.contains(e)) { gone.add(e); e.asEdge().delete(); } }
              else vs.get(r.nextInt(NV)).asVertex().modify().set("flag", r.nextInt(2)).save();
            }
            g.commit(); done = true; ok++;
            synchronized (shared) { shared.addAll(made); shared.removeAll(gone); }
          } catch (Exception e) { if (g.isTransactionActive()) g.rollback(); retried++; }
        }
        if (!done) gave++;
      }
      return new int[] { ok, retried, gave }; })); }
    int ok = 0, retried = 0, gave = 0; for (var x : fu) { int[] v = x.get(10, TimeUnit.MINUTES); ok += v[0]; retried += v[1]; gave += v[2]; } ex.shutdown();
    if (view) ready();
    String tag = "seed " + seed + " mode " + mode;
    // the records: every E record, and the adjacency lists of every vertex
    Map<RID, RID[]> edges = new HashMap<>(); long loops = 0;
    for (var it = g.iterateType("E", true); it.hasNext(); ) { Edge e = it.next().asEdge(); edges.put(e.getIdentity(), new RID[] { e.getOut(), e.getIn() }); if (e.getOut().equals(e.getIn())) loops++; }
    long sqlCount = ((Number) one("sql", "SELECT count(*) AS c FROM E")).longValue();
    List<String> problems = new ArrayList<>(); long adjOut = 0, adjIn = 0; Map<RID, Integer> outDeg = new HashMap<>(), inDeg = new HashMap<>();
    for (RID v : vs) {
      Vertex vx = v.asVertex();
      for (Vertex.DIRECTION d : new Vertex.DIRECTION[] { Vertex.DIRECTION.OUT, Vertex.DIRECTION.IN }) {
        Set<RID> seen = new HashSet<>(); int n = 0;
        try {
          for (Edge e : vx.getEdges(d, "E")) {
            n++; RID er = e.getIdentity();
            if (!seen.add(er)) problems.add(d + " list of " + v + " holds " + er + " twice");
            RID[] rec = edges.get(er);
            if (rec == null) problems.add(d + " list of " + v + " holds " + er + ", which is not an E record (loads: " + loads(er) + ")");
            else if (!(d == Vertex.DIRECTION.OUT ? rec[0] : rec[1]).equals(v)) problems.add(d + " list of " + v + " holds " + er + " whose " + (d == Vertex.DIRECTION.OUT ? "out" : "in") + " vertex is another");
          }
        } catch (Exception e) { problems.add(d + " list of " + v + " throws " + e.getClass().getSimpleName() + ": " + e.getMessage()); }
        if (d == Vertex.DIRECTION.OUT) { adjOut += n; outDeg.put(v, n); } else { adjIn += n; inDeg.put(v, n); }
      }
    }
    for (var en : edges.entrySet()) {
      RID er = en.getKey();
      boolean inOut = false, inIn = false;
      for (Edge e : en.getValue()[0].asVertex().getEdges(Vertex.DIRECTION.OUT, "E")) if (e.getIdentity().equals(er)) { inOut = true; break; }
      for (Edge e : en.getValue()[1].asVertex().getEdges(Vertex.DIRECTION.IN, "E")) if (e.getIdentity().equals(er)) { inIn = true; break; }
      if (!inOut) problems.add("E record " + er + " is missing from the OUT list of " + en.getValue()[0]);
      if (!inIn) problems.add("E record " + er + " is missing from the IN list of " + en.getValue()[1]);
    }
    long twoHop = 0; for (RID v : vs) twoHop += (long) outDeg.get(v) * inDeg.get(v); twoHop -= loops;
    System.out.println("RESULT " + tag + " | commits " + ok + " retried " + retried + " gave up " + gave + " | E records " + edges.size()
        + ", SQL count " + sqlCount + ", OUT entries " + adjOut + ", IN entries " + adjIn + ", problems " + problems.size() + (problems.isEmpty() ? " ok" : " BAD"));
    for (String p : problems.subList(0, Math.min(10, problems.size()))) System.out.println("  " + p);
    int runBad = problems.isEmpty() && sqlCount == edges.size() ? 0 : 1;
    if (view) {
      long ve = ((Number) one("opencypher", "MATCH (a:V)-[:E]->(b:V) RETURN count(*) AS c")).longValue();
      long v2 = ((Number) one("opencypher", "MATCH (a:V)-[:E]->(b:V)-[:E]->(c:V) RETURN count(*) AS c")).longValue();
      boolean vok = ve == edges.size() && v2 == twoHop;
      System.out.println("RESULT " + tag + " view | edges " + ve + " (records " + edges.size() + "), 2-hop " + v2 + " (records " + twoHop + ")" + (vok ? " ok" : " BAD"));
      if (!vok) runBad = 1;
    }
    g.close();
    return runBad;
  }

  static String loads(RID r) { try { return db.lookupByRID(r, true) == null ? "null" : "yes"; } catch (Exception e) { return e.getClass().getSimpleName(); } }
  static Object one(String lang, String q) { try (var rs = db.query(lang, q)) { return rs.next().getProperty("c"); } }
  static void sql(String s) { db.command("sql", s).close(); }
  static void ready() throws Exception {
    for (int i = 0; i < 300; i++) {
      try (var rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'gv'")) { if (rs.hasNext()) { Object st = rs.next().getProperty("status"); if ("READY".equals(String.valueOf(st))) return; } }
      Thread.sleep(200);
    }
    System.out.println("INFO view not READY after 60 s");
  }
}
```

</details>

The head has moved to `eaba83bb9a` since (one commit: endpoints read without a copy, a failure on an unreadable committed page, a striped-list test). It does not touch the view path, so I expect the same; I will run the view modes again on the next head or on the merge commit.
