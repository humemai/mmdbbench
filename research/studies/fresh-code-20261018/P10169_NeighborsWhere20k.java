// REMOVE WHEN: the fresh-code-20261018 findings are filed or closed. PR 10185 / issue 10169: vector.neighbors 'where' predicate tested as the search meets candidates.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.Result;
import java.util.*;
import java.util.stream.*;

public class P10169_NeighborsWhere20k {
  static Database db; static int bad = 0; static final int N = 20000, DIM = 16, K = 10;
  static float[][] vec = new float[N][]; static String[] cat = new String[N], rare = new String[N], opt = new String[N], type = new String[N];
  static boolean[] dead = new boolean[N];
  static void sql(String s) { db.command("sql", s).close(); }
  static void line(String name, String status, String detail) { if (status.equals("BAD")) bad++; System.out.println("CASE " + name + " | " + detail + (status.equals("BAD") ? " | BAD" : "")); }
  static double cos(float[] x, float[] y) { double d = 0, nx = 0, ny = 0; for (int i = 0; i < x.length; i++) { d += x[i] * y[i]; nx += x[i] * x[i]; ny += y[i] * y[i]; } return d / (Math.sqrt(nx) * Math.sqrt(ny)); }
  static List<Integer> oracle(float[] q, java.util.function.IntPredicate p, int k) {
    return IntStream.range(0, N).filter(i -> !dead[i] && vec[i] != null && p.test(i)).boxed().sorted((a, b) -> Double.compare(cos(vec[b], q), cos(vec[a], q))).limit(k).collect(Collectors.toList());
  }
  static List<Integer> run(String q, Map<String, Object> params) {
    List<Integer> l = new ArrayList<>();
    try (var rs = db.query("sql", q, params)) { while (rs.hasNext()) { Result r = rs.next(); l.add(((Number) r.getProperty("id")).intValue()); } }
    catch (Exception e) { l.add(-1); System.out.println("INFO EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ")); }
    return l;
  }
  static void check(String name, String opts, Map<String, Object> extra, float[] q, java.util.function.IntPredicate p, int k) {
    Map<String, Object> params = new HashMap<>(extra); params.put("q", q);
    List<Integer> act = run("SELECT expand(`vector.neighbors`('Item[emb]', :q, " + k + ", " + opts + "))", params);
    List<Integer> exp = oracle(q, p, k);
    long viol = act.stream().filter(i -> i < 0 || !p.test(i) || dead[i]).count();
    Set<Integer> inter = new HashSet<>(act); inter.retainAll(exp);
    double recall = exp.isEmpty() ? 1.0 : inter.size() / (double) exp.size();
    boolean ok = viol == 0 && act.size() == exp.size() && recall >= 0.6;
    line(name, ok ? "OK" : "BAD", "size=" + act.size() + " expectedSize=" + exp.size() + " violations=" + viol + " recall=" + String.format("%.2f", recall));
  }

  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    sql("CREATE DOCUMENT TYPE Item"); sql("CREATE PROPERTY Item.id INTEGER"); sql("CREATE PROPERTY Item.n LONG"); sql("CREATE PROPERTY Item.cat STRING"); sql("CREATE PROPERTY Item.rare STRING"); sql("CREATE PROPERTY Item.opt STRING"); sql("CREATE PROPERTY Item.emb ARRAY_OF_FLOATS");
    sql("CREATE DOCUMENT TYPE Sub EXTENDS Item");
    sql("CREATE INDEX ON Item (emb) LSM_VECTOR METADATA {\"dimensions\": " + DIM + ", \"similarity\": \"COSINE\"}");
    Random rnd = new Random(10169); Map<Integer, RID> rid = new HashMap<>();
    db.transaction(() -> { for (int i = 0; i < N; i++) {
      vec[i] = new float[DIM]; for (int j = 0; j < DIM; j++) vec[i][j] = (float) rnd.nextGaussian();
      cat[i] = i % 2 == 0 ? "e" : "o"; rare[i] = i % 200 == 0 ? "r" : "x"; opt[i] = i % 3 == 0 ? "v" : null; type[i] = i % 10 == 0 ? "Sub" : "Item";
      var d = db.newDocument(type[i]).set("id", i).set("n", (long) i).set("cat", cat[i]).set("rare", rare[i]).set("emb", vec[i]); if (opt[i] != null) d.set("opt", opt[i]); d.save(); rid.put(i, d.getIdentity()); } });
    float[][] qs = new float[4][DIM]; for (float[] q : qs) for (int j = 0; j < DIM; j++) q[j] = (float) rnd.nextGaussian();
    int qi = 0;
    for (float[] q : qs) { qi++;
      check("q" + qi + " no where baseline", "{efSearch: -1}", Map.of(), q, i -> true, K);
      check("q" + qi + " map cat=e (50%)", "{where: {cat: 'e'}}", Map.of(), q, i -> cat[i].equals("e"), K);
      check("q" + qi + " map rare=r (0.5%, 20 rows)", "{where: {rare: 'r'}}", Map.of(), q, i -> rare[i].equals("r"), K);
      check("q" + qi + " map rare=r k=20", "{where: {rare: 'r'}}", Map.of(), q, i -> rare[i].equals("r"), 20);
      check("q" + qi + " cond n between 1000 and 1099 (2.5%)", "{where: 'n >= 1000 AND n < 1100'}", Map.of(), q, i -> i >= 1000 && i < 1100, K);
      check("q" + qi + " cond param :c", "{where: 'cat = :c AND rare = :r'}", Map.of("c", "o", "r", "x"), q, i -> cat[i].equals("o") && rare[i].equals("x"), K);
      check("q" + qi + " cond opt IS NULL", "{where: 'opt IS NULL'}", Map.of(), q, i -> opt[i] == null, K);
      check("q" + qi + " cond opt = 'v'", "{where: 'opt = \\'v\\''}", Map.of(), q, i -> opt[i] != null, K);
      check("q" + qi + " cond @type = 'Sub' (10%)", "{where: '@type = \\'Sub\\''}", Map.of(), q, i -> type[i].equals("Sub"), K);
      check("q" + qi + " map n=7 (one row)", "{where: {n: 7}}", Map.of(), q, i -> i == 7, K);
      check("q" + qi + " map n=7.0 (double vs long)", "{where: {n: 7.0}}", Map.of(), q, i -> i == 7, K);
      check("q" + qi + " cond n = '7' (string vs long)", "{where: 'n = \\'7\\''}", Map.of(), q, i -> i == 7, K);
      check("q" + qi + " cond NOT (cat='e') OR rare='r'", "{where: 'NOT (cat = \\'e\\') OR rare = \\'r\\''}", Map.of(), q, i -> !cat[i].equals("e") || rare[i].equals("r"), K);
      check("q" + qi + " cond id in list", "{where: 'id IN [5,17,333,901,2500,3999]'}", Map.of(), q, i -> Set.of(5, 17, 333, 901, 2500, 3999).contains(i), K);
      List<RID> scope = new ArrayList<>(); for (int i = 0; i < N; i += 7) scope.add(rid.get(i));
      check("q" + qi + " filter(every 7th) AND where cat=e", "{filter: :scope, where: {cat: 'e'}}", Map.of("scope", scope), q, i -> i % 7 == 0 && cat[i].equals("e"), K);
      check("q" + qi + " filter(every 7th) AND where rare=r (few)", "{filter: :scope, where: {rare: 'r'}}", Map.of("scope", scope), q, i -> i % 7 == 0 && rare[i].equals("r"), K);
    }
    // matches nothing / conditions on missing property
    check("map nosuch property", "{where: {nosuch: 1}}", Map.of(), qs[0], i -> false, K);
    check("cond predicate on a name that is not a property (distance < 1)", "{where: 'distance < 1'}", Map.of(), qs[0], i -> false, K);
    // maxDistance + where: every row within, count same as post filtering
    { Map<String, Object> pr = Map.of("q", qs[0]); int viol = 0, cnt = 0, cntRef = 0;
      List<Double> dists = new ArrayList<>();
      try (var rs = db.query("sql", "SELECT expand(`vector.neighbors`('Item[emb]', :q, 400, {efSearch: 400}))", pr)) { while (rs.hasNext()) { var r = rs.next(); if (cat[((Number) r.getProperty("id")).intValue()].equals("e")) dists.add(((Number) r.getProperty("distance")).doubleValue()); } }
      double md = dists.size() > 30 ? dists.get(29) : 0.5; for (double d : dists) if (d <= md) cntRef++;
      try (var rs = db.query("sql", "SELECT expand(`vector.neighbors`('Item[emb]', :q, 400, {where: {cat: 'e'}, maxDistance: " + md + "}))", pr)) { while (rs.hasNext()) { var r = rs.next(); cnt++; if (!cat[((Number) r.getProperty("id")).intValue()].equals("e") || ((Number) r.getProperty("distance")).doubleValue() > md + 1e-6) viol++; } }
      line("maxDistance + where cat=e vs unfiltered k=400 post-filtered (graph recall caveat)", viol == 0 && cnt >= cntRef * 0.8 ? "OK" : "BAD", "rows=" + cnt + " reference=" + cntRef + " violations=" + viol + " md=" + md); }
    // groupBy + where
    { List<Integer> act = run("SELECT expand(`vector.neighbors`('Item[emb]', :q, 6, {where: {cat: 'e'}, groupBy: 'rare', groupSize: 3}))", Map.of("q", qs[1]));
      long viol = act.stream().filter(i -> i < 0 || !cat[i].equals("e")).count(); Map<String, Long> g = act.stream().filter(i -> i >= 0).collect(Collectors.groupingBy(i -> rare[i], Collectors.counting()));
      line("groupBy rare + where cat=e", viol == 0 && g.values().stream().allMatch(c -> c <= 3) ? "OK" : "BAD", "rows=" + act.size() + " groups=" + g + " violations=" + viol); }
    // positional ? is refused; where as non-map refused
    { List<Integer> r = run("SELECT expand(`vector.neighbors`('Item[emb]', ?, 5, {where: 'cat = ?'}))", Map.of()); }

    // ---- transaction state: uncommitted UPDATE / DELETE / INSERT seen by 'where'
    float[] q = qs[0]; List<Integer> top = oracle(q, i -> cat[i].equals("e"), 3);
    db.begin();
    int t0 = top.get(0), t1 = top.get(1);
    sql("UPDATE Item SET cat = 'o' WHERE id = " + t0); String keep0 = cat[t0]; cat[t0] = "o";
    sql("DELETE FROM Item WHERE id = " + t1); dead[t1] = true;
    float[] near = q.clone(); for (int j = 0; j < DIM; j++) near[j] *= 1.001f; vec[N - 1] = vec[N - 1];
    // insert a brand new record nearly identical to q, cat e, id N (grow arrays by hand)
    sql("INSERT INTO Item SET id = " + N + ", n = " + N + ", cat = 'e', rare = 'x', emb = " + Arrays.toString(near));
    float[][] vec2 = Arrays.copyOf(vec, N); // oracle for tx: handle new row separately
    Map<String, Object> pr = new HashMap<>(); pr.put("q", q);
    List<Integer> act = run("SELECT expand(`vector.neighbors`('Item[emb]', :q, 5, {where: {cat: 'e'}}))", pr);
    List<Integer> exp = new ArrayList<>(); exp.add(N); exp.addAll(oracle(q, i -> cat[i].equals("e"), 4)); // new record is first (cos ~1)
    line("tx: where after UPDATE(top1 cat e->o), DELETE(top2), INSERT(new near-identical cat e) | actual=" + act + " expected=" + exp, act.equals(exp) ? "OK" : "BAD", "uncommitted state visible to where, same as SQL WHERE");
    List<Integer> actNoWhere = run("SELECT expand(`vector.neighbors`('Item[emb]', :q, 8, {}))", pr);
    System.out.println("INFO tx neighbors without where (top 8) " + actNoWhere + " (t0=" + t0 + " t1=" + t1 + ")");
    List<Integer> bySql = new ArrayList<>(); try (var rs = db.query("sql", "SELECT id FROM Item WHERE cat = 'e' AND id IN :ids", Map.of("ids", actNoWhere))) { while (rs.hasNext()) bySql.add(((Number) rs.next().getProperty("id")).intValue()); }
    System.out.println("INFO SQL filter over the no-where list: " + bySql);
    db.rollback(); cat[t0] = keep0; dead[t1] = false;
    check("after rollback map cat=e", "{where: {cat: 'e'}}", Map.of(), q, i -> cat[i].equals("e"), K);
    // committed update then query
    db.transaction(() -> sql("UPDATE Item SET cat = 'z' WHERE id = " + t0)); cat[t0] = "z";
    check("committed update top1 cat->z, where cat=e", "{where: {cat: 'e'}}", Map.of(), q, i -> cat[i].equals("e"), K);
    check("committed update, where cat=z (single row)", "{where: {cat: 'z'}}", Map.of(), q, i -> cat[i].equals("z"), K);
    System.out.println("SUMMARY bad=" + bad); db.close();
  }
}
