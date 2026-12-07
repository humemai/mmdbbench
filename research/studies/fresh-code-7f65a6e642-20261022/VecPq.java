// REMOVE WHEN: see run.sh. VecPq: PRs #10545 (PRODUCT PQ search + rerank option) and #10550 (INT8/BINARY build keeps quantized rows).
// Same data in 8 twin types (NONE/PRODUCT/INT8/BINARY x index-created-first / data-first). After each lifecycle phase every type is queried with
// rerank variants; checks: returned rows live, no duplicates, row count == min(k, live), exact distance for rerank>0, updated rows found at their NEW vector.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class VecPq {
  static int DIM = 32, N = 3000, K = 10;
  static Database db; static String path;
  static Random R = new Random(11);
  static class T { String name, quant; boolean first; Map<Long, float[]> live = new HashMap<>(); Map<Long, RID> rids = new HashMap<>(); }
  static List<T> types = new ArrayList<>();
  static long nextId = 0;
  static float[] rv() { float[] v = new float[DIM]; for (int i = 0; i < DIM; i++) v[i] = (float) R.nextGaussian(); return v; }
  static String meta(String q) {
    String m = "{ \"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 16, \"beamWidth\": 64";
    if (q.equals("PRODUCT")) m += ", \"quantization\": \"PRODUCT\", \"pqSubspaces\": 8, \"pqClusters\": 256";
    else if (!q.equals("NONE")) m += ", \"quantization\": \"" + q + "\"";
    return m + " }";
  }
  static void sql(String s) { try { db.command("sql", s).close(); } catch (Throwable e) { System.out.println("SQLERR " + s + " -> " + String.valueOf(e.getMessage()).split("\n")[0]); } }
  static void insertAll(T t, int n, Map<Long, float[]> data) {
    for (int i = 0; i < n; i += 500) {
      final int from = i; final int to = Math.min(n, i + 500);
      db.transaction(() -> { for (int j = from; j < to; j++) { long id = (long) j; float[] v = data.get(id); RID r = db.newVertex(t.name).set("pid", id).set("e", v).save().getIdentity(); t.live.put(id, v); t.rids.put(id, r); } });
    }
  }
  static double d2(float[] a, float[] b) { double s = 0; for (int i = 0; i < a.length; i++) { double z = a[i] - b[i]; s += z * z; } return s; }
  static String[] OPTS = { "", "{efSearch: 64}", "{efSearch: 64, rerank: 0}", "{efSearch: 64, rerank: 1}", "{efSearch: 64, rerank: 10}", "{efSearch: 64, rerank: 100000000}", "{efSearch: 64, rerank: 2147483647}", "{rerank: 3}" };
  static void check(String phase) {
    Random q = new Random(5);
    for (T t : types) {
      if (t.live.isEmpty()) continue;
      List<Long> ids = new ArrayList<>(t.live.keySet());
      for (String opt : OPTS) {
        int bad = 0, notLive = 0, dup = 0, cntBad = 0, distBad = 0, errs = 0, total = 0; double rec = 0; String err = "";
        for (int qi = 0; qi < 30; qi++) {
          float[] base = t.live.get(ids.get(q.nextInt(ids.size()))).clone(); for (int d = 0; d < DIM; d++) base[d] += (float) (q.nextGaussian() * 0.1);
          PriorityQueue<double[]> top = new PriorityQueue<>((x, y) -> Double.compare(y[0], x[0]));
          for (var e : t.live.entrySet()) { double s = d2(e.getValue(), base); if (top.size() < K) top.add(new double[] { s, e.getKey() }); else if (s < top.peek()[0]) { top.poll(); top.add(new double[] { s, e.getKey() }); } }
          Set<Long> truth = new HashSet<>(); for (double[] x : top) truth.add((long) x[1]);
          String sq = "SELECT pid, distance FROM (SELECT expand(vectorNeighbors('" + t.name + "[e]', ?, " + K + (opt.isEmpty() ? "" : ", " + opt) + ")))";
          List<Long> got = new ArrayList<>();
          try (ResultSet rs = db.query("sql", sq, (Object) base)) {
            while (rs.hasNext()) { Result r = rs.next(); Number p = r.getProperty("pid"); Number dist = r.getProperty("distance");
              if (p == null || !t.live.containsKey(p.longValue())) { notLive++; continue; }
              got.add(p.longValue());
              boolean exact = !opt.contains("rerank: 0") && (t.quant.equals("PRODUCT") || t.quant.equals("NONE")) && !opt.isEmpty() || (t.quant.equals("NONE") );
              if (exact && dist != null) { double ex = d2(t.live.get(p.longValue()), base); double dd = dist.doubleValue();
                if (Math.abs(dd - ex) > 1e-3 * Math.max(1, ex) && Math.abs(dd - Math.sqrt(ex)) > 1e-3 * Math.max(1, Math.sqrt(ex)) && Math.abs(dd*dd - ex) > 1e-3*Math.max(1,ex)) distBad++; }
            }
          } catch (Throwable e) { errs++; err = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; continue; }
          total++;
          if (new HashSet<>(got).size() != got.size()) dup++;
          if (got.size() != Math.min(K, t.live.size())) cntBad++;
          int hit = 0; for (Long g : got) if (truth.contains(g)) hit++; rec += hit / (double) K;
        }
        System.out.printf("RESULT %s %s opt=%-34s recall %.3f notLive %d dup %d cntBad %d distBad %d errs %d %s%n", phase, t.name, opt, total == 0 ? 0 : rec / total, notLive, dup, cntBad, distBad, errs, err);
      }
    }
  }
  public static void main(String[] a) throws Exception {
    path = a[0]; if (a.length > 1) N = Integer.parseInt(a[1]);
    DatabaseFactory f = new DatabaseFactory(path); db = f.create();
    String[] quants = { "NONE", "PRODUCT", "INT8", "BINARY" };
    Map<Long, float[]> data = new HashMap<>(); for (long i = 0; i < N; i++) data.put(i, rv()); nextId = N;
    for (String qn : quants) for (boolean first : new boolean[] { true, false }) {
      T t = new T(); t.quant = qn; t.first = first; t.name = "P_" + qn + (first ? "_f" : "_d"); types.add(t);
      var vt = db.getSchema().createVertexType(t.name); vt.createProperty("pid", com.arcadedb.schema.Type.LONG); vt.createProperty("e", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
      String idx = "CREATE INDEX ON " + t.name + " (e) LSM_VECTOR METADATA " + meta(qn);
      if (first) { sql(idx); insertAll(t, N, data); } else { insertAll(t, N, data); sql(idx); }
    }
    check("load");
    // deletes 30%
    for (T t : types) { List<Long> ids = new ArrayList<>(t.live.keySet()); Collections.shuffle(ids, new Random(3)); List<Long> del = ids.subList(0, N * 3 / 10);
      for (int i = 0; i < del.size(); i += 500) { final List<Long> part = del.subList(i, Math.min(del.size(), i + 500)); db.transaction(() -> { for (Long id : part) { t.rids.get(id).asVertex().delete(); t.live.remove(id); t.rids.remove(id); } }); } }
    check("del30");
    // updates 20% of live to new random vectors; remember old
    Map<String, Map<Long, float[]>> oldv = new HashMap<>();
    for (T t : types) { List<Long> ids = new ArrayList<>(t.live.keySet()); Collections.shuffle(ids, new Random(4)); List<Long> up = ids.subList(0, 400); Map<Long, float[]> om = new HashMap<>(); oldv.put(t.name, om); Random ur = new Random(9);
      for (int i = 0; i < up.size(); i += 200) { final List<Long> part = up.subList(i, Math.min(up.size(), i + 200)); db.transaction(() -> { for (Long id : part) { float[] nv = new float[DIM]; for (int d = 0; d < DIM; d++) nv[d] = (float) (ur.nextGaussian() * 1.0); om.put(id, t.live.get(id)); db.lookupByRID(t.rids.get(id), true).asVertex().modify().set("e", nv).save(); t.live.put(id, nv); } }); } }
    check("upd400");
    updateCheck("upd400", oldv);
    // insert 500 more
    for (T t : types) { Map<Long, float[]> nd = new HashMap<>(); Random ir = new Random(21); for (int i = 0; i < 500; i++) { float[] v = new float[DIM]; for (int d = 0; d < DIM; d++) v[d] = (float) ir.nextGaussian(); nd.put(nextId + i, v); }
      for (int i = 0; i < 500; i += 250) { final int from = i; db.transaction(() -> { for (int j = from; j < from + 250; j++) { long id = nextId + j; RID r = db.newVertex(t.name).set("pid", id).set("e", nd.get(id)).save().getIdentity(); t.live.put(id, nd.get(id)); t.rids.put(id, r); } }); } }
    nextId += 500;
    check("ins500");
    // reopen
    db.close(); db = f.open();
    check("reopen");
    updateCheck("reopen", oldv);
    for (T t : types) sql("REBUILD INDEX `" + t.name + "[e]`");
    check("rebuild");
    updateCheck("rebuild", oldv);
    db.close(); db = f.open();
    check("rebuild-reopen");
    // edge inputs
    for (T t : types) {
      String[] qs = { "null", "[]", "[1,2,3]", "zero", "nan", "inf" };
      for (String qq : qs) {
        Object qv = switch (qq) { case "null" -> null; case "[]" -> new float[0]; case "[1,2,3]" -> new float[] { 1, 2, 3 }; case "zero" -> new float[DIM]; case "nan" -> { float[] v = new float[DIM]; Arrays.fill(v, Float.NaN); yield v; } default -> { float[] v = new float[DIM]; Arrays.fill(v, Float.POSITIVE_INFINITY); yield v; } };
        for (String opt : new String[] { "", "{rerank: -1}", "{rerank: 'abc'}", "{rerank: 2.5}" }) {
          String r;
          try (ResultSet rs = db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors('" + t.name + "[e]', ?, 5" + (opt.isEmpty() ? "" : ", " + opt) + ")))", qv)) { int c = 0; while (rs.hasNext()) { rs.next(); c++; } r = "rows=" + c; }
          catch (Throwable e) { r = "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
          System.out.println("EDGE " + t.name + " q=" + qq + " opt=" + opt + " -> " + r);
        }
      }
      for (int k : new int[] { 0, -1, 1, 100000, 2147483647 }) {
        String r;
        try (ResultSet rs = db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors('" + t.name + "[e]', ?, " + k + ")))", (Object) new float[DIM])) { int c = 0; while (rs.hasNext()) { rs.next(); c++; } r = "rows=" + c + " live=" + t.live.size(); }
        catch (Throwable e) { r = "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
        System.out.println("EDGE " + t.name + " k=" + k + " -> " + r);
      }
      // wrong-dim / null insert
      String r1;
      try { db.transaction(() -> db.newVertex(t.name).set("pid", 999999L).set("e", new float[] { 1, 2 }).save()); r1 = "accepted"; } catch (Throwable e) { r1 = "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
      System.out.println("EDGE " + t.name + " insert-wrongdim -> " + r1);
      try { db.transaction(() -> db.newVertex(t.name).set("pid", 999998L).save()); r1 = "accepted"; } catch (Throwable e) { r1 = "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
      System.out.println("EDGE " + t.name + " insert-nullvec -> " + r1);
      try { db.transaction(() -> db.newVertex(t.name).set("pid", 999997L).set("e", new float[DIM]).save()); r1 = "accepted"; } catch (Throwable e) { r1 = "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
      System.out.println("EDGE " + t.name + " insert-zerovec -> " + r1);
    }
    // delete all but 5, then k > live
    for (T t : types) { List<Long> ids = new ArrayList<>(t.live.keySet()); Collections.sort(ids); List<Long> del = ids.subList(5, ids.size());
      for (int i = 0; i < del.size(); i += 500) { final List<Long> part = del.subList(i, Math.min(del.size(), i + 500)); db.transaction(() -> { for (Long id : part) { db.lookupByRID(t.rids.get(id), true).asVertex().delete(); t.live.remove(id); t.rids.remove(id); } }); }
      t.live.remove(999999L); }
    check("keep5");
    db.close(); System.out.println("DONE"); System.exit(0);
  }
  static void updateCheck(String phase, Map<String, Map<Long, float[]>> oldv) {
    for (T t : types) { Map<Long, float[]> om = oldv.get(t.name); int newHit = 0, stale = 0, n = 0;
      for (var e : om.entrySet()) { if (!t.live.containsKey(e.getKey())) continue; n++; float[] nv = t.live.get(e.getKey());
        try (ResultSet rs = db.query("sql", "SELECT pid, distance FROM (SELECT expand(vectorNeighbors('" + t.name + "[e]', ?, 10, {efSearch: 64})))", (Object) nv)) { while (rs.hasNext()) { Result r = rs.next(); if (((Number) r.getProperty("pid")).longValue() == e.getKey()) { newHit++; break; } } }
        try (ResultSet rs = db.query("sql", "SELECT pid, distance FROM (SELECT expand(vectorNeighbors('" + t.name + "[e]', ?, 10, {efSearch: 64, rerank: 10})))", (Object) e.getValue())) { while (rs.hasNext()) { Result r = rs.next(); if (((Number) r.getProperty("pid")).longValue() == e.getKey() && ((Number) r.getProperty("distance")).doubleValue() < 1e-3) { stale++; break; } } } }
      System.out.printf("UPD %s %s n %d foundAtNewVector %d staleAtOldVector %d%n", phase, t.name, n, newHit, stale); }
  }
}
