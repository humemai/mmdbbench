// REMOVE WHEN: the full-text hunt of 2026-10-17 is folded into issues-trail.md
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.schema.*;
import com.arcadedb.query.sql.executor.*;
import org.apache.lucene.analysis.standard.StandardAnalyzer;
import org.apache.lucene.analysis.TokenStream;
import org.apache.lucene.analysis.tokenattributes.CharTermAttribute;
import java.util.*;
import java.nio.file.*;

public class Ft {
  static final String[] VOC = {"alpha","beta","gamma","delta","Alpha","BETA","Gamma","café","cafe","NAÏVE","naive","foo-bar","x_y","it's","e-mail","the","a","42","3.14","日本","", "Delta,","(beta)","alpha.beta","GAMMA!"};
  static final String[] QW = {"alpha","beta","gamma","delta","café","cafe","naïve","naive","foo","bar","e","mail","42","the","x_y","it's"};
  static Database db; static Random r; static int bad = 0; static String phase;
  static StandardAnalyzer an = new StandardAnalyzer();

  static Set<String> toks(Object v) throws Exception {
    Set<String> s = new HashSet<>();
    if (v == null) return s;
    Collection<?> c = v instanceof Collection<?> cc ? cc : List.of(v);
    for (Object o : c) { if (o == null) continue;
      try (TokenStream ts = an.tokenStream("contents", o.toString())) { ts.reset(); CharTermAttribute a = ts.getAttribute(CharTermAttribute.class); while (ts.incrementToken()) s.add(a.toString()); ts.end(); } }
    return s;
  }
  static String text(int max) {
    int n = r.nextInt(max + 1); if (r.nextInt(12) == 0) return r.nextInt(2) == 0 ? null : "";
    StringBuilder b = new StringBuilder(); for (int i = 0; i < n; i++) { if (i > 0) b.append(r.nextInt(5) == 0 ? "  " : " "); b.append(VOC[r.nextInt(VOC.length)]); } return b.toString();
  }
  static Set<String> rids(String sql, Object... p) {
    Set<String> s = new TreeSet<>();
    try (ResultSet rs = db.query("sql", sql, p)) { while (rs.hasNext()) { Result x = rs.next(); s.add(x.getIdentity().get().toString()); } }
    return s;
  }
  // type, indexed props, query templates
  static void check(String type, String[] props, boolean list) throws Exception {
    Map<String, Set<String>>[] per = new Map[props.length];
    List<Document> all = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "select from " + type)) { while (rs.hasNext()) all.add(rs.next().toElement()); }
    Map<String, Set<String>> oracleAny = new HashMap<>(); Map<String, Map<String, Set<String>>> oracleF = new HashMap<>();
    for (Document d : all) for (String p : props) { for (String t : toks(d.get(p))) { oracleAny.computeIfAbsent(t, k -> new TreeSet<>()).add(d.getIdentity().toString()); oracleF.computeIfAbsent(p, k -> new HashMap<>()).computeIfAbsent(t, k -> new TreeSet<>()).add(d.getIdentity().toString()); } }
    String ix = null; for (Index i : db.getSchema().getIndexes()) if (i instanceof TypeIndex && i.getTypeName().equals(type) && i.getType() == Schema.INDEX_TYPE.FULL_TEXT) ix = i.getName();
    if (ix == null) { System.out.println("no FT index on " + type); return; }
    System.out.println("index name " + ix);
    for (String w : QW) {
      Set<String> qt = toks(w); if (qt.size() != 1) continue; String t = qt.iterator().next();
      Set<String> exp = oracleAny.getOrDefault(t, Set.of());
      cmp(type, "SEARCH_INDEX(" + ix + ", " + w + ")", w, exp, rids("select from " + type + " where SEARCH_INDEX('" + ix + "', ?) = true", w));
      cmp(type, "SEARCH_FIELDS([" + String.join(",", props) + "], " + w + ")", w, exp, rids("select from " + type + " where SEARCH_FIELDS(" + arr(props) + ", ?) = true", w));
      long cnt; try (ResultSet rs = db.query("sql", "select count(*) as c from " + type + " where SEARCH_INDEX('" + ix + "', ?) = true", w)) { cnt = ((Number) rs.next().getProperty("c")).longValue(); }
      if (cnt != exp.size()) report(type, "COUNT " + w, "count=" + cnt + " expected=" + exp.size());
      if (props.length > 1) for (String p : props)
        cmp(type, "SEARCH_INDEX(" + ix + ", " + p + ":" + w + ")", w, oracleF.getOrDefault(p, Map.of()).getOrDefault(t, Set.of()), rids("select from " + type + " where SEARCH_INDEX('" + ix + "', ?) = true", p + ":" + w));
    }
    // score sanity
    try (ResultSet rs = db.query("sql", "select $score as s from " + type + " where SEARCH_INDEX('" + ix + "', 'alpha') = true")) { while (rs.hasNext()) { Object s = rs.next().getProperty("s"); if (s == null || ((Number) s).floatValue() <= 0) { report(type, "SCORE alpha", "score=" + s); break; } } }
  }
  static String arr(String[] p) { StringBuilder b = new StringBuilder("["); for (int i = 0; i < p.length; i++) b.append(i > 0 ? "," : "").append("'").append(p[i]).append("'"); return b.append("]").toString(); }
  static void cmp(String type, String form, String w, Set<String> exp, Set<String> got) {
    if (exp.equals(got)) return;
    Set<String> extra = new TreeSet<>(got); extra.removeAll(exp); Set<String> miss = new TreeSet<>(exp); miss.removeAll(got);
    report(type, form, "extra(returned, no longer contains)=" + extra.size() + " " + head(extra) + " missing=" + miss.size() + " " + head(miss) + " expected=" + exp.size() + " got=" + got.size());
  }
  static String head(Set<String> s) { return s.stream().limit(4).toList().toString(); }
  static void report(String type, String form, String msg) { bad++; System.out.println("CANDIDATE phase=" + phase + " type=" + type + " " + form + " " + msg); }
  static void all(String ph) throws Exception {
    phase = ph; int b = bad;
    check("D1", new String[] { "txt" }, false); check("D2", new String[] { "a", "b" }, false); check("D3", new String[] { "tags" }, true);
    System.out.println("phase " + ph + " docs=" + db.countType("D1", true) + "/" + db.countType("D2", true) + "/" + db.countType("D3", true) + " candidates=" + (bad - b));
  }
  static List<String> tagList() { if (r.nextInt(8) == 0) return null; List<String> l = new ArrayList<>(); int n = r.nextInt(4); for (int i = 0; i < n; i++) { String v = r.nextInt(10) == 0 ? null : VOC[r.nextInt(VOC.length)]; if (System.getProperty("nodup") != null && v != null) { try { Set<String> seen = new HashSet<>(); for (String o : l) if (o != null) seen.addAll(toks(o)); if (!Collections.disjoint(seen, toks(v))) continue; } catch (Exception e) { throw new RuntimeException(e); } } l.add(v); } return l; }
  static void ins(int id) {
    db.newDocument("D1").set("id", id).set("txt", text(8)).save();
    db.newDocument("D2").set("id", id).set("a", text(5)).set("b", text(5)).save();
    db.newDocument("D3").set("id", id).set("tags", tagList()).save();
  }
  static List<Document> sample(String t, int n) {
    List<Document> l = new ArrayList<>(); try (ResultSet rs = db.query("sql", "select from " + t + " order by id")) { while (rs.hasNext()) l.add(rs.next().toElement()); }
    Collections.shuffle(l, r); return l.subList(0, Math.min(n, l.size()));
  }
  static void mutate(boolean upd, boolean del, int n) {
    for (String t : new String[] { "D1", "D2", "D3" }) for (Document d : sample(t, n)) {
      MutableDocument m = d.modify();
      if (del && r.nextInt(3) == 0) { m.delete(); continue; }
      if (upd) { if (t.equals("D1")) m.set("txt", text(8)); else if (t.equals("D2")) { if (r.nextBoolean()) m.set("a", text(5)); else m.set("b", text(5)); } else m.set("tags", tagList()); m.save(); }
    }
  }
  static void compactAll() throws Exception {
    for (Index i : db.getSchema().getIndexes()) if (i instanceof TypeIndex ti) for (Index s : ti.getIndexesOnBuckets()) if (s instanceof IndexInternal ii && ii.getName().contains("D")) { try { ii.compact(); } catch (Throwable e) { System.out.println("compact " + s.getName() + " " + e); } }
  }
  public static void main(String[] a) throws Exception {
    long seed = Long.parseLong(a[0]); int n = Integer.parseInt(a[1]); String path = a[2]; r = new Random(seed);
    GlobalConfiguration.INDEX_COMPACTION_MIN_PAGES_SCHEDULE.setValue(1); GlobalConfiguration.INDEX_COMPACTION_RAM_MB.setValue(2);
    try (DatabaseFactory f = new DatabaseFactory(path)) {
      if (f.exists()) f.open().drop();
      db = f.create();
      db.transaction(() -> {
        for (String t : new String[] { "D1", "D2", "D3" }) { DocumentType ty = db.getSchema().createDocumentType(t); ty.createProperty("id", Type.INTEGER); db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, t, "id"); }
        db.getSchema().getType("D1").createProperty("txt", Type.STRING); db.getSchema().getType("D2").createProperty("a", Type.STRING); db.getSchema().getType("D2").createProperty("b", Type.STRING);
        db.getSchema().getType("D3").createProperty("tags", Type.LIST);
      });
      db.command("sql", "CREATE INDEX ON D1 (txt) FULL_TEXT");
      db.command("sql", "CREATE INDEX ON D2 (a, b) FULL_TEXT");
      try { db.command("sql", "CREATE INDEX ON D3 (tags BY ITEM) FULL_TEXT"); } catch (Throwable e) { System.out.println("D3 index: " + e); }
      int id = 0;
      for (int b = 0; b < 4; b++) { final int base = id; db.transaction(() -> { for (int i = 0; i < n / 4; i++) ins(base + i); }); id += n / 4; }
      all("load");
      db.transaction(() -> mutate(true, false, n / 3)); all("update");
      db.transaction(() -> mutate(false, true, n / 3)); all("delete");
      db.begin(); mutate(true, true, n / 3); for (int i = 0; i < 20; i++) ins(100000 + i); db.rollback(); all("rollback");
      // failed tx: inserts then duplicate id
      db.begin(); try { for (int i = 0; i < 20; i++) ins(200000 + i); mutate(true, false, 20); ins(200000); db.commit(); System.out.println("failed tx did NOT fail"); } catch (Throwable e) { System.out.println("failed tx: " + e.getClass().getSimpleName()); if (db.isTransactionActive()) db.rollback(); }
      all("failedtx");
      db.close(); db = f.open(); all("reopen");
      int nid = 300000;
      for (int k = 0; k < 400; k++) { final int base = nid; db.transaction(() -> { ins(base); ins(base + 1); if (k_up()) mutate(true, false, 3); }); nid += 2; if (k % 100 == 99) { Thread.sleep(1500); all("smalltx" + k); } }
      db.transaction(() -> mutate(true, true, n / 3)); Thread.sleep(3000); all("bgcompact");
      compactAll(); all("explicit-compact");
      db.close(); db = f.open(); all("reopen2");
      db.close();
    }
    System.out.println("TOTAL candidates=" + bad); System.exit(0);
  }
  static boolean k_up() { return r.nextInt(3) == 0; }
}
