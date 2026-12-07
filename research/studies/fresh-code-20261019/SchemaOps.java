// REMOVE WHEN: PR #10259 (schema bucket-to-type maps in place) is verified in a release and the next fresh-code sweep replaces this probe.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import com.arcadedb.engine.Bucket;
import java.util.*;
import java.io.File;

public class SchemaOps {
  static class T { String name, kind; List<String> buckets = new ArrayList<>(); Set<String> supers = new LinkedHashSet<>(); boolean indexed, prop; }
  static Map<String,T> types; static Set<String> free; static Map<Integer,Long> cnt;
  static Database db; static long seed; static int step; static int wrong, refused; static int ctr;
  static List<String> extra; static boolean SKIP_EB, NOIDX; // diffs found inline during op

  public static void main(String[] a) throws Exception {
    String dir = a[0]; String sd = a[1]; int steps = Integer.parseInt(a[2]); SKIP_EB = a.length > 3 && a[3].contains("skipEB"); NOIDX = a.length > 3 && a[3].contains("noidx");
    int lo, hi; if (sd.contains("-")) { lo = Integer.parseInt(sd.split("-")[0]); hi = Integer.parseInt(sd.split("-")[1]); } else lo = hi = Integer.parseInt(sd);
    for (int s = lo; s <= hi; s++) run(dir + "/s" + s, s, steps);
    System.exit(0);
  }

  static void out(String m) { System.out.println("\nRESULT seed " + seed + " step " + step + " " + m); }
  static void sqlLog(String st, boolean ok) { System.out.println("\nSQL seed " + seed + " step " + step + " " + (ok ? "ok" : "refused") + ": " + st); }

  static boolean exec(String st) {
    try (ResultSet rs = db.command("sql", st)) { while (rs.hasNext()) rs.next(); sqlLog(st, true); return true; }
    catch (Exception e) { sqlLog(st + "  -- " + String.valueOf(e.getMessage()).replace('\n', ' '), false); return false; }
  }
  static long count(String q) throws Exception {
    try (ResultSet rs = db.query("sql", q)) { Object o = rs.next().getProperty("count(*)"); return ((Number) o).longValue(); }
  }
  static int id(String bucket) { return db.getSchema().getBucketByName(bucket).getFileId(); }

  static void run(String path, long sd, int steps) throws Exception {
    seed = sd; wrong = 0; refused = 0; ctr = 0; step = 0;
    types = new LinkedHashMap<>(); free = new LinkedHashSet<>(); cnt = new HashMap<>();
    new File(path).mkdirs();
    DatabaseFactory f = new DatabaseFactory(path);
    db = f.create();
    Random r = new Random(sd * 7919);
    for (step = 1; step <= steps; step++) {
      extra = new ArrayList<>();
      String op = "noop";
      try { op = doOp(r); } catch (Throwable e) { extra.add("PROGRAM-EXC " + e); }
      int ni = r.nextInt(3);
      for (int i = 0; i < ni; i++) { try { insert(r); } catch (Throwable e) { extra.add("INSERT-EXC " + e); } }
      List<String> d = new ArrayList<>(extra);
      try { d.addAll(check()); } catch (Throwable e) { d.add("CHECK-EXC " + e); }
      if (d.isEmpty()) out(op + " | ok");
      else { wrong++; out(op + " | WRONG " + String.join("; ", d.subList(0, Math.min(6, d.size())))); try { resync(); } catch (Throwable e) { System.out.println("\nRESYNC-EXC " + e); } }
    }
    step = steps + 1;
    db.close(); db = f.open();
    List<String> d = new ArrayList<>();
    try { d.addAll(check()); } catch (Throwable e) { d.add("CHECK-EXC " + e); }
    if (d.isEmpty()) out("reopen | ok"); else { wrong++; out("reopen | WRONG " + String.join("; ", d.subList(0, Math.min(6, d.size())))); }
    out("DONE wrong=" + wrong + " refused=" + refused);
    db.close(); f.close();
    deleteRec(new File(path));
  }
  static void deleteRec(File f) { File[] c = f.listFiles(); if (c != null) for (File x : c) deleteRec(x); f.delete(); }

  static boolean internal(String n) { return n.endsWith("_out_edges") || n.endsWith("_in_edges"); }
  static T pick(Random r, String kind) {
    List<T> l = new ArrayList<>();
    for (T t : types.values()) if (kind == null || t.kind.equals(kind)) l.add(t);
    return l.isEmpty() ? null : l.get(r.nextInt(l.size()));
  }
  static List<String> names(Collection<Bucket> bs) { List<String> l = new ArrayList<>(); for (Bucket b : bs) l.add(b.getName()); return l; }
  static String ownerOf(String bucket) { for (T t : types.values()) if (t.buckets.contains(bucket)) return t.name; return null; }
  static Set<String> descendants(String n) {
    Set<String> res = new LinkedHashSet<>(); res.add(n); boolean ch = true;
    while (ch) { ch = false; for (T t : types.values()) if (!res.contains(t.name)) for (String s : t.supers) if (res.contains(s)) { res.add(t.name); ch = true; break; } }
    return res;
  }

  static String doOp(Random r) {
    int k = r.nextInt(100);
    if (types.size() < 3) k = 0;
    if (k < 22) { // create type
      String[] kinds = {"DOCUMENT", "VERTEX", "EDGE"}; String kind = kinds[r.nextInt(3)];
      String name = "T" + (++ctr);
      StringBuilder st = new StringBuilder("CREATE " + kind + " TYPE " + name);
      T sup = r.nextInt(2) == 0 ? pick(r, kind) : null;
      if (sup != null) st.append(" EXTENDS " + sup.name);
      int bn = -1; String eb = null;
      int m = r.nextInt(4);
      if (m == 1) { bn = 1 + r.nextInt(4); st.append(" BUCKETS " + bn); }
      else if (m == 2 && !free.isEmpty()) { List<String> fl = new ArrayList<>(free); eb = fl.get(r.nextInt(fl.size())); st.append(" BUCKET " + eb); }
      else if (m == 3 && !SKIP_EB) { // existing bucket owned by another type: expect refusal
        T o = pick(r, null); if (o != null && !o.buckets.isEmpty()) { eb = o.buckets.get(0); st.append(" BUCKET " + eb); }
      }
      boolean ok = exec(st.toString());
      String lbl = "CREATE_" + kind + (sup != null ? "_EXT" : "") + (bn > 0 ? "_B" + bn : "") + (eb != null ? "_EB" : "");
      if (!ok) { refused++; if (db.getSchema().existsType(name)) extra.add("refused CREATE TYPE " + name + " left the type behind"); return lbl + "(refused)"; }
      if (eb != null && !free.contains(eb)) extra.add("accepted CREATE TYPE on owned/unknown bucket " + eb);
      T t = new T(); t.name = name; t.kind = kind; if (sup != null) t.supers.add(sup.name);
      t.buckets = names(db.getSchema().getType(name).getBuckets(false));
      if (bn > 0 && t.buckets.size() != bn) extra.add("BUCKETS " + bn + " gave " + t.buckets.size());
      for (String b : t.buckets) { String o = ownerOf(b); if (o != null) extra.add("new type " + name + " bucket " + b + " already owned by " + o); free.remove(b); }
      types.put(name, t);
      return lbl;
    } else if (k < 32) {
      String b = "B" + (++ctr);
      if (exec("CREATE BUCKET " + b)) free.add(b); else refused++;
      return "CREATE_BUCKET";
    } else if (k < 50) { // alter add
      T t = pick(r, null); int m = r.nextInt(10); String b = null; boolean expectOk = false;
      if (m < 6 && !free.isEmpty()) { List<String> fl = new ArrayList<>(free); b = fl.get(r.nextInt(fl.size())); expectOk = true; }
      else { T o = pick(r, null); if (o.buckets.isEmpty()) return "ALTER_ADD(skip)"; b = o.buckets.get(r.nextInt(o.buckets.size())); }
      boolean ok = exec("ALTER TYPE " + t.name + " BUCKET +" + b);
      if (!ok) { refused++; if (expectOk) extra.add("refused ADD of free bucket " + b + " to " + t.name); return "ALTER_ADD(refused)"; }
      if (!expectOk) { extra.add("accepted ADD of bucket " + b + " owned by " + ownerOf(b) + " to " + t.name); }
      t.buckets = names(db.getSchema().getType(t.name).getBuckets(false)); free.remove(b);
      return "ALTER_ADD";
    } else if (k < 64) { // alter remove
      T t = pick(r, null); if (t.buckets.isEmpty()) return "ALTER_REM(skip)";
      boolean inType = r.nextInt(10) < 8; String b;
      if (inType) b = t.buckets.get(r.nextInt(t.buckets.size()));
      else { T o = pick(r, null); if (o.name.equals(t.name) || o.buckets.isEmpty()) return "ALTER_REM(skip)"; b = o.buckets.get(0); }
      boolean ok = exec("ALTER TYPE " + t.name + " BUCKET -" + b);
      if (!ok) { refused++; return "ALTER_REM(refused)"; }
      if (!inType) extra.add("accepted REMOVE of bucket " + b + " not in " + t.name);
      t.buckets = names(db.getSchema().getType(t.name).getBuckets(false));
      if (t.buckets.contains(b)) extra.add("bucket " + b + " still in " + t.name + " after REMOVE");
      if (db.getSchema().existsBucket(b) && inType && !internal(b)) free.add(b);
      return "ALTER_REM";
    } else if (k < 76) { // drop
      T t = pick(r, null);
      String st = "DROP TYPE " + t.name; boolean ok = exec(st); String lbl = "DROP";
      if (!ok && r.nextBoolean()) { ok = exec(st + " UNSAFE"); lbl = "DROP_UNSAFE"; }
      if (!ok) { refused++; return lbl + "(refused)"; }
      types.remove(t.name); for (T o : types.values()) if (o.supers.remove(t.name)) o.supers.addAll(t.supers);
      for (String b : t.buckets) { if (db.getSchema().existsBucket(b)) extra.add("bucket " + b + " survived DROP TYPE " + t.name); }
      return lbl;
    } else if (k < 84) { // rename
      T t = pick(r, null); String nn = "T" + (++ctr);
      Set<Integer> before = new HashSet<>(); for (String b : t.buckets) before.add(id(b));
      boolean ok = exec("ALTER TYPE " + t.name + " NAME " + nn);
      if (!ok) { refused++; return "RENAME(refused)"; }
      types.remove(t.name); t.name = nn; types.put(nn, t);
      // supers in others
      String old = null; // find by absence
      for (T o : types.values()) { Set<String> ns = new LinkedHashSet<>(); for (String s : o.supers) ns.add(types.containsKey(s) ? s : nn); o.supers = ns; }
      t.buckets = names(db.getSchema().getType(nn).getBuckets(false));
      Set<Integer> after = new HashSet<>(); for (String b : t.buckets) after.add(id(b));
      if (!before.equals(after)) extra.add("rename changed bucket id set " + before + " -> " + after);
      return "RENAME";
    } else if (k < 92) { // property + index
      T t = pick(r, null); if (NOIDX) return "PROP(skip)";
      if (!t.prop) { if (exec("CREATE PROPERTY " + t.name + ".p STRING")) t.prop = true; else { refused++; return "PROP(refused)"; } }
      if (!t.indexed) { if (exec("CREATE INDEX ON " + t.name + " (p) NOTUNIQUE")) t.indexed = true; else { refused++; return "INDEX(refused)"; } }
      return "PROP_INDEX";
    } else { insert(r); return "INSERT_ONLY"; }
  }

  static void insert(Random r) {
    T t = pick(r, r.nextBoolean() ? "VERTEX" : "DOCUMENT"); if (t == null || t.buckets.isEmpty()) return;
    String st = (t.kind.equals("VERTEX") ? "CREATE VERTEX " : "INSERT INTO ") + t.name + " SET p = 'x'";
    db.begin();
    try (ResultSet rs = db.command("sql", st)) {
      Result x = rs.next(); int bid = x.getIdentity().get().getBucketId();
      db.commit(); sqlLog(st, true);
      cnt.merge(bid, 1L, Long::sum);
      String exp = ownerOf(db.getSchema().getBucketById(bid).getName());
      if (exp == null || !types.containsKey(exp)) extra.add("insert into " + t.name + " landed in bucket id " + bid + " owned by " + exp);
      else if (!exp.equals(t.name)) extra.add("insert into " + t.name + " landed in bucket of " + exp);
    } catch (Exception e) { try { db.rollback(); } catch (Exception e2) {} sqlLog(st + " -- " + e.getMessage(), false); }
  }

  static List<String> check() throws Exception {
    List<String> d = new ArrayList<>(); Schema s = db.getSchema();
    Set<String> dbt = new TreeSet<>(); for (DocumentType dt : s.getTypes()) dbt.add(dt.getName());
    if (!dbt.equals(new TreeSet<>(types.keySet()))) d.add("type set db=" + dbt + " model=" + new TreeSet<>(types.keySet()));
    Map<Integer,String> owner = new HashMap<>();
    for (T t : types.values()) {
      if (!s.existsType(t.name)) continue;
      DocumentType dt = s.getType(t.name);
      List<String> bn = names(dt.getBuckets(false)); Collections.sort(bn);
      List<String> mb = new ArrayList<>(t.buckets); Collections.sort(mb);
      if (!bn.equals(mb)) d.add(t.name + " getBuckets(false) db=" + bn + " model=" + mb);
      Set<String> sup = new TreeSet<>(); for (DocumentType x : dt.getSuperTypes()) sup.add(x.getName());
      if (!sup.equals(new TreeSet<>(t.supers))) d.add(t.name + " supers db=" + sup + " model=" + t.supers);
      Set<String> exp = new TreeSet<>(); for (String dn : descendants(t.name)) { T o = types.get(dn); if (o != null) exp.addAll(o.buckets); }
      Set<String> got = new TreeSet<>(names(dt.getBuckets(true)));
      if (!got.equals(exp)) d.add(t.name + " getBuckets(true) db=" + got + " model=" + exp);
      for (String b : t.buckets) { if (!s.existsBucket(b)) { d.add("bucket " + b + " of " + t.name + " missing"); continue; } owner.put(id(b), t.name); }
    }
    for (String b : free) if (!s.existsBucket(b)) d.add("free bucket " + b + " missing");
    for (Bucket b : s.getBuckets()) {
      int bid = b.getFileId(); String exp = owner.get(bid);
      String g1 = null, g2 = null;
      try { DocumentType dt = s.getTypeByBucketId(bid); g1 = dt == null ? null : dt.getName(); } catch (Exception e) { g1 = "EXC:" + e.getClass().getSimpleName(); }
      try { g2 = s.getTypeNameByBucketId(bid); } catch (Exception e) { g2 = "EXC:" + e.getClass().getSimpleName(); }
      if (!Objects.equals(exp, g1)) d.add("getTypeByBucketId(" + bid + "/" + b.getName() + ") db=" + g1 + " model=" + exp);
      if (!Objects.equals(exp, g2)) d.add("getTypeNameByBucketId(" + bid + "/" + b.getName() + ") db=" + g2 + " model=" + exp);
      if (exp == null && !internal(b.getName()) && !free.contains(b.getName())) d.add("orphan bucket " + b.getName());
    }
    for (T t : types.values()) {
      if (!s.existsType(t.name)) continue;
      long pe = 0;
      for (String dn : descendants(t.name)) { T o = types.get(dn); if (o != null) for (String b : o.buckets) if (s.existsBucket(b)) pe += cnt.getOrDefault(id(b), 0L); }
      long pg = count("SELECT count(*) FROM `" + t.name + "`");
      if (pg != pe) d.add("count(*) FROM " + t.name + " db=" + pg + " model=" + pe);
      boolean anyB = !t.buckets.isEmpty();
      if (t.indexed && t.prop && anyB) { long ig = count("SELECT count(*) FROM `" + t.name + "` WHERE p = 'x'"); if (ig != pe) d.add("indexed count " + t.name + " db=" + ig + " model=" + pe); }
      for (String b : t.buckets) if (s.existsBucket(b)) {
        long be = cnt.getOrDefault(id(b), 0L), bg = count("SELECT count(*) FROM bucket:" + b);
        if (be != bg) d.add("count bucket " + b + " db=" + bg + " model=" + be);
      }
    }
    return d;
  }

  static void resync() throws Exception {
    Schema s = db.getSchema(); Map<String,T> old = types; types = new LinkedHashMap<>();
    Set<String> owned = new HashSet<>();
    for (DocumentType dt : s.getTypes()) {
      T t = new T(); t.name = dt.getName(); T o = old.get(t.name);
      t.kind = o != null ? o.kind : (dt instanceof com.arcadedb.schema.VertexType ? "VERTEX" : dt instanceof com.arcadedb.schema.EdgeType ? "EDGE" : "DOCUMENT");
      if (o != null) { t.indexed = o.indexed; t.prop = o.prop; }
      t.buckets = names(dt.getBuckets(false)); owned.addAll(t.buckets);
      for (DocumentType x : dt.getSuperTypes()) t.supers.add(x.getName());
      types.put(t.name, t);
    }
    free = new LinkedHashSet<>(); cnt = new HashMap<>();
    for (Bucket b : s.getBuckets()) {
      if (!owned.contains(b.getName()) && !internal(b.getName())) free.add(b.getName());
      try { cnt.put(b.getFileId(), count("SELECT count(*) FROM bucket:" + b.getName())); } catch (Exception e) {}
    }
  }
}
