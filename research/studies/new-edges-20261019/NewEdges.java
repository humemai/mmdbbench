// REMOVE WHEN: the newEdges wrong-answer probe (2026-10-19) is reported upstream or dropped (by 2026-11-30)
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.GraphEngine.CreateEdgeOperation;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** args: dbpath seed kind(bi|uni|light|mix|badvertex) props(0|1) biarg(true|false) */
public class NewEdges {
  static String tag;
  static int fails = 0;
  static void res(String phase, String check, boolean ok, String info) {
    if (!ok) fails++;
    System.out.println("RESULT " + tag + " phase=" + phase + " check=" + check + " " + (ok ? "OK" : "FAIL " + info));
  }
  static String diff(List<String> exp, List<String> act) {
    List<String> e = new ArrayList<>(exp), a = new ArrayList<>(act);
    Collections.sort(e); Collections.sort(a);
    if (e.equals(a)) return null;
    List<String> miss = new ArrayList<>(e);
    for (String s : a) miss.remove(s);
    List<String> extra = new ArrayList<>(a);
    for (String s : e) extra.remove(s);
    return "exp=" + e.size() + " act=" + a.size() + " missing=" + miss.size() + (miss.isEmpty() ? "" : miss.subList(0, Math.min(3, miss.size())))
        + " extra=" + extra.size() + (extra.isEmpty() ? "" : extra.subList(0, Math.min(3, extra.size())));
  }
  static void cmp(String phase, String check, List<String> exp, List<String> act) {
    String d = diff(exp, act);
    res(phase, check, d == null, d);
  }
  static int id(Vertex v) { Object o = v.get("id"); return ((Number) o).intValue(); }

  public static void main(String[] args) throws Exception {
    final String path = args[0];
    final long seed = Long.parseLong(args[1]);
    final String kind = args[2];
    final boolean props = args[3].equals("1");
    final boolean biarg = Boolean.parseBoolean(args[4]);
    tag = "kind=" + kind + " props=" + props + " biarg=" + biarg + " seed=" + seed;
    final Random rnd = new Random(seed);
    final DatabaseFactory f = new DatabaseFactory(path);
    Database db = f.create();
    try {
      db.getSchema().createVertexType("A");
      db.getSchema().createVertexType("B");
      // type names: E (the probed type), plus U/L in mix
      boolean eBi = !kind.equals("uni");
      boolean eLight = kind.equals("light");
      db.getSchema().buildEdgeType().withName("E").withBidirectional(eBi).withLightweight(eLight).create();
      if (kind.equals("mix")) {
        db.getSchema().buildEdgeType().withName("U").withBidirectional(false).create();
        db.getSchema().buildEdgeType().withName("L").withBidirectional(true).withLightweight(true).create();
      }
      final int nA = 300, nB = 300, N = nA + nB;
      RID[] rid = new RID[N];
      final Database db0 = db;
      db.transaction(() -> {
        for (int i = 0; i < N; i++) {
          MutableVertex v = db0.newVertex(i < nA ? "A" : "B").set("id", i).save();
          rid[i] = v.getIdentity();
        }
      });

      // expected edges: [src, dst, w, typeIdx] ; src always an A vertex
      List<int[]> edges = new ArrayList<>();
      int w = 0;
      for (int i = 0; i < 5000; i++) edges.add(new int[] { rnd.nextInt(nA), rnd.nextInt(N), w++, 0 });
      for (int i = 0; i < 2500; i++) edges.add(new int[] { 0, rnd.nextInt(N), w++, 0 });       // hub out
      for (int i = 0; i < 2000; i++) edges.add(new int[] { rnd.nextInt(nA), 0, w++, 0 });       // hub in
      for (int i = 0; i < 30; i++) { int s = rnd.nextInt(nA); edges.add(new int[] { s, s, w++, 0 }); } // self loops
      edges.add(new int[] { 0, 0, w++, 0 });
      for (int i = 0; i < 100; i++) { int[] o = edges.get(rnd.nextInt(edges.size())); edges.add(new int[] { o[0], o[1], w++, 0 }); } // dups
      if (kind.equals("mix")) for (int[] e : edges) e[3] = rnd.nextInt(3);
      final String[] tn = { "E", "U", "L" };
      Collections.shuffle(edges, rnd);

      // group by source, chunk, several calls per tx
      Map<Integer, List<int[]>> bySrc = new TreeMap<>();
      for (int[] e : edges) bySrc.computeIfAbsent(e[0], k -> new ArrayList<>()).add(e);

      if (props && eLight) {
        // lightweight + properties must be refused, nothing written
        boolean refused = false;
        db.begin();
        try {
          VertexInternal src = (VertexInternal) rid[0].asVertex();
          List<CreateEdgeOperation> ops = new ArrayList<>();
          ops.add(new CreateEdgeOperation("E", rid[1], new Object[] { "w", 1 }));
          ((DatabaseInternal) db).getGraphEngine().newEdges(src, ops, biarg);
          db.commit();
        } catch (Exception ex) { refused = true; try { db.rollback(); } catch (Exception ig) {} }
        res("load", "light-props-refused", refused, "accepted");
        db.begin();
        long cnt = countOut(db);
        db.rollback();
        res("load", "light-props-nothing-written", cnt == 0, "out-neighbours=" + cnt);
        db.close();
        return;
      }

      // load
      int calls = 0;
      boolean loadRefused = false;
      String loadErr = null;
      db.begin();
      try {
        for (Map.Entry<Integer, List<int[]>> en : bySrc.entrySet()) {
          List<int[]> l = en.getValue();
          int p = 0;
          while (p < l.size()) {
            int n = Math.min(l.size() - p, 1 + rnd.nextInt(kind.equals("mix") ? 60 : 500));
            List<CreateEdgeOperation> ops = new ArrayList<>(n);
            for (int j = p; j < p + n; j++) {
              int[] e = l.get(j);
              ops.add(new CreateEdgeOperation(tn[e[3]], rid[e[1]], props && e[3] != 2 ? new Object[] { "w", e[2] } : null));
            }
            p += n;
            VertexInternal src = (VertexInternal) rid[en.getKey()].asVertex();
            ((DatabaseInternal) db).getGraphEngine().newEdges(src, ops, biarg);
            if (++calls % 7 == 0) { db.commit(); db.begin(); }
          }
        }
        db.commit();
      } catch (IllegalArgumentException ex) {
        loadRefused = true; loadErr = ex.getMessage();
        try { db.rollback(); } catch (Exception ig) {}
      }
      if (loadRefused || (eBi && !biarg && !kind.equals("mix") && false)) {
        // refusal of biarg=false on bidirectional type: partial commits before the refusal are impossible only if refused at call 1
        db.begin(); long c = countOut(db); db.rollback();
        System.out.println("RESULT " + tag + " phase=load check=refusal INFO refused='" + (loadErr == null ? "" : loadErr.substring(0, Math.min(90, loadErr.length()))) + "' edgesVisibleAfter=" + c);
        res("load", "refusal-wrote-nothing", c == 0, "edges visible after refusal=" + c);
        db.close();
        return;
      }
      if (!eBi && !biarg) { /* uni with false: accepted */ }

      for (int phase = 0; phase < 2; phase++) {
        String ph = phase == 0 ? "live" : "reopen";
        if (phase == 1) { db.close(); db = f.open(); }
        verify(db, ph, edges, kind, props, tn, eBi, N, nA);
      }
      db.close();
    } finally {
      f.close();
      System.out.println("RESULT " + tag + " TOTAL fails=" + fails);
    }
  }

  static long countOut(Database db) {
    long c = 0;
    for (String t : new String[] { "A", "B" })
      for (Iterator<com.arcadedb.database.Record> it = db.iterateType(t, true); it.hasNext(); )
        c += it.next().asVertex().countEdges(Vertex.DIRECTION.OUT, null);
    return c;
  }

  static void verify(Database db, String ph, List<int[]> edges, String kind, boolean props, String[] tn, boolean eBi, int N, int nA) {
    // expected per-type multisets
    for (int t = 0; t < (kind.equals("mix") ? 3 : 1); t++) {
      final String T = tn[t];
      boolean bi = T.equals("U") ? false : (T.equals("E") ? eBi : true);
      boolean light = T.equals("L") || (T.equals("E") && kind.equals("light"));
      List<String> expOut = new ArrayList<>(), expIn = new ArrayList<>(), expEdgesOut = new ArrayList<>(), expEdgesIn = new ArrayList<>(),
          expW = new ArrayList<>();
      for (int[] e : edges) {
        if (e[3] != t) continue;
        expOut.add(e[0] + ">" + e[1]);
        if (bi) expIn.add(e[0] + ">" + e[1]);
        boolean hasW = props && !T.equals("L") && !light;
        String ws = hasW ? "#" + e[2] : "";
        expEdgesOut.add(e[0] + ">" + e[1] + ws);
        if (bi) expEdgesIn.add(e[0] + ">" + e[1] + ws);
        if (hasW) expW.add("" + e[2]);
      }
      List<String> aOut = new ArrayList<>(), aIn = new ArrayList<>(), aEOut = new ArrayList<>(), aEIn = new ArrayList<>();
      for (String vt : new String[] { "A", "B" })
        for (Iterator<com.arcadedb.database.Record> it = db.iterateType(vt, true); it.hasNext(); ) {
          Vertex v = it.next().asVertex();
          int vi = id(v);
          for (Vertex n : v.getVertices(Vertex.DIRECTION.OUT, T)) aOut.add(vi + ">" + id(n));
          for (Vertex n : v.getVertices(Vertex.DIRECTION.IN, T)) aIn.add(id(n) + ">" + vi);
          for (Edge e : v.getEdges(Vertex.DIRECTION.OUT, T)) {
            Object ww = e.has("w") ? e.get("w") : null;
            aEOut.add(vi + ">" + id(e.getInVertex()) + (ww != null ? "#" + ww : ""));
            if (!e.getOutVertex().getIdentity().equals(v.getIdentity())) res(ph, T + "-edge-out-vertex", false, "edge out != vertex");
          }
          for (Edge e : v.getEdges(Vertex.DIRECTION.IN, T)) {
            Object ww = e.has("w") ? e.get("w") : null;
            aEIn.add(id(e.getOutVertex()) + ">" + vi + (ww != null ? "#" + ww : ""));
          }
        }
      cmp(ph, T + "-getVertices-OUT", expOut, aOut);
      cmp(ph, T + "-getVertices-IN", expIn, aIn);
      cmp(ph, T + "-getEdges-OUT", expEdgesOut, aEOut);
      cmp(ph, T + "-getEdges-IN", expEdgesIn, aEIn);

      // edge records
      try {
        long expRec = expOut.size(); // SQL scan of a lightweight type reports its light edges (Issue7477)
        long stored = db.countType(T, false);
        res(ph, T + "-stored-records", stored == (light ? 0 : expOut.size()), "exp=" + (light ? 0 : expOut.size()) + " act=" + stored);
        long c = 0;
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM " + T)) { Object o = rs.next().getProperty("c"); c = ((Number) o).longValue(); }
        res(ph, T + "-record-count", c == expRec, "exp=" + expRec + " act=" + c);
        if (!light && props) {
          List<String> aw = new ArrayList<>();
          try (ResultSet rs = db.query("sql", "SELECT w FROM " + T)) { while (rs.hasNext()) { Object o = rs.next().getProperty("w"); aw.add(String.valueOf(o)); } }
          cmp(ph, T + "-sql-w", expW, aw);
        }
      } catch (Exception ex) { res(ph, T + "-record-count", false, "exception " + ex); }

      // SQL out()/in()
      try {
        List<String> sOut = new ArrayList<>(), sIn = new ArrayList<>();
        for (String vt : new String[] { "A", "B" })
          try (ResultSet rs = db.query("sql", "SELECT id, out('" + T + "').id AS o, in('" + T + "').id AS i FROM " + vt)) {
            while (rs.hasNext()) {
              Result r = rs.next();
              Object idv = r.getProperty("id");
              int vi = ((Number) idv).intValue();
              Object o = r.getProperty("o"), i = r.getProperty("i");
              if (o instanceof Collection) for (Object x : (Collection<?>) o) sOut.add(vi + ">" + ((Number) x).intValue());
              if (i instanceof Collection) for (Object x : (Collection<?>) i) sIn.add(((Number) x).intValue() + ">" + vi);
            }
          }
        cmp(ph, T + "-sql-out()", expOut, sOut);
        cmp(ph, T + "-sql-in()", expIn, sIn);
      } catch (Exception ex) { res(ph, T + "-sql-out/in", false, "exception " + ex); }

      // openCypher
      try {
        List<String> cy = new ArrayList<>();
        try (ResultSet rs = db.query("opencypher", "MATCH (a)-[:" + T + "]->(b) RETURN a.id AS s, b.id AS t")) {
          while (rs.hasNext()) { Result r = rs.next(); Object s = r.getProperty("s"), t2 = r.getProperty("t"); cy.add(((Number) s).intValue() + ">" + ((Number) t2).intValue()); }
        }
        cmp(ph, T + "-cypher-pairs", expOut, cy);
      } catch (Exception ex) { res(ph, T + "-cypher", false, "exception " + ex); }
    }
  }
}
