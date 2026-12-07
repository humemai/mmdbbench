// REMOVE WHEN: the 10258 list-grouping-key review is answered.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;
/** usage: ListKeys dbdir seedStart seedEnd. Groups / DISTINCTs shared-object keys; expected grouping computed in Java. */
public class ListKeys {
  static String norm(Object o) {
    if (o == null) return "null";
    if (o instanceof Number n) { double d = n.doubleValue(); if (o instanceof Double || o instanceof Float) { if (Double.isNaN(d)) return "NaN"; if (Double.isInfinite(d)) return d > 0 ? "inf" : "-inf"; return new BigDecimal(d).stripTrailingZeros().toPlainString().replace("-0","0").equals("0") ? "0" : new BigDecimal(d).stripTrailingZeros().toPlainString(); }
      return new BigDecimal(n.longValue()).stripTrailingZeros().toPlainString(); }
    if (o instanceof String s) return "'" + s + "'";
    if (o instanceof Boolean) return o.toString();
    if (o instanceof Collection<?> c) { StringBuilder sb = new StringBuilder("["); for (Object x : c) sb.append(norm(x)).append(','); return sb.append(']').toString(); }
    if (o instanceof Map<?,?> m) { TreeMap<String,String> t = new TreeMap<>(); for (var e : m.entrySet()) t.put(String.valueOf(e.getKey()), norm(e.getValue())); return t.toString(); }
    if (o instanceof Object[] arr) return norm(Arrays.asList(arr));
    return o.getClass().getSimpleName() + ":" + o;
  }
  static List<Object> pool(Random r) {
    List<Object> p = new ArrayList<>();
    p.add(1L); p.add(1); p.add(1.0); p.add(2.5); p.add(0.0); p.add(-0.0); p.add(Double.NaN); p.add(Double.NaN); p.add(null); p.add("a"); p.add(""); p.add(true); p.add(false);
    p.add(1L << 53); p.add((double) (1L << 53)); p.add((1L << 53) + 1);
    p.add(new ArrayList<>(List.of(1L))); p.add(new ArrayList<>(List.of(1.0))); p.add(new ArrayList<>(List.of(1))); p.add(new ArrayList<>());
    p.add(new ArrayList<>(List.of(1L, 2L))); p.add(new ArrayList<>(List.of(2L, 1L))); p.add(new ArrayList<>(Arrays.asList(1L, null))); p.add(new ArrayList<>(Arrays.asList((Object) null)));
    p.add(new ArrayList<>(List.of(List.of(1L), List.of(2L)))); p.add(new ArrayList<>(List.of(List.of(1.0), List.of(2L)))); p.add(new ArrayList<>(List.of(Double.NaN)));
    p.add(new ArrayList<>(List.of(0.0))); p.add(new ArrayList<>(List.of(-0.0))); p.add(new ArrayList<>(List.of("a", 1L)));
    p.add(new LinkedHashMap<>(Map.of("a", 1L))); p.add(new LinkedHashMap<>(Map.of("a", 1.0))); p.add(new LinkedHashMap<>(Map.of("a", List.of(1L)))); p.add(new LinkedHashMap<>(Map.of("a", 1L, "b", 2L))); p.add(new LinkedHashMap<>());
    p.add(new ArrayList<>(List.of(Map.of("a", 1L)))); p.add(new ArrayList<>(List.of(Map.of("a", 1.0))));
    return p;
  }
  static Database db;
  static List<Map<String,Object>> rows;
  static List<String> engine(String q) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q, Map.of("rows", rows))) {
      while (rs.hasNext()) { Result x = rs.next(); StringBuilder sb = new StringBuilder(); for (String k : new TreeSet<>(x.getPropertyNames())) sb.append(k).append('=').append(norm(x.getProperty(k))).append(';'); out.add(sb.toString()); }
    } catch (Throwable t) { out.add("ERR " + t); }
    Collections.sort(out); return out;
  }
  static String key(Object... os) { StringBuilder sb = new StringBuilder(); for (Object o : os) sb.append(norm(o)).append('|'); return sb.toString(); }
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    int s0 = Integer.parseInt(a[1]), s1 = Integer.parseInt(a[2]); long total = 0, bad = 0;
    System.out.println("java=" + System.getProperty("java.version"));
    for (int seed = s0; seed < s1; seed++) {
      Random r = new Random(seed); List<Object> pool = pool(r);
      int nrows = seed % 4 == 3 ? 30000 : 40 + r.nextInt(200);
      rows = new ArrayList<>();
      while (rows.size() < nrows) { Object k = pool.get(r.nextInt(pool.size())), v = pool.get(r.nextInt(pool.size())); int run = 1 + r.nextInt(r.nextBoolean() ? 1 : 8);
        for (int i = 0; i < run && rows.size() < nrows; i++) { Map<String,Object> m = new HashMap<>(); m.put("k", k); m.put("v", r.nextInt(3) == 0 ? pool.get(r.nextInt(pool.size())) : v); rows.add(m); } }
      // expected
      Map<String,Integer> gk = new TreeMap<>(), gkv = new TreeMap<>(); Map<String, Set<String>> dv = new TreeMap<>();
      for (var m : rows) { gk.merge(norm(m.get("k")), 1, Integer::sum); gkv.merge(key(m.get("k"), m.get("v")), 1, Integer::sum); { var set = dv.computeIfAbsent(norm(m.get("k")), z -> new TreeSet<>()); if (m.get("v") != null) set.add(norm(m.get("v"))); } }
      Map<String, Set<String>> checks = new LinkedHashMap<>();
      List<String> eA = new ArrayList<>(); for (var e : gk.entrySet()) eA.add("k=" + e.getKey() + ";n=" + e.getValue() + ";"); Collections.sort(eA);
      List<String> eC = new ArrayList<>(); for (var e : gk.keySet()) eC.add("k=" + e + ";"); Collections.sort(eC);
      List<String> eB = new ArrayList<>(), eD = new ArrayList<>(); for (var e : gkv.entrySet()) { String[] kv = e.getKey().split("\\|(?=[^|]*\\|$)"); }
      // build B/D via parallel structure
      Map<String,Object[]> reps = new HashMap<>(); Map<String,Integer> cnt = new HashMap<>();
      for (var m : rows) { String kk = norm(m.get("k")) , vv = norm(m.get("v")); String id = kk + "\u0001" + vv; cnt.merge(id, 1, Integer::sum); reps.put(id, new String[]{kk, vv}); }
      for (var e : cnt.entrySet()) { String[] kv = (String[]) reps.get(e.getKey()); eB.add("k=" + kv[0] + ";n=" + e.getValue() + ";v=" + kv[1] + ";"); eD.add("k=" + kv[0] + ";v=" + kv[1] + ";"); }
      Collections.sort(eB); Collections.sort(eD);
      List<String> eE = List.of("n=" + cnt.size() + ";");
      List<String> eG = new ArrayList<>(); for (var e : dv.entrySet()) eG.add("c=" + e.getValue().size() + ";k=" + e.getKey() + ";"); Collections.sort(eG);
      Object[][] cases = {
        {"A", "UNWIND $rows AS r RETURN r.k AS k, count(*) AS n", eA},
        {"B", "UNWIND $rows AS r RETURN r.k AS k, r.v AS v, count(*) AS n", eB},
        {"C", "UNWIND $rows AS r RETURN DISTINCT r.k AS k", eC},
        {"D", "UNWIND $rows AS r RETURN DISTINCT r.k AS k, r.v AS v", eD},
        {"E", "UNWIND $rows AS r WITH DISTINCT r.k AS k, r.v AS v RETURN count(*) AS n", eE},
        {"F", "UNWIND $rows AS r WITH r.k AS k, count(*) AS n RETURN k, n", eA},
        {"G", "UNWIND $rows AS r WITH r.k AS k, r.v AS v RETURN k, count(DISTINCT v) AS c", eG},
        {"H", "UNWIND $rows AS r WITH r.k AS k, r.v AS v WITH k, collect(DISTINCT v) AS l RETURN k, size(l) AS c", eG},
        {"I", "UNWIND $rows AS r WITH r.k AS k, r.v AS v WITH k, v, count(*) AS n WITH k, collect(v) AS l RETURN k, size(l) AS c", eG},
      };
      for (Object[] c : cases) {
        List<String> got = engine((String) c[1]); @SuppressWarnings("unchecked") List<String> exp = (List<String>) c[2];
        // G/H/I: c is count of distinct v per k: normalise column order
        if (c[0].equals("G") || c[0].equals("H") || c[0].equals("I")) { List<String> g2 = new ArrayList<>(); for (String s : got) { g2.add(s); } got = g2; }
        total++; boolean ok = got.equals(exp); if (!ok) bad++;
        System.out.println((ok ? "ok " : "MISMATCH ") + "seed=" + seed + " rows=" + nrows + " case=" + c[0] + " | " + c[1] + (ok ? "" : "\n    got=" + abbreviate(got) + "\n    exp=" + abbreviate(exp)));
      }
    }
    System.out.println("TOTAL cases=" + total + " mismatches=" + bad);
    db.drop();
  }
  static String abbreviate(List<String> l) { String s = l.toString(); return s.length() > 1500 ? s.substring(0, 1500) + "..." : s; }
}
