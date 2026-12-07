// REMOVE WHEN: the #10303 view question is answered (2026-10-18). GavViewDiag plus the order of operations inside each commit and,
// per run, the commits that created a record and deleted the same RID (the shape behind every view miss on 8350d92fec).
// GavCrossDelete's workload with a view, plus a log of every
// committed transaction (thread, order, edges made with their endpoints, edges deleted) and a count of the exceptions that made
// transactions retry. When the view's edge count differs from the records, it prints the (out id, in id) pairs the view lacks
// or adds, the history of each record behind a missing pair, and the counts of a view created fresh on the final data.
//   java GavViewDiag.java <dir> <SYNCHRONOUS|ASYNCHRONOUS> <seedFrom> <seedTo> [threads=2] [commits=200] [vertices=40]
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class GavViewDiag2 {
  static Database db; static int NV = 40; static final long[] SAME_TOTAL = { 0 };
  record Ev(long seq, int th, List<RID> made, List<String> madePairs, List<RID> gone, List<String> ops) {}

  public static void main(String[] a) throws Exception {
    String dir = a[0], mode = a[1]; long s0 = Long.parseLong(a[2]), s1 = Long.parseLong(a[3]);
    int threads = a.length > 4 ? Integer.parseInt(a[4]) : 2, commits = a.length > 5 ? Integer.parseInt(a[5]) : 200; NV = a.length > 6 ? Integer.parseInt(a[6]) : 40;
    int bad = 0; Map<String, Integer> exAll = new TreeMap<>();
    for (long seed = s0; seed <= s1; seed++) bad += run(dir + "/s" + seed + "-" + mode, mode, seed, threads, commits, exAll);
    System.out.println("DONE mode " + mode + " seeds " + s0 + ".." + s1 + " view-differs runs " + bad + " | commits that created and deleted one RID " + SAME_TOTAL[0] + " | retry exceptions " + exAll);
  }

  static int run(String path, String mode, long seed, int threads, int commits, Map<String, Integer> exAll) throws Exception {
    DatabaseFactory f = new DatabaseFactory(path); if (f.exists()) f.open().drop();
    Database g = f.create(); db = g;
    sql("CREATE VERTEX TYPE V"); sql("CREATE EDGE TYPE E"); sql("CREATE PROPERTY V.id INTEGER"); sql("CREATE PROPERTY V.flag INTEGER");
    final List<RID> vs = new ArrayList<>(); Random br = new Random(seed); Map<RID, Integer> idOf = new HashMap<>();
    g.transaction(() -> { for (int i = 0; i < NV; i++) vs.add(g.newVertex("V").set("id", i).set("flag", br.nextInt(2)).save().getIdentity()); });
    for (int i = 0; i < NV; i++) idOf.put(vs.get(i), i);
    sql("CREATE GRAPH ANALYTICAL VIEW gv VERTEX TYPES (V) EDGE TYPES (E) PROPERTIES (flag) UPDATE MODE " + mode); ready("gv");
    final List<RID> shared = Collections.synchronizedList(new ArrayList<>()); final List<Ev> log = Collections.synchronizedList(new ArrayList<>());
    final AtomicLong seqGen = new AtomicLong(); final Map<String, Integer> exRun = new ConcurrentHashMap<>();
    ExecutorService ex = Executors.newFixedThreadPool(threads); List<Future<?>> fu = new ArrayList<>();
    for (int t = 0; t < threads; t++) { final int th = t; fu.add(ex.submit(() -> {
      Random r = new Random(seed * 7 + th);
      for (int c = 0; c < commits; c++) {
        boolean done = false;
        for (int att = 0; att < 30 && !done; att++) {
          List<RID> made = new ArrayList<>(), gone = new ArrayList<>(); List<String> pairs = new ArrayList<>(), opl = new ArrayList<>();
          try {
            g.begin();
            int ops = 1 + r.nextInt(5);
            for (int o = 0; o < ops; o++) {
              int code = r.nextInt(8);
              if (code < 4) { int xi = r.nextInt(NV), yi = r.nextInt(NV); RID nr = vs.get(xi).asVertex().newEdge("E", vs.get(yi).asVertex()).save().getIdentity(); made.add(nr); pairs.add(xi + "->" + yi); opl.add("create " + xi + "->" + yi + " = " + nr); }
              else if (code < 7) { RID e; synchronized (shared) { e = shared.isEmpty() ? null : shared.get(r.nextInt(shared.size())); } if (e != null && !gone.contains(e)) { gone.add(e); Edge ed = e.asEdge(); opl.add("delete " + e + " (loaded as " + idOf.get(ed.getOut()) + "->" + idOf.get(ed.getIn()) + ")"); ed.delete(); } }
              else vs.get(r.nextInt(NV)).asVertex().modify().set("flag", r.nextInt(2)).save();
            }
            g.commit(); done = true;
            log.add(new Ev(seqGen.incrementAndGet(), th, made, pairs, gone, opl));
            synchronized (shared) { shared.addAll(made); shared.removeAll(gone); }
          } catch (Exception e) { if (g.isTransactionActive()) g.rollback(); exRun.merge(e.getClass().getSimpleName(), 1, Integer::sum); }
        }
      }
      return null; })); }
    for (var x : fu) x.get(10, TimeUnit.MINUTES); ex.shutdown();
    ready("gv"); exRun.forEach((k, v) -> exAll.merge(k, v, Integer::sum));
    Map<String, List<RID>> recPairs = new TreeMap<>(); long nrec = 0;
    for (var it = g.iterateType("E", true); it.hasNext(); ) { Edge e = it.next().asEdge(); recPairs.computeIfAbsent(idOf.get(e.getOut()) + "->" + idOf.get(e.getIn()), k -> new ArrayList<>()).add(e.getIdentity()); nrec++; }
    Map<String, Integer> viewPairs = pairs();
    long nview = viewPairs.values().stream().mapToLong(Integer::longValue).sum();
    long vc = count(); int same = 0; List<String> sameOps = new ArrayList<>();
    synchronized (log) { for (Ev ev : log) for (RID m : ev.made()) if (ev.gone().contains(m)) { same++; sameOps.add("#" + ev.seq() + " t" + ev.th() + " " + ev.ops()); } }
    SAME_TOTAL[0] += same;
    if (same > 0) System.out.println("SAMERID seed " + seed + " mode " + mode + " commits " + same + " view " + (vc == nrec ? "ok" : "short " + (nrec - vc)) + " | " + String.join(" | ", sameOps));
    if (vc == nrec && nview == nrec && sameCounts(recPairs, viewPairs)) { g.close(); return 0; }
    String tag = "seed " + seed + " mode " + mode;
    System.out.println("RESULT " + tag + " view count(*) " + vc + ", view pairs " + nview + " (records " + nrec + ") | retry exceptions " + new TreeMap<>(exRun) + " | commits logged " + log.size());
    Set<String> keys = new TreeSet<>(recPairs.keySet()); keys.addAll(viewPairs.keySet());
    for (String k : keys) {
      int want = recPairs.getOrDefault(k, List.of()).size(), got = viewPairs.getOrDefault(k, 0);
      if (want == got) continue;
      System.out.println("  pair " + k + ": records " + want + " " + recPairs.getOrDefault(k, List.of()) + ", view " + got);
      for (RID er : recPairs.getOrDefault(k, List.of())) {
        List<String> h = new ArrayList<>();
        synchronized (log) { for (Ev ev : log) { int i = ev.made().indexOf(er); if (i >= 0) h.add("#" + ev.seq() + " t" + ev.th() + " made as " + ev.madePairs().get(i) + " (tx: made " + ev.madePairs() + ", deleted " + ev.gone() + ")"); if (ev.gone().contains(er)) h.add("#" + ev.seq() + " t" + ev.th() + " deleted (tx: made " + ev.madePairs() + ", deleted " + ev.gone() + ")"); } }
        System.out.println("    " + er + " history: " + (h.isEmpty() ? "none" : String.join("; ", h)));
        long seqMade = -1; synchronized (log) { for (Ev ev : log) if (ev.made().contains(er)) seqMade = ev.seq(); }
        List<String> near = new ArrayList<>(); final long sm = seqMade;
        synchronized (log) { for (Ev ev : log) if (sm > 0 && Math.abs(ev.seq() - sm) <= 2 && !ev.made().contains(er)) near.add("#" + ev.seq() + " t" + ev.th() + " made " + ev.made() + " deleted " + ev.gone()); }
        System.out.println("    commits next to it: " + near);
      }
    }
    try {
      sql("DROP GRAPH ANALYTICAL VIEW gv");
      sql("CREATE GRAPH ANALYTICAL VIEW gv2 VERTEX TYPES (V) EDGE TYPES (E) PROPERTIES (flag) UPDATE MODE " + mode); ready("gv2");
      Map<String, Integer> fresh = pairs(); long nf = fresh.values().stream().mapToLong(Integer::longValue).sum(), fc = count();
      System.out.println("  fresh view on the final data: count(*) " + fc + ", pairs " + nf + " (records " + nrec + ")" + (fc == nrec && nf == nrec && sameCounts(recPairs, fresh) ? " matches the records" : " DIFFERS"));
    } catch (Exception e) { System.out.println("  fresh view: " + e.getClass().getSimpleName() + ": " + e.getMessage()); }
    g.close();
    return 1;
  }

  static boolean sameCounts(Map<String, List<RID>> rec, Map<String, Integer> view) {
    if (!rec.keySet().equals(view.keySet())) return false;
    for (var en : rec.entrySet()) if (en.getValue().size() != view.get(en.getKey())) return false;
    return true;
  }
  static Map<String, Integer> pairs() {
    Map<String, Integer> m = new TreeMap<>();
    try (var rs = db.query("opencypher", "MATCH (a:V)-[:E]->(b:V) RETURN a.id AS a, b.id AS b")) { while (rs.hasNext()) { var r = rs.next(); Object x = r.getProperty("a"), y = r.getProperty("b"); m.merge(x + "->" + y, 1, Integer::sum); } }
    return m;
  }
  static long count() { try (var rs = db.query("opencypher", "MATCH (a:V)-[:E]->(b:V) RETURN count(*) AS c")) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  static void sql(String s) { db.command("sql", s).close(); }
  static void ready(String name) throws Exception {
    for (int i = 0; i < 300; i++) {
      try (var rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = '" + name + "'")) { if (rs.hasNext()) { Object st = rs.next().getProperty("status"); if ("READY".equals(String.valueOf(st))) return; } }
      Thread.sleep(200);
    }
    System.out.println("INFO view " + name + " not READY after 60 s");
  }
}
