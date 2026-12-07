// REMOVE WHEN: the schema-change hunt result is folded into issues-trail.md and any issue it produced closes.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import com.arcadedb.index.Index;
import java.math.BigDecimal;
import java.util.*;


public class SchemaChange {
  static final int N = 3000;
  static String ROOT;
  static long SEED = 42;
  static final List<String> ALL = List.of("Doc", "V", "P", "C1", "C2");
  static PrintStream_ out;
  interface PrintStream_ { void p(String s); }

  record Sc(String name, String[] targets, boolean c1ExtendsP, String[] pre, String[] post, String[] change, String[] after, boolean expectEmpty) {}
  static Sc sc(String n, String[] t, boolean ext, String[] pre, String[] post, String[] ch, String... after) { return new Sc(n, t, ext, pre, post, ch, after, false); }
  static String[] a(String... x) { return x; }
  static final String[] DV = {"Doc", "V"};

  static List<Sc> scenarios() {
    List<Sc> l = new ArrayList<>();
    String ixi = "CREATE INDEX ON T (i) NOTUNIQUE";
    l.add(sc("int2long", DV, false, a(ixi), a(), a("DROP PROPERTY T.i FORCE", "CREATE PROPERTY T.i LONG", "CREATE INDEX ON T (i) NOTUNIQUE")));
    l.add(sc("long2str", DV, false, a("CREATE INDEX ON T (l) NOTUNIQUE"), a(), a("DROP PROPERTY T.l FORCE", "CREATE PROPERTY T.l STRING", "CREATE INDEX ON T (l) NOTUNIQUE")));
    l.add(sc("str2int-idx", DV, false, a("CREATE INDEX ON T (s) NOTUNIQUE"), a(), a("DROP PROPERTY T.s FORCE", "CREATE PROPERTY T.s INTEGER", "CREATE INDEX ON T (s) NOTUNIQUE")));
    l.add(sc("str2int-noidx", DV, false, a(), a(), a("DROP PROPERTY T.s FORCE", "CREATE PROPERTY T.s INTEGER")));
    l.add(sc("dbl2dec", DV, false, a("CREATE INDEX ON T (d) NOTUNIQUE"), a(), a("DROP PROPERTY T.d FORCE", "CREATE PROPERTY T.d DECIMAL", "CREATE INDEX ON T (d) NOTUNIQUE")));
    l.add(sc("date2datetime", DV, false, a("CREATE INDEX ON T (dt) NOTUNIQUE"), a(), a("DROP PROPERTY T.dt FORCE", "CREATE PROPERTY T.dt DATETIME", "CREATE INDEX ON T (dt) NOTUNIQUE")));
    l.add(sc("long2int-narrow", DV, false, a("CREATE INDEX ON T (l) NOTUNIQUE"), a(), a("DROP PROPERTY T.l FORCE", "CREATE PROPERTY T.l INTEGER", "CREATE INDEX ON T (l) NOTUNIQUE")));
    l.add(sc("int2str-unique-uid", DV, false, a("CREATE INDEX ON T (uid) UNIQUE"), a(), a("DROP PROPERTY T.uid FORCE", "CREATE PROPERTY T.uid STRING", "CREATE INDEX ON T (uid) UNIQUE"), "INSERT INTO T SET uid = '1'"));
    l.add(sc("mandatory", DV, false, a(ixi), a(), a("ALTER PROPERTY T.i MANDATORY true")));
    l.add(sc("notnull", DV, false, a(ixi), a(), a("ALTER PROPERTY T.i NOTNULL true")));
    l.add(sc("min", DV, false, a(ixi), a(), a("ALTER PROPERTY T.i MIN 100")));
    l.add(sc("max", DV, false, a(ixi), a(), a("ALTER PROPERTY T.i MAX 100")));
    l.add(sc("readonly", DV, false, a(ixi), a(), a("ALTER PROPERTY T.i READONLY true"), "UPDATE T SET i = -1 WHERE i = 5", "UPDATE T SET i = -1 WHERE i is null"));
    l.add(sc("default", DV, false, a(ixi), a(), a("ALTER PROPERTY T.i DEFAULT 7"), "INSERT INTO T SET uid = -5"));
    l.add(sc("drop-prop-idx", DV, false, a(ixi), a(), a("DROP PROPERTY T.i"), "CREATE PROPERTY T.i STRING"));
    l.add(sc("drop-prop-idx-force", DV, false, a(ixi), a(), a("DROP PROPERTY T.i FORCE"), "CREATE PROPERTY T.i STRING"));
    l.add(sc("drop-prop-noidx", DV, false, a(), a(), a("DROP PROPERTY T.s"), "CREATE PROPERTY T.s INTEGER"));
    l.add(sc("rename-prop-idx", DV, false, a(ixi), a(), a("ALTER PROPERTY T.i NAME 'ii'")));
    l.add(sc("rename-prop-noidx", DV, false, a(), a(), a("ALTER PROPERTY T.s NAME 'ss'")));
    l.add(sc("unique-i-dups", DV, false, a(), a(), a("CREATE INDEX ON T (i) UNIQUE")));
    l.add(sc("unique-l-dups-nulls", DV, false, a(), a(), a("CREATE INDEX ON T (l) UNIQUE_HASH")));
    l.add(sc("notunique-i", DV, false, a(), a(), a(ixi)));
    l.add(sc("notunique-s", DV, false, a(), a(), a("CREATE INDEX ON T (s) NOTUNIQUE")));
    l.add(sc("composite-is", DV, false, a(), a(), a("CREATE INDEX ON T (i, s) NOTUNIQUE")));
    l.add(sc("composite-unique-uid-i", DV, false, a(), a(), a("CREATE INDEX ON T (uid, i) UNIQUE")));
    l.add(sc("byitem-lst", DV, false, a(), a(), a("CREATE INDEX ON T (lst BY ITEM) NOTUNIQUE")));
    l.add(sc("fulltext-s", DV, false, a(), a(), a("CREATE INDEX ON T (s) FULL_TEXT")));
    l.add(sc("index-mixed-k-string", DV, false, a("CREATE PROPERTY T.k STRING"), a(), a("CREATE INDEX ON T (k) NOTUNIQUE")));
    l.add(sc("index-mixed-k-any", DV, false, a("CREATE PROPERTY T.k ANY"), a(), a("CREATE INDEX ON T (k) NOTUNIQUE")));
    l.add(sc("index-mixed-k-integer", DV, false, a("CREATE PROPERTY T.k INTEGER"), a(), a("CREATE INDEX ON T (k) NOTUNIQUE")));
    l.add(sc("drop-recreate-index", DV, false, a(ixi), a(), a("DROP INDEX `T[i]`", "UPDATE T SET i = i + 1 WHERE i < 50", "DELETE FROM T WHERE i = 7", ixi)));
    l.add(sc("rebuild-index", DV, false, a(ixi), a("DELETE FROM T WHERE i = 5", "UPDATE T SET i = i + 1 WHERE i < 10"), a("REBUILD INDEX *")));
    l.add(sc("super-add", new String[]{"P", "C1"}, false, a("CREATE INDEX ON P (i) NOTUNIQUE"), a(), a("ALTER TYPE C1 SUPERTYPE +P")));
    l.add(sc("super-add-c1idx", new String[]{"P", "C1"}, false, a("CREATE INDEX ON C1 (i) NOTUNIQUE"), a(), a("ALTER TYPE C1 SUPERTYPE +P")));
    l.add(sc("super-remove", new String[]{"P", "C1"}, true, a("CREATE INDEX ON P (i) NOTUNIQUE"), a(), a("ALTER TYPE C1 SUPERTYPE -P")));
    l.add(sc("super-add-unique", new String[]{"P", "C1"}, false, a("CREATE INDEX ON P (uid) UNIQUE"), a("INSERT INTO C1 SET uid = 100000"), a("ALTER TYPE C1 SUPERTYPE +P")));
    l.add(sc("bucket-add", DV, false, a(ixi), a(), a("CREATE BUCKET T_extra", "ALTER TYPE T BUCKET +T_extra", "INSERT INTO T SET uid = -1, i = 5", "INSERT INTO T SET uid = -2, i = 6")));
    l.add(sc("bucket-remove", DV, false, a(ixi), a(), a("ALTER TYPE T BUCKET -$B0")));
    l.add(sc("truncate-type-idx", DV, false, a(ixi, "CREATE INDEX ON T (s) NOTUNIQUE"), a(), a("TRUNCATE TYPE T"), "INSERT INTO T SET uid = -3, i = 5, s = 'x'"));
    l.add(sc("drop-super-with-sub", new String[]{"P", "C1"}, true, a("CREATE INDEX ON P (i) NOTUNIQUE"), a(), a("DROP TYPE P")));
    l.add(sc("drop-vertex-with-edges", new String[]{"V"}, false, a(ixi), a(), a("DROP TYPE V")));
    l.add(sc("drop-recreate-type", DV, false, a(ixi), a(), a("DROP TYPE T", "CREATE DOCUMENT TYPE T", "INSERT INTO T SET uid = -4, i = 5")));
    return l;
  }

  // ------------------------------------------------------------ data
  static void createTypes(Database db, boolean ext) {
    db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 3");
    db.command("sql", "CREATE VERTEX TYPE V BUCKETS 4");
    db.command("sql", "CREATE EDGE TYPE E");
    db.command("sql", "CREATE DOCUMENT TYPE P BUCKETS 2");
    db.command("sql", "CREATE DOCUMENT TYPE C1" + (ext ? " EXTENDS P" : "") + " BUCKETS 2");
    db.command("sql", "CREATE DOCUMENT TYPE C2 EXTENDS P BUCKETS 2");
    for (String t : ALL) {
      if (t.equals("C2") || (ext && t.equals("C1"))) continue;
      db.command("sql", "CREATE PROPERTY " + t + ".uid LONG");
      db.command("sql", "CREATE PROPERTY " + t + ".i INTEGER");
      db.command("sql", "CREATE PROPERTY " + t + ".l LONG");
      db.command("sql", "CREATE PROPERTY " + t + ".s STRING");
      db.command("sql", "CREATE PROPERTY " + t + ".d DOUBLE");
      db.command("sql", "CREATE PROPERTY " + t + ".dt DATE");
      db.command("sql", "CREATE PROPERTY " + t + ".lst LIST");
    }
  }

  static void populate(Database db, Random r) {
    long off = 0;
    for (String t : ALL) {
      final long base = off;
      off += 100000;
      for (int tx = 0; tx < 6; tx++) {
        final int fx = tx;
        db.transaction(() -> {
          for (int n = fx * (N / 6); n < (fx + 1) * (N / 6); n++) {
            MutableDocument d = t.equals("V") ? db.newVertex(t) : db.newDocument(t);
            d.set("uid", base + n);
            double x = r.nextDouble();
            if (x < 0.1) d.set("i", (Object) null); else if (x >= 0.2) d.set("i", r.nextInt(400));
            x = r.nextDouble();
            if (x < 0.1) d.set("l", (Object) null); else if (x >= 0.2) d.set("l", (long) r.nextInt(300) * 10_000_000L);
            x = r.nextDouble();
            if (x < 0.1) d.set("s", (Object) null); else if (x >= 0.2) d.set("s", x < 0.3 ? "abc" + r.nextInt(50) : String.valueOf(r.nextInt(500)));
            x = r.nextDouble();
            if (x < 0.1) d.set("d", (Object) null); else if (x >= 0.2) d.set("d", r.nextInt(2000) / 7.0);
            x = r.nextDouble();
            if (x < 0.1) d.set("dt", (Object) null); else if (x >= 0.2) d.set("dt", new Date(1_700_000_000_000L + r.nextInt(300) * 86_400_000L + r.nextInt(80_000_000)));
            x = r.nextDouble();
            if (x < 0.1) d.set("lst", (Object) null); else if (x >= 0.2) { List<Integer> li = new ArrayList<>(); for (int j = r.nextInt(4); j > 0; j--) li.add(r.nextInt(30)); d.set("lst", li); }
            int kind = r.nextInt(7);
            switch (kind) { case 0 -> d.set("k", r.nextInt(100)); case 1 -> d.set("k", (long) r.nextInt(100) * 100_000_000L); case 2 -> d.set("k", "w" + r.nextInt(100));
              case 3 -> d.set("k", r.nextInt(100) / 4.0); case 4 -> d.set("k", r.nextBoolean()); case 5 -> d.set("k", (Object) null); default -> {} }
            d.save();
          }
        });
      }
    }
    // edges between V
    List<com.arcadedb.database.RID> vs = new ArrayList<>();
    db.iterateType("V", false).forEachRemaining(rec -> vs.add(rec.getIdentity()));
    for (int tx = 0; tx < 3; tx++) db.transaction(() -> {
      for (int j = 0; j < 300; j++) { var a = vs.get(r.nextInt(vs.size())); var b = vs.get(r.nextInt(vs.size())); db.lookupByRID(a, true).asVertex().newEdge("E", db.lookupByRID(b, true).asVertex()); }
    });
  }

  // ------------------------------------------------------------ snapshots & checks
  static Map<String, Map<Long, Map<String, Object>>> snapshot(Database db) {
    Map<String, Map<Long, Map<String, Object>>> m = new LinkedHashMap<>();
    for (String t : ALL) {
      Map<Long, Map<String, Object>> tm = new HashMap<>();
      if (db.getSchema().existsType(t))
        db.iterateType(t, false).forEachRemaining(rec -> {
          Document d = rec.asDocument();
          Map<String, Object> mp = new TreeMap<>();
          for (String p : d.getPropertyNames()) if (!p.startsWith("@")) mp.put(p, d.get(p));
          Object u = mp.get("uid");
          long key = u instanceof Number n ? n.longValue() : (u == null ? -999999 - tm.size() : Long.parseLong(u.toString().replaceAll("[^0-9-]", "0")));
          while (tm.containsKey(key)) key += 7_000_000_000L; // duplicate uid keys stay visible as extras
          tm.put(key, mp);
        });
      m.put(t, tm);
    }
    return m;
  }

  static String cls(Object o) { return o == null ? "null" : o.getClass().getSimpleName(); }
  static String norm(Object o) {
    if (o == null) return "null";
    if (o instanceof Number n) { try { return new BigDecimal(n.toString()).stripTrailingZeros().toPlainString(); } catch (Exception e) { return n.toString(); } }
    if (o instanceof Date d) return "D" + d.getTime();
    if (o instanceof Collection<?> c) { StringBuilder sb = new StringBuilder("["); for (Object x : c) sb.append(norm(x)).append(','); return sb + "]"; }
    return o.toString();
  }

  static void compareData(String tag, Map<String, Map<Long, Map<String, Object>>> before, Map<String, Map<Long, Map<String, Object>>> after) {
    for (String t : ALL) {
      var b = before.get(t); var a = after.get(t);
      if (b.size() != a.size()) out.p("DIFF " + tag + " count " + t + " before=" + b.size() + " after=" + a.size());
      int lost = 0, extra = 0;
      for (Long u : b.keySet()) if (!a.containsKey(u)) lost++;
      for (Long u : a.keySet()) if (!b.containsKey(u)) extra++;
      if (lost + extra > 0) out.p("DIFF " + tag + " records " + t + " lost=" + lost + " new=" + extra);
      Map<String, int[]> chg = new TreeMap<>(); Map<String, String> sample = new HashMap<>();
      for (var e : b.entrySet()) {
        var ar = a.get(e.getKey()); if (ar == null) continue;
        Set<String> keys = new TreeSet<>(e.getValue().keySet()); keys.addAll(ar.keySet());
        for (String k : keys) {
          Object bo = e.getValue().containsKey(k) ? e.getValue().get(k) : "<absent>";
          Object ao = ar.containsKey(k) ? ar.get(k) : "<absent>";
          boolean sameV = norm(bo).equals(norm(ao)); boolean sameC = cls(bo).equals(cls(ao));
          if (sameV && sameC) continue;
          String key = t + "." + k + " " + cls(bo) + "->" + cls(ao) + (sameV ? " sameValue" : " VALUE-CHANGED");
          chg.computeIfAbsent(key, x -> new int[1])[0]++;
          sample.putIfAbsent(key, "uid=" + e.getKey() + " " + norm(bo) + " -> " + norm(ao));
        }
      }
      for (var e : chg.entrySet()) out.p("CHG " + tag + " " + e.getKey() + " n=" + e.getValue()[0] + " e.g. " + sample.get(e.getKey()));
    }
  }

  static Integer cmp(Object x, Object y) {
    if (x instanceof Number p && y instanceof Number q) return new BigDecimal(p.toString()).compareTo(new BigDecimal(q.toString()));
    if (x instanceof String p && y instanceof String q) return p.compareTo(q);
    if (x instanceof Date p && y instanceof Date q) return p.compareTo(q);
    return null;
  }
  static boolean eq(Object x, Object y) {
    if (x == null || y == null) return false;
    Integer c = cmp(x, y); if (c != null) return c == 0;
    return x.getClass() == y.getClass() && x.equals(y);
  }

  static Set<Long> sqlUids(Database db, String sql, Map<String, Object> p) {
    Set<Long> s = new TreeSet<>();
    try (ResultSet rs = db.query("sql", sql, p)) { while (rs.hasNext()) { Object u = rs.next().getProperty("uid"); s.add(u instanceof Number n ? n.longValue() : -1L); } }
    return s;
  }

  static void checkIndexes(Database db, String tag) {
    Schema sch = db.getSchema();
    for (String t : ALL) {
      if (!sch.existsType(t)) continue;
      DocumentType dt = sch.getType(t);
      List<Object[]> rows = new ArrayList<>(); // uid, value-map
      List<Map<String, Object>> recs = new ArrayList<>();
      db.iterateType(t, true).forEachRemaining(rec -> { Document d = rec.asDocument(); Map<String, Object> m = new HashMap<>(); for (String p : d.getPropertyNames()) m.put(p, d.get(p)); recs.add(m); });
      long total = recs.size();
      long sqlCount; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM " + t)) { sqlCount = ((Number) rs.next().getProperty("c")).longValue(); }
      if (sqlCount != total) out.p("DIFF " + tag + " " + t + " SELECT count(*)=" + sqlCount + " java-iterate=" + total);
      Set<String> seenProps = new HashSet<>();
      for (Index ix : dt.getAllIndexes(true)) {
        List<String> pn = ix.getPropertyNames();
        String desc = ix.getName() + " " + ix.getType() + (ix.isUnique() ? " unique" : "") + " " + pn;
        if (pn.size() != 1) { // composite: leading-prefix equality
          String p0 = pn.get(0); if (!seenProps.add(ix.getName())) continue;
          for (Object v : sample(recs, p0, 15)) {
            Set<Long> exp = new TreeSet<>(); for (var m : recs) if (eq(m.get(p0), v)) exp.add(((Number) m.get("uid")).longValue());
            Set<Long> got = sqlUids(db, "SELECT uid FROM " + t + " WHERE " + p0 + " = :v", Map.of("v", v));
            if (!exp.equals(got)) out.p("DIFF " + tag + " " + t + " [" + desc + "] eq " + p0 + "=" + norm(v) + " (" + cls(v) + ") sql=" + got.size() + " scan=" + exp.size());
          }
          continue;
        }
        String p = pn.get(0);
        if (ix.getType() == Schema.INDEX_TYPE.FULL_TEXT) continue;
        if (!seenProps.add(ix.getName())) continue;
        boolean byItem = recs.stream().anyMatch(m -> m.get(p) instanceof Collection) && dt.getProperty(p) != null && dt.getProperty(p).getType() == Type.LIST;
        int bad = 0;
        for (Object v : sample(recs, p, 40)) {
          Set<Long> exp = new TreeSet<>();
          for (var m : recs) { Object x = m.get(p); boolean hit = byItem ? (x instanceof Collection<?> c && c.stream().anyMatch(e -> eq(e, v))) : eq(x, v); if (hit) exp.add(((Number) m.get("uid")).longValue()); }
          Set<Long> got;
          try { got = sqlUids(db, "SELECT uid FROM " + t + " WHERE " + (byItem ? p + " CONTAINS :v" : p + " = :v"), Map.of("v", v)); }
          catch (Exception e) { out.p("ERR " + tag + " " + t + " [" + desc + "] eq query: " + e.getMessage()); break; }
          try { Set<Long> sc2 = sqlUids(db, "SELECT uid FROM " + t + " WHERE " + (byItem ? "ifnull(" + p + ", null) CONTAINS :v" : "ifnull(" + p + ", null) = :v"), Map.of("v", v)); if (!sc2.equals(got)) out.p("DIFF2 " + tag + " " + t + " [" + desc + "] eq " + p + "=" + norm(v) + " (" + cls(v) + ") index-sql=" + got.size() + " scan-sql=" + sc2.size()); } catch (Exception e) { out.p("ERR " + tag + " scan-sql eq " + e.getMessage()); }
          if (!exp.equals(got)) { if (bad++ < 3) out.p("DIFF " + tag + " " + t + " [" + desc + "] eq " + p + "=" + norm(v) + " (" + cls(v) + ") sql=" + got.size() + " scan=" + exp.size()); }
        }
        if (byItem) continue;
        List<Object> vals = sample(recs, p, 40); int rb = 0;
        for (int k = 0; k + 1 < vals.size() && rb < 3; k += 2) {
          Object lo = vals.get(k), hi = vals.get(k + 1); Integer c = cmp(lo, hi); if (c == null) continue; if (c > 0) { Object tmp = lo; lo = hi; hi = tmp; }
          Set<Long> exp = new TreeSet<>();
          for (var m : recs) { Object x = m.get(p); Integer c1 = x == null ? null : cmp(x, lo), c2 = x == null ? null : cmp(x, hi); if (c1 != null && c2 != null && c1 >= 0 && c2 < 0) exp.add(((Number) m.get("uid")).longValue()); }
          Set<Long> got;
          try { got = sqlUids(db, "SELECT uid FROM " + t + " WHERE " + p + " >= :a AND " + p + " < :b", Map.of("a", lo, "b", hi)); } catch (Exception e) { out.p("ERR " + tag + " range " + e.getMessage()); break; }
          try { Set<Long> sc2 = sqlUids(db, "SELECT uid FROM " + t + " WHERE ifnull(" + p + ", null) >= :a AND ifnull(" + p + ", null) < :b", Map.of("a", lo, "b", hi)); if (!sc2.equals(got)) out.p("DIFF2 " + tag + " " + t + " [" + desc + "] range " + p + " [" + norm(lo) + "," + norm(hi) + ") index-sql=" + got.size() + " scan-sql=" + sc2.size()); } catch (Exception e) { out.p("ERR " + tag + " scan-sql range " + e.getMessage()); }
          if (!exp.equals(got)) { rb++; out.p("DIFF " + tag + " " + t + " [" + desc + "] range " + p + " [" + norm(lo) + "," + norm(hi) + ") sql=" + got.size() + " scan=" + exp.size()); }
        }
        for (String dir : new String[]{"ASC", "DESC"}) {
          try (ResultSet rs = db.query("sql", "SELECT uid, " + p + " AS v FROM " + t + " ORDER BY " + p + " " + dir)) {
            long n = 0; Object prev = null; int inv = 0;
            while (rs.hasNext()) { Result r2 = rs.next(); n++; Object v = r2.getProperty("v"); if (v != null && prev != null) { Integer c = cmp(prev, v); if (c != null && (dir.equals("ASC") ? c > 0 : c < 0)) inv++; } if (v != null) prev = v; }
            try (ResultSet r3 = db.query("sql", "SELECT uid FROM " + t + " ORDER BY ifnull(" + p + ", null) " + dir)) { long n3 = 0; while (r3.hasNext()) { r3.next(); n3++; } if (n3 != n) out.p("DIFF2 " + tag + " " + t + " [" + desc + "] ORDER BY " + p + " " + dir + " index-rows=" + n + " scan-rows=" + n3); } catch (Exception e) { out.p("ERR " + tag + " scan-sql order " + e.getMessage()); }
            if (n != total || inv > 0) out.p("DIFF " + tag + " " + t + " [" + desc + "] ORDER BY " + p + " " + dir + " rows=" + n + " expected=" + total + " inversions=" + inv);
          } catch (Exception e) { out.p("ERR " + tag + " order " + e.getMessage()); }
        }
      }
    }
  }

  static List<Object> sample(List<Map<String, Object>> recs, String p, int n) {
    TreeMap<String, Object> d = new TreeMap<>();
    for (var m : recs) { Object x = m.get(p); if (x != null) d.putIfAbsent(cls(x) + norm(x), x); }
    List<Object> all = new ArrayList<>(d.values()); List<Object> o = new ArrayList<>();
    int step = Math.max(1, all.size() / n); for (int k = 0; k < all.size(); k += step) o.add(all.get(k));
    return o;
  }

  static String schemaDesc(Database db, String t) {
    Schema s = db.getSchema(); if (!s.existsType(t)) return t + ": <no type>";
    DocumentType dt = s.getType(t); StringBuilder sb = new StringBuilder(t + ": supers=" + dt.getSuperTypes().stream().map(DocumentType::getName).toList() + " buckets=" + dt.getBuckets(false).size() + " props{");
    for (Property p : dt.getProperties()) sb.append(p.getName()).append(':').append(p.getType()).append(p.isMandatory() ? " M" : "").append(p.isNotNull() ? " NN" : "").append(p.isReadonly() ? " RO" : "").append(p.getMin() != null ? " min" + p.getMin() : "").append(p.getMax() != null ? " max" + p.getMax() : "").append(p.getDefaultValue() != null ? " def" + p.getDefaultValue() : "").append(", ");
    sb.append("} idx["); for (Index ix : dt.getAllIndexes(true)) sb.append(ix.getName()).append('/').append(ix.getType()).append(ix.isUnique() ? "/U" : "").append("; ");
    return sb + "]";
  }

  // ------------------------------------------------------------ runner
  static void deleteDir(java.io.File f) { if (f.isDirectory()) for (var c : Objects.requireNonNull(f.listFiles())) deleteDir(c); f.delete(); }

  static String sub(String s, String t, Database db) {
    s = s.replace("T.", t + ".").replace(" T ", " " + t + " ").replace("T_extra", t + "_extra").replace("`T[", "`" + t + "[");
    if (s.endsWith(" T")) s = s.substring(0, s.length() - 1) + t;
    s = s.replace("TYPE T ", "TYPE " + t + " ").replace("BUCKET T", "BUCKET " + t);
    if (s.contains("$B0")) s = s.replace("$B0", db.getSchema().getType(t).getBuckets(false).get(0).getName());
    return s;
  }

  static String run1(Database db, String sql) {
    boolean dml = sql.matches("(?i)^(INSERT|UPDATE|DELETE).*"); try { if (dml) db.begin(); Object res; try (ResultSet rs = db.command("sql", sql)) { StringBuilder sb = new StringBuilder(); int c = 0; while (rs.hasNext() && c++ < 2) sb.append(rs.next().toJSON()); res = sb.length() > 140 ? sb.substring(0, 140) : sb; } if (dml) db.commit(); return "OK " + res; }
    catch (Throwable e) { if (dml && db.isTransactionActive()) db.rollback(); String m = String.valueOf(e.getMessage()); return "REFUSED " + e.getClass().getSimpleName() + ": " + (m.length() > 200 ? m.substring(0, 200) : m); }
  }

  public static void main(String[] args) throws Exception {
    ROOT = args[0]; String only = args.length > 1 ? args[1] : null; if (args.length > 2) SEED = Long.parseLong(args[2]);
    out = s -> System.out.println("\n" + s);
    for (Sc sc : scenarios()) {
      if (only != null && !sc.name().contains(only)) continue;
      for (String t : sc.targets()) {
        String path = ROOT + "/db_" + sc.name() + "_" + t; deleteDir(new java.io.File(path));
        String tag = sc.name() + "/" + t;
        out.p("=== " + tag);
        DatabaseFactory f = new DatabaseFactory(path);
        Database db = f.create();
        try {
          createTypes(db, sc.c1ExtendsP());
          for (String s : sc.pre()) { String q = sub(s, t, db); String r = run1(db, q); if (!r.startsWith("OK")) out.p("PRE " + q + " -> " + r); }
          populate(db, new Random(SEED));
          for (String s : sc.post()) { String q = sub(s, t, db); String r = run1(db, q); if (!r.startsWith("OK")) out.p("POST " + q + " -> " + r); }
          var snap0 = snapshot(db);
          checkIndexes(db, tag + "@base");
          String sd0 = schemaDesc(db, t);
          out.p("SCHEMA-BEFORE " + sd0);
          for (String s : sc.change()) { String q = sub(s, t, db); out.p("CHANGE " + q + " -> " + run1(db, q)); }
          String sd1 = schemaDesc(db, t); out.p("SCHEMA-AFTER  " + sd1);
          var snap1 = snapshot(db);
          compareData(tag + "@after", snap0, snap1);
          checkIndexes(db, tag + "@after");
          for (String s : sc.after()) { String q = sub(s, t, db); out.p("AFTER " + q + " -> " + run1(db, q)); }
          sd1 = schemaDesc(db, t);
          var snap1b = snapshot(db);
          checkIndexes(db, tag + "@after-stmts");
          db.close();
          db = f.open();
          String sd2 = schemaDesc(db, t); if (!sd2.equals(sd1)) out.p("DIFF " + tag + " schema-after-reopen: " + sd2);
          var snap2 = snapshot(db);
          compareData(tag + "@reopen-vs-before-reopen", snap1b, snap2);
          checkIndexes(db, tag + "@reopen");
        } catch (Throwable e) { out.p("FATAL " + tag + " " + e); e.printStackTrace(System.out); }
        finally { try { if (db.isOpen()) db.close(); } catch (Throwable ignore) {} f.close(); deleteDir(new java.io.File(path)); }
      }
    }
  }
  static String schemaDesc0(String s) { return s; }
}
