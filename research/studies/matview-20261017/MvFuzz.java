import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import java.io.File;
import java.util.*;

public class MvFuzz {
  record V(String name, String sql, String direct, boolean ordered) {}
  static Database db;
  static DatabaseFactory f;
  static Random rnd;
  static String path;
  static int nextId = 0;
  static int mismatches = 0;
  static boolean NOSUB = System.getenv("NOSUB") != null && !System.getenv("NOSUB").isEmpty();
  static String tn(String t) { return NOSUB ? "Item" : t; }
  static final String[] GRP = {"a","b","c","d","e","f"};

  static List<V> views = List.of(
    new V("V_proj", "SELECT id, grp, v FROM Item WHERE v > 50", null, false),
    new V("V_grp", "SELECT grp, count(*) AS c, sum(v) AS s, avg(v) AS a, min(v) AS mn, max(v) AS mx FROM Item GROUP BY grp", null, false),
    new V("V_dist", "SELECT DISTINCT grp, cat FROM Item", null, false),
    new V("V_top", "SELECT id, v FROM Item ORDER BY v DESC, id ASC LIMIT 20", null, true),
    new V("V_expr", "SELECT id, w, v + w AS x, coalesce(w, -1) AS cw, ifnull(w, 'nul') AS wn FROM Item", null, false),
    new V("V_vv", "SELECT grp, count(*) AS c FROM V_proj GROUP BY grp", "SELECT grp, count(*) AS c FROM Item WHERE v > 50 GROUP BY grp", false),
    new V("V_sub", "SELECT grp, c FROM (SELECT grp, count(*) AS c FROM Item GROUP BY grp) WHERE c > 5", null, false),
    new V("V_lookup", "SELECT id, grp FROM Item WHERE grp IN (SELECT name FROM Owner)", null, false));

  static String norm(Result r) {
    TreeMap<String,String> m = new TreeMap<>();
    for (String p : r.getPropertyNames()) {
      if (p.startsWith("@")) continue;
      Object o = r.getProperty(p);
      if (o == null) continue;
      if (o instanceof Number n && !(o instanceof Integer) && !(o instanceof Long)) o = String.format("%.5f", n.doubleValue());
      else if (o instanceof Number n) o = String.valueOf(n.longValue());
      m.put(p, String.valueOf(o));
    }
    return m.toString();
  }
  static List<String> rows(String sql) {
    List<String> l = new ArrayList<>();
    try (ResultSet rs = db.query("sql", sql)) { while (rs.hasNext()) l.add(norm(rs.next())); }
    return l;
  }
  static void compare(String mode, String step) {
    for (V v : views) {
      List<String> a = rows("SELECT FROM " + v.name), b = rows(v.direct != null ? v.direct : v.sql);
      if (!v.ordered) { Collections.sort(a); Collections.sort(b); }
      if (!a.equals(b)) {
        mismatches++;
        List<String> onlyV = new ArrayList<>(a), onlyD = new ArrayList<>(b);
        for (String s : b) onlyV.remove(s);
        for (String s : a) onlyD.remove(s);
        System.out.println("MISMATCH mode=" + mode + " view=" + v.name + " step=" + step + " viewRows=" + a.size() + " directRows=" + b.size()
          + " onlyInView=" + onlyV.subList(0, Math.min(3, onlyV.size())) + " onlyInDirect=" + onlyD.subList(0, Math.min(3, onlyD.size())));
      }
    }
  }
  static void mkdb(String mode) {
    new File(path).mkdirs();
    f = new DatabaseFactory(path);
    db = f.create();
    db.transaction(() -> {
      var s = db.getSchema();
      var t = s.createDocumentType("Item");
      t.createProperty("id", Integer.class); t.createProperty("grp", String.class); t.createProperty("v", Integer.class);
      t.createProperty("w", Double.class); t.createProperty("cat", String.class);
      t.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "id");
      s.createDocumentType("ItemB").addSuperType("Item");
      s.createDocumentType("Owner");
    });
    for (int i = 0; i < 3; i++) ins(i % 3 == 2 ? "ItemB" : "Item", 1000);
    db.transaction(() -> { for (String g : new String[]{"a","c","e"}) db.newDocument("Owner").set("name", g).save(); });
    String clause = mode.equals("MANUAL") ? "REFRESH MANUAL" : mode.equals("INCREMENTAL") ? "REFRESH INCREMENTAL" : "REFRESH EVERY 1 SECOND";
    for (V v : views) db.command("sql", "CREATE MATERIALIZED VIEW " + v.name + " AS " + v.sql + " " + clause);
  }
  static void ins(String type, int n) {
    db.transaction(() -> { for (int i = 0; i < n; i++) newItem(type, nextId++); });
  }
  static synchronized int takeId() { return nextId++; }
  static void newItem(String type, int id) {
    MutableDocument d = db.newDocument(tn(type)).set("id", id).set("grp", GRP[rnd.nextInt(GRP.length)]).set("v", rnd.nextInt(100)).set("cat", "k" + rnd.nextInt(3));
    if (rnd.nextInt(3) > 0) d.set("w", rnd.nextInt(1000) / 10.0);
    d.save();
  }
  static void mutate(Random r, int lo, int hi, int ops) {
    for (int i = 0; i < ops; i++) {
      int id = lo + r.nextInt(Math.max(1, hi - lo));
      switch (r.nextInt(6)) {
        case 0 -> db.command("sql", "UPDATE Item SET v = ? WHERE id = ?", r.nextInt(100), id);
        case 1 -> db.command("sql", "UPDATE Item SET grp = ? WHERE id = ?", GRP[r.nextInt(GRP.length)], id);
        case 2 -> db.command("sql", "UPDATE Item SET w = ? WHERE id = ?", r.nextBoolean() ? null : (Object) (r.nextInt(1000) / 10.0), id);
        case 3 -> db.command("sql", "DELETE FROM Item WHERE id = ?", id);
        case 4 -> db.command("sql", "UPDATE Item SET cat = ? WHERE id = ?", "k" + r.nextInt(4), id);
        default -> { synchronized (MvFuzz.class) { } }
      }
    }
  }
  static void step(String mode, int k) throws Exception {
    int kind = rnd.nextInt(10);
    String name;
    switch (kind) {
      case 0, 1 -> { name = "insert"; ins(rnd.nextBoolean() ? "Item" : "ItemB", 1 + rnd.nextInt(5)); }
      case 2, 3 -> { name = "mutate"; db.transaction(() -> mutate(rnd, 0, nextId, 1 + rnd.nextInt(6))); }
      case 4 -> { name = "rollback"; db.begin(); newItem("Item", takeId()); mutate(rnd, 0, nextId, 4); db.rollback(); }
      case 5 -> { name = "failmid"; try { db.transaction(() -> { newItem("Item", takeId()); mutate(rnd, 0, nextId, 3);
              db.command("sql", "INSERT INTO Item SET id = 0, grp = 'z', v = 99"); }, false); } catch (Exception e) { } }
      case 6 -> { name = "failthrow"; try { db.transaction(() -> { newItem("Item", takeId()); mutate(rnd, 0, nextId, 3); throw new RuntimeException("boom"); }, false); } catch (RuntimeException e) { } }
      case 7 -> { name = "concurrent";
        Thread[] t = new Thread[2]; long s0 = rnd.nextLong();
        for (int i = 0; i < 2; i++) { final int ti = i; t[i] = new Thread(() -> { Random r = new Random(s0 + ti); int top; synchronized (MvFuzz.class) { top = nextId; }
          for (int j = 0; j < 6; j++) { try { db.transaction(() -> { newItem(ti == 0 ? "Item" : "ItemB", takeId()); mutate(r, 0, top, 3); }); } catch (Exception e) { System.out.println("worker exc " + e); } } }); t[i].start(); }
        for (Thread x : t) x.join(); }
      case 8 -> { name = "owner"; db.transaction(() -> { if (rnd.nextBoolean()) db.newDocument("Owner").set("name", GRP[rnd.nextInt(GRP.length)]).save(); else db.command("sql", "DELETE FROM Owner WHERE name = ?", GRP[rnd.nextInt(GRP.length)]); }); }
      default -> { name = "reopen"; db.close(); f.close(); f = new DatabaseFactory(path); db = f.open(); }
    }
    String s = k + ":" + name;
    if (mode.equals("PERIODIC")) { if (k % 8 == 0) { Thread.sleep(2500); compare(mode, s + "+2.5s"); } return; }
    if (mode.equals("INCREMENTAL")) compare(mode, s);
  }
  public static void main(String[] a) throws Exception {
    String mode = a[0]; long seed = Long.parseLong(a[1]); int steps = Integer.parseInt(a[2]);
    path = "/tmp/mvdb-" + mode + "-" + seed; rnd = new Random(seed);
    new File(path).mkdirs(); for (File x : Objects.requireNonNull(new File(path).listFiles())) deleteR(x);
    mkdb(mode);
    System.out.println("start mode=" + mode + " seed=" + seed + " engine=" + com.arcadedb.Constants.getVersion());
    compare(mode, "initial");
    for (int k = 1; k <= steps; k++) {
      if (mode.equals("MANUAL")) {
        // MANUAL: stale before REFRESH is expected; compare only after REFRESH
        int before = mismatches;
        step2(mode, k);
      } else step(mode, k);
    }
    if (mode.equals("PERIODIC")) { Thread.sleep(2500); compare(mode, "final+2.5s"); }
    for (V v : views) db.command("sql", "REFRESH MATERIALIZED VIEW " + v.name);
    compare(mode, "final-after-REFRESH");
    System.out.println("done mode=" + mode + " seed=" + seed + " mismatches=" + mismatches);
    db.close(); f.close();
  }
  static void step2(String mode, int k) throws Exception {
    // run step without comparing, then REFRESH all and compare
    String m2 = "MANUAL-NOCMP";
    int kind0 = 0;
    stepNoCompare(k);
    for (V v : views) db.command("sql", "REFRESH MATERIALIZED VIEW " + v.name);
    compare(mode, k + ":afterREFRESH");
  }
  static void stepNoCompare(int k) throws Exception { step("MANUAL-X", k); }
  static void deleteR(File x) { if (x.isDirectory()) for (File c : Objects.requireNonNull(x.listFiles())) deleteR(c); x.delete(); }
}
