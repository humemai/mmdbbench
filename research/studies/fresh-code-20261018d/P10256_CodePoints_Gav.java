// REMOVE WHEN: candidates filed or dropped. PR 10256: SQL string methods count code points (length/left/right/substring/indexOf/lastIndexOf/charAt), LIKE/ILIKE '_', ORDER BY/DISTINCT, and GAV commit order under 2 writer threads. Oracles: plain Java code-point arrays; records.
import com.arcadedb.database.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.regex.*;
import com.arcadedb.graph.*;

public class P10256_CodePoints_Gav {
  static Database db; static int bad = 0, total = 0;
  static void res(String name, Object exp, Object got) {
    total++; boolean ok = Objects.equals(String.valueOf(exp), String.valueOf(got)); if (!ok) bad++;
    System.out.println("RESULT " + name + " | " + exp + " | " + got + " | " + (ok ? "ok" : "BAD"));
  }
  static String esc(String s) { StringBuilder b = new StringBuilder(); for (char c : s.toCharArray()) b.append(c < 32 || c > 126 ? String.format("\\u%04x", (int) c) : "" + c); return b.toString(); }
  static String quote(String s) { return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"; }
  static int[] cps(String s) { return s.codePoints().toArray(); }
  static String str(int[] a, int from, int to) { return new String(a, from, to - from); }

  // oracle
  static int oLen(String s) { return cps(s).length; }
  static String oLeft(String s, int n) { int[] a = cps(s); n = Math.max(0, n); return str(a, 0, Math.min(n, a.length)); }
  static String oRight(String s, int n) { int[] a = cps(s); n = Math.max(0, n); return str(a, Math.max(0, a.length - n), a.length); }
  static String oSub1(String s, int f) { int[] a = cps(s); f = Math.max(0, f); return f >= a.length ? "" : str(a, f, a.length); }
  static String oSub2(String s, int f, int t) { int[] a = cps(s); f = Math.max(0, f); t = Math.min(t, a.length); return t <= f ? "" : str(a, f, t); }
  static String oChar(String s, int i) { int[] a = cps(s); return i < 0 || i >= a.length ? "null" : str(a, i, i + 1); }
  static boolean matchAt(int[] a, int[] n, int i) { for (int k = 0; k < n.length; k++) if (a[i + k] != n[k]) return false; return true; }
  static int oIdx(String s, String f, int start) {
    int[] a = cps(s), n = cps(f); start = Math.max(0, start);
    if (n.length == 0) return Math.min(start, a.length);
    for (int i = start; i + n.length <= a.length; i++) if (matchAt(a, n, i)) return i;
    return -1;
  }
  static int oLast(String s, String f, int from) {
    int[] a = cps(s), n = cps(f); if (from < 0) return -1;
    if (n.length == 0) return Math.min(from, a.length);
    for (int i = Math.min(from, a.length - n.length); i >= 0; i--) if (matchAt(a, n, i)) return i;
    return -1;
  }
  static String[] rowQuery(String q, Object... p) { try (var rs = db.query("sql", q, p)) { var r = rs.next(); return null; } catch (Exception e) { return new String[]{"EXC " + e.getClass().getSimpleName()}; } }
  static List<List<Object>> table(String q) {
    List<List<Object>> out = new ArrayList<>();
    try (var rs = db.query("sql", q)) { while (rs.hasNext()) { var r = rs.next(); List<Object> row = new ArrayList<>(); for (String n : r.getPropertyNames()) row.add(r.getProperty(n)); out.add(row); } }
    catch (Exception e) { List<Object> row = new ArrayList<>(); row.add("EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ")); out.add(row); }
    return out;
  }
  static void ddl(String s) { try { db.command("sql", s).close(); } catch (Exception e) { System.out.println("INFO ddl `" + s + "` EXC " + e.getMessage()); } }

  static String[] STR = { "", "a", "abc", "😀", "a😀b", "😀😀😀", "é", "á😀́x",
    "日本語", "😀a😀a", "👨‍👩‍👧", "x😀😁y😀", "𝕏z𝕏", "｡😀" };
  static String[] LONE = {};
  static String[] NEEDLES = { "a", "😀", "́", "b", "", "😀a", "😁", "x" };
  static int[] NS = { -1, 0, 1, 2, 3, 6 };

  public static void main(String[] args) throws Exception {
    DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    ddl("CREATE DOCUMENT TYPE T"); ddl("CREATE PROPERTY T.id INTEGER"); ddl("CREATE PROPERTY T.s STRING");
    List<String> all = new ArrayList<>(Arrays.asList(STR)); all.addAll(Arrays.asList(LONE));
    db.transaction(() -> { for (int i = 0; i < all.size(); i++) { var d = db.newDocument("T"); d.set("id", i); d.set("s", all.get(i)); d.save(); } });
    // methods
    for (int i = 0; i < all.size(); i++) {
      String orig = all.get(i);
      String s; try (var rs = db.query("sql", "SELECT s FROM T WHERE id = " + i)) { s = rs.next().getProperty("s"); }
      boolean lone = i >= STR.length;
      String pre = (lone ? "lone " : "") + "s=" + esc(orig) + (s.equals(orig) ? "" : "(stored " + esc(s) + ")") + " ";
      List<String> cols = new ArrayList<>(); List<Object> exps = new ArrayList<>(); List<String> names = new ArrayList<>();
      cols.add("s.length()"); exps.add(oLen(s)); names.add("length");
      for (int n : NS) {
        cols.add("s.left(" + n + ")"); exps.add(oLeft(s, n)); names.add("left(" + n + ")");
        cols.add("s.right(" + n + ")"); exps.add(oRight(s, n)); names.add("right(" + n + ")");
        cols.add("s.substring(" + n + ")"); exps.add(oSub1(s, n)); names.add("substring(" + n + ")");
        for (int m : new int[]{0, 2, 4, 9}) { cols.add("s.substring(" + n + "," + m + ")"); exps.add(oSub2(s, n, m)); names.add("substring(" + n + "," + m + ")"); }
        cols.add("s.charAt(" + n + ")"); exps.add(oChar(s, n)); names.add("charAt(" + n + ")");
        for (String nd : NEEDLES) {
          cols.add("s.indexOf(" + quote(nd) + "," + n + ")"); exps.add(oIdx(s, nd, n)); names.add("indexOf(" + esc(nd) + "," + n + ")");
          cols.add("s.lastIndexOf(" + quote(nd) + "," + n + ")"); exps.add(oLast(s, nd, n)); names.add("lastIndexOf(" + esc(nd) + "," + n + ")");
        }
      }
      for (String nd : NEEDLES) {
        cols.add("s.indexOf(" + quote(nd) + ")"); exps.add(oIdx(s, nd, 0)); names.add("indexOf(" + esc(nd) + ")");
        cols.add("s.lastIndexOf(" + quote(nd) + ")"); exps.add(oLast(s, nd, Integer.MAX_VALUE)); names.add("lastIndexOf(" + esc(nd) + ")");
        cols.add("s.replace(" + quote(nd) + ",'#')"); exps.add(nd.isEmpty() ? "SKIP" : s.replace(nd, "#")); names.add("CONTROL replace(" + esc(nd) + ")");
      }
      cols.add("s.trim()"); exps.add(s.strip().equals(s.trim()) ? s.trim() : s.trim()); names.add("CONTROL trim");
      // one projection per query so an EXC isolates the column
      for (int k = 0; k < cols.size(); k++) {
        if ("SKIP".equals(String.valueOf(exps.get(k)))) continue;
        var t = table("SELECT " + cols.get(k) + " AS r FROM T WHERE id = " + i);
        Object got = t.isEmpty() ? "empty" : t.get(0).get(0);
        res(pre + names.get(k), esc(String.valueOf(exps.get(k))), esc(String.valueOf(got)));
      }
      // format control: Java String.format
      var t = table("SELECT format('[%s|%8s|%-8s]', s, s, s) AS r FROM T WHERE id = " + i);
      res("CONTROL " + pre + "format", esc(String.format("[%s|%8s|%-8s]", s, s, s)), esc(String.valueOf(t.get(0).get(0))));
    }
    // LIKE / ILIKE with and without index
    String[] pats = { "_", "__", "a_b", "%_%", "_😀", "😀_", "a_", "%😀%", "_a%", "x_y%", "%́", "_́", "😀_😀%", "___" };
    List<String> clean = Arrays.asList(STR);
    for (int round = 0; round < 2; round++) {
      String tag = round == 0 ? "noindex" : "index";
      if (round == 1) { ddl("CREATE INDEX ON T (s) NOTUNIQUE"); }
      for (String op : new String[]{"LIKE", "ILIKE"}) for (String p : pats) {
        StringBuilder rx = new StringBuilder();
        for (int cp : cps(p)) { if (cp == '_') rx.append("."); else if (cp == '%') rx.append(".*"); else rx.append(Pattern.quote(new String(Character.toChars(cp)))); }
        Pattern pt = Pattern.compile(rx.toString(), Pattern.DOTALL | (op.equals("ILIKE") ? Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE : 0));
        TreeSet<Integer> exp = new TreeSet<>(); for (int i = 0; i < STR.length; i++) if (pt.matcher(STR[i]).matches()) exp.add(i);
        TreeSet<Object> got = new TreeSet<>(); String q = "SELECT id FROM T WHERE id < " + STR.length + " AND s " + op + " " + quote(p.replace('_', '?'));
        for (var r : table(q)) got.add(r.get(0));
        res(tag + " " + op + " " + esc(p), exp, got.toString().startsWith("[EXC") ? got : got);
      }
      for (String op : new String[]{"LIKE", "ILIKE"}) { var lt = table("SELECT count(*) AS c FROM T WHERE id < " + STR.length + " AND s " + op + " '_'"); res(tag + " " + op + " literal underscore pattern matches nothing (info on wildcard)", 0L, lt.get(0).get(0)); }
      // ORDER BY / DISTINCT
      List<String> sorted = new ArrayList<>(clean); sorted.sort((x, y) -> Arrays.compare(cps(x), cps(y)));
      List<Object> got = new ArrayList<>(); for (var r : table("SELECT s FROM T WHERE id < " + STR.length + " ORDER BY s")) got.add(esc(String.valueOf(r.get(0))));
      List<String> e = new ArrayList<>(); for (String x : sorted) e.add(esc(x));
      res(tag + " ORDER BY s (code-point order)", e, got);
      List<String> sortedCp = new ArrayList<>(clean); sortedCp.sort((x, y) -> { int[] a = cps(x), b = cps(y); return Arrays.compare(a, b); });
      List<String> ecp = new ArrayList<>(); for (String x : sortedCp) ecp.add(esc(x));
      System.out.println("INFO " + tag + " ORDER BY s: order equals code-point order? " + ecp.equals(got) + " ; equals UTF-16 order? " + e.equals(got));
      got = new ArrayList<>(); for (var r : table("SELECT s FROM T WHERE id < " + STR.length + " ORDER BY s DESC")) got.add(esc(String.valueOf(r.get(0))));
      List<String> er = new ArrayList<>(e); Collections.reverse(er);
      res(tag + " ORDER BY s DESC is reverse of ASC answer", er, got);
      // duplicates: insert every string twice more
      if (round == 0) db.transaction(() -> { for (int r2 = 0; r2 < 2; r2++) for (int i = 0; i < STR.length; i++) { var d = db.newDocument("T"); d.set("id", 1000 + r2 * 100 + i); d.set("s", STR[i]); d.save(); } });
      Set<String> distinct = new TreeSet<>(clean);
      TreeSet<String> gd = new TreeSet<>(); for (var r : table("SELECT DISTINCT s FROM T WHERE id < 2000 AND (id < " + STR.length + " OR id >= 1000)")) gd.add(esc(String.valueOf(r.get(0))));
      TreeSet<String> ed = new TreeSet<>(); for (String x : distinct) ed.add(esc(x));
      res(tag + " DISTINCT s", ed, gd);
      var cnt = table("SELECT count(*) AS c FROM (SELECT DISTINCT s FROM T WHERE id < " + STR.length + " OR id >= 1000)");
      res(tag + " count of DISTINCT s", distinct.size(), cnt.get(0).get(0));
      var grp = table("SELECT s, count(*) AS c FROM T WHERE id < " + STR.length + " OR id >= 1000 GROUP BY s ORDER BY s");
      Map<String, Long> eg = new TreeMap<>(); for (String x : clean) eg.merge(esc(x), 3L, Long::sum);
      Map<String, Object> gg = new TreeMap<>(); for (var r : grp) gg.put(esc(String.valueOf(r.get(0))), ((Number) r.get(1)).longValue());
      res(tag + " GROUP BY s counts", eg, gg);
      TreeSet<Object> dl = new TreeSet<>(); for (var r : table("SELECT DISTINCT s.length() AS l FROM T WHERE id < " + STR.length)) dl.add(r.get(0));
      TreeSet<Object> edl = new TreeSet<>(); for (String x : clean) edl.add(oLen(x));
      res(tag + " DISTINCT s.length()", edl, dl);
      List<Object> ol = new ArrayList<>(); for (var r : table("SELECT id, s.length() AS l FROM T WHERE id < " + STR.length + " ORDER BY l, id")) ol.add(r.get(0) + ":" + r.get(1));
      List<String> eol = new ArrayList<>(); List<Integer> ids = new ArrayList<>(); for (int i = 0; i < STR.length; i++) ids.add(i);
      ids.sort(Comparator.<Integer>comparingInt(i -> oLen(STR[i])).thenComparingInt(i -> i)); for (int i : ids) eol.add(i + ":" + oLen(STR[i]));
      res(tag + " ORDER BY s.length(), id", eol, ol);
      var wl = table("SELECT count(*) AS c FROM T WHERE id < " + STR.length + " AND s.length() = 1");
      long ew = 0; for (String x : clean) if (oLen(x) == 1) ew++;
      res(tag + " WHERE s.length() = 1 count", ew, wl.get(0).get(0));
    }
    db.close();
    gav(f, args[0]);
    System.out.println("SUMMARY total=" + total + " bad=" + bad);
  }

  // ---- GAV commit order
  static void gav(DatabaseFactory f, String base) throws Exception {
    for (String mode : new String[]{"SYNCHRONOUS", "ASYNCHRONOUS"}) for (long seed0 = 21; seed0 < 24; seed0++) { final long seed = seed0;

      DatabaseFactory gf = new DatabaseFactory(base + "-gav-" + mode + seed);
      if (gf.exists()) gf.open().drop();
      Database g = gf.create();
      db = g;
      ddl("CREATE VERTEX TYPE V"); ddl("CREATE VERTEX TYPE W EXTENDS V"); ddl("CREATE EDGE TYPE E"); ddl("CREATE PROPERTY V.id INTEGER"); ddl("CREATE PROPERTY V.flag INTEGER");
      final int NV = 40; final List<RID> vs = Collections.synchronizedList(new ArrayList<>()); Random br = new Random(seed);
      g.transaction(() -> { for (int i = 0; i < NV; i++) vs.add(g.newVertex(i % 3 == 0 ? "W" : "V").set("id", i).set("flag", br.nextInt(2)).save().getIdentity()); });
      ddl("CREATE GRAPH ANALYTICAL VIEW gv VERTEX TYPES (V, W) EDGE TYPES (E) PROPERTIES (flag) UPDATE MODE " + mode);
      awaitReady();
      final List<RID> shared = Collections.synchronizedList(new ArrayList<>());
      ExecutorService ex = Executors.newFixedThreadPool(2); List<Future<Integer>> fu = new ArrayList<>();
      for (int t = 0; t < 2; t++) { final int th = t; fu.add(ex.submit(() -> {
        Random r = new Random(seed * 7 + th); int gave = 0;
        for (int c = 0; c < 200; c++) {
          boolean done = false;
          for (int att = 0; att < 30 && !done; att++) {
            List<RID> made = new ArrayList<>(), gone = new ArrayList<>();
            try {
              g.begin();
              int ops = 1 + r.nextInt(5);
              for (int o = 0; o < ops; o++) {
                int code = r.nextInt(8);
                if (code < 4) { RID a = vs.get(r.nextInt(NV)), b = vs.get(r.nextInt(NV)); made.add(a.asVertex().newEdge("E", b.asVertex()).save().getIdentity()); }
                else if (code < 7) { RID e; synchronized (shared) { e = shared.isEmpty() ? null : shared.get(r.nextInt(shared.size())); } if (e != null && !gone.contains(e)) { gone.add(e); e.asEdge().delete(); } }
                else vs.get(r.nextInt(NV)).asVertex().modify().set("flag", r.nextInt(2)).save();
              }
              g.commit(); done = true;
              synchronized (shared) { shared.addAll(made); shared.removeAll(gone); }
            } catch (Exception e) { if (g.isTransactionActive()) g.rollback(); }
          }
          if (!done) gave++;
        }
        return gave; })); }
      int gaveUp = 0; for (var x : fu) gaveUp += x.get(5, TimeUnit.MINUTES); ex.shutdown();
      awaitReady();
      String tag = "GAV " + mode + " seed " + seed + " "; final int badBefore = bad;
      System.out.println("INFO " + tag + "gave up commits: " + gaveUp);
      var recE = table("SELECT count(*) AS c FROM E").get(0).get(0);
      var viewE = table2("MATCH (a:V)-[:E]->(b:V) RETURN count(*) AS c").get(0).get(0);
      res(tag + "edge count view vs records", recE, viewE);
      Map<Object, Object> recDeg = new TreeMap<>(), viewDeg = new TreeMap<>(), recIn = new TreeMap<>(), viewIn = new TreeMap<>();
      for (var r : table("SELECT id, outE('E').size() AS d, inE('E').size() AS i FROM V")) { recDeg.put(r.get(0), r.get(1)); recIn.put(r.get(0), r.get(2)); }
      for (var r : table2("MATCH (a:V) OPTIONAL MATCH (a)-[:E]->(b) RETURN a.id AS id, count(b) AS d")) viewDeg.put(r.get(0), ((Number) r.get(1)).intValue());
      for (var r : table2("MATCH (a:V) OPTIONAL MATCH (a)<-[:E]-(b) RETURN a.id AS id, count(b) AS d")) viewIn.put(r.get(0), ((Number) r.get(1)).intValue());
      Map<Object, Object> rd = new TreeMap<>(); for (var en : recDeg.entrySet()) rd.put(en.getKey(), ((Number) en.getValue()).intValue());
      Map<Object, Object> ri = new TreeMap<>(); for (var en : recIn.entrySet()) ri.put(en.getKey(), ((Number) en.getValue()).intValue());
      res(tag + "out-degree per vertex", rd, viewDeg); res(tag + "in-degree per vertex", ri, viewIn);
      long ef = 0, loops = 0; for (var it = g.iterateType("E", true); it.hasNext();) { Edge e = it.next().asEdge(); if (((Number) e.getInVertex().asVertex().get("flag")).intValue() == 1) ef++; if (e.getIn().equals(e.getOut())) loops++; }
      res(tag + "edges into flag=1 (view)", ef, table2("MATCH (a:V)-[:E]->(b:V) WHERE b.flag = 1 RETURN count(*) AS c").get(0).get(0));
      res(tag + "2-hop count (view; minus self-loops for relationship uniqueness)", twoHop() - loops, table2("MATCH (a:V)-[:E]->(b:V)-[:E]->(c:V) RETURN count(*) AS c").get(0).get(0));
      if (bad > badBefore) {
        String recs = "records edges=" + recE + " 2hop=" + (twoHop() - loops);
        System.out.println("INFO " + tag + "MISMATCH " + recs + " ; view now " + viewCounts());
        try { Thread.sleep(3000); } catch (InterruptedException ie) { }
        System.out.println("INFO " + tag + "view after 3s " + viewCounts());
        ddl("DROP GRAPH ANALYTICAL VIEW gv"); System.out.println("INFO " + tag + "no view " + viewCounts());
        ddl("CREATE GRAPH ANALYTICAL VIEW gv VERTEX TYPES (V, W) EDGE TYPES (E) PROPERTIES (flag) UPDATE MODE SYNCHRONOUS"); awaitReady();
        System.out.println("INFO " + tag + "fresh view " + viewCounts());
      }
      g.close();
    }
  }
  static String viewCounts() { return "edges=" + table2("MATCH (a:V)-[:E]->(b:V) RETURN count(*) AS c").get(0).get(0) + " 2hop=" + table2("MATCH (a:V)-[:E]->(b:V)-[:E]->(c:V) RETURN count(*) AS c").get(0).get(0); }
  static long twoHop() { long n = 0; for (var r : table("SELECT outE('E').size() AS o, inE('E').size() AS i FROM V")) n += ((Number) r.get(0)).longValue() * ((Number) r.get(1)).longValue(); return n; }
  static List<List<Object>> table2(String q) {
    List<List<Object>> out = new ArrayList<>();
    try (var rs = db.query("opencypher", q)) { while (rs.hasNext()) { var r = rs.next(); List<Object> row = new ArrayList<>(); for (String n : r.getPropertyNames()) row.add(r.getProperty(n)); out.add(row); } }
    catch (Exception e) { List<Object> row = new ArrayList<>(); row.add("EXC " + e.getClass().getSimpleName() + " " + e.getMessage()); out.add(row); }
    return out;
  }
  static void awaitReady() throws Exception {
    for (int i = 0; i < 300; i++) { var t = table("SELECT status FROM schema:graphAnalyticalViews WHERE name = 'gv'"); if (!t.isEmpty() && "READY".equals(String.valueOf(t.get(0).get(0)))) return; Thread.sleep(200); }
    System.out.println("INFO view not READY after 60s");
  }
}
