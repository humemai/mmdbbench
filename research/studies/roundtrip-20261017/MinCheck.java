import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import java.io.File;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

/** Minimal cases. java Min.java <dir> */
public class MinCheck {
  static String dir;
  static void out(String s) { System.out.println("RESULT " + s); }
  static String chain(Throwable t) { final StringBuilder b = new StringBuilder(); for (Throwable x = t; x != null; x = x.getCause()) { b.append(x.getClass().getSimpleName()).append(": ").append(String.valueOf(x.getMessage()).replace('\n', ' ')); if (b.length() > 500) break; b.append(" <- "); } return b.toString(); }
  static Database fresh(String n) { final DatabaseFactory f = new DatabaseFactory(dir + "/" + n); if (f.exists()) f.open().drop(); return f.create(); }
  static Database reopenFresh(String n) { return fresh(n); }
  static void exp(Database db, String fmt, String file) { db.command("sql", "EXPORT DATABASE file://" + file + " WITH overwrite = true" + (fmt.equals("jsonl") ? "" : ", format = '" + fmt + "'")).close(); }
  static void imp(Database db, String file) { db.command("sql", "IMPORT DATABASE file://" + new File("exports/" + file).getAbsolutePath()).close(); }

  public static void main(String[] a) throws Exception {
    dir = a[0];
    out("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    danglingLink(); schemaless(); buckets(); graphProps("graphson"); graphProps("graphml"); graphSubtypes();
  }

  /** A: a link to a deleted record. */
  static void danglingLink() {
    try {
      final Database db = fresh("A");
      db.command("sql", "CREATE DOCUMENT TYPE D").close();
      db.command("sql", "CREATE PROPERTY D.uid LONG").close();
      db.command("sql", "CREATE PROPERTY D.lnk LINK").close();
      db.command("sql", "CREATE PROPERTY D.lst LIST OF LINK").close();
      db.begin();
      final MutableDocument y = db.newDocument("D").set("uid", 2L).save();
      db.newDocument("D").set("uid", 1L, "lnk", y.getIdentity(), "lst", List.of(y.getIdentity())).save();
      db.newDocument("D").set("uid", 3L).save();
      db.newDocument("D").set("uid", 4L).save();
      db.commit();
      db.transaction(() -> db.command("sql", "DELETE FROM D WHERE uid = 2").close());
      db.close();
      Database s = new DatabaseFactory(dir + "/A").open();
      out("A source: " + one(s, "SELECT uid, lnk, lst FROM D WHERE uid = 1") + " lnk resolves to " + resolve(s));
      exp(s, "jsonl", "A.jsonl.tgz"); s.close();
      final Database t = fresh("A2"); imp(t, "A.jsonl.tgz");
      out("A import: " + one(t, "SELECT uid, lnk, lst FROM D WHERE uid = 1") + " lnk resolves to " + resolve(t) + " ; uids: " + one(t, "SELECT uid, @rid FROM D ORDER BY uid"));
      t.close();
    } catch (Throwable t) { out("A FAILED " + chain(t)); }
  }
  static String resolve(Database d) {
    try (ResultSet rs = d.query("sql", "SELECT lnk FROM D WHERE uid = 1")) {
      final RID r = (RID) rs.next().getProperty("lnk");
      try { return "uid " + ((Document) d.lookupByRID(r, true)).get("uid"); } catch (Throwable t) { return "nothing (" + t.getClass().getSimpleName() + ")"; }
    }
  }
  static String one(Database db, String sql) {
    try (ResultSet rs = db.query("sql", sql)) { final List<String> l = new ArrayList<>(); while (rs.hasNext()) l.add(rs.next().toJSON().toString()); return l.toString(); } catch (Throwable t) { return t.toString(); }
  }

  /** B: values of undeclared properties and elements of untyped lists/maps. */
  static void schemaless() {
    try {
      final Database db = fresh("B");
      db.command("sql", "CREATE DOCUMENT TYPE D").close();
      final Map<String, Object> vals = new LinkedHashMap<>();
      vals.put("bigdec", new BigDecimal("1.50")); vals.put("long", 3L); vals.put("float", 1.5f); vals.put("short", (short) 7); vals.put("byte", (byte) 5);
      vals.put("date", new Date(1_700_000_000_000L)); vals.put("ldate", LocalDate.of(2026, 1, 2)); vals.put("ldt", LocalDateTime.of(2026, 1, 2, 3, 4, 5, 6_000_000));
      vals.put("instant", Instant.ofEpochSecond(1_700_000_000L, 123_456_789L)); vals.put("bin", new byte[] { 1, 2, 3 });
      db.begin();
      final MutableDocument d = db.newDocument("D");
      vals.forEach(d::set);
      d.set("list", new ArrayList<>(vals.values())); d.set("map", new LinkedHashMap<>(vals));
      d.save(); db.commit();
      exp(db, "jsonl", "B.jsonl.tgz");
      final Database t = fresh("B2"); imp(t, "B.jsonl.tgz");
      final Document x = (Document) db.query("sql", "SELECT FROM D").next().getRecord().get(), y = (Document) t.query("sql", "SELECT FROM D").next().getRecord().get();
      for (String k : vals.keySet()) {
        out("B " + (cls(x.get(k)).equals(cls(y.get(k))) && fpv(x.get(k)).equals(fpv(y.get(k))) ? "same " : "DIFF ") + k + ": " + cls(x.get(k)) + " " + fpv(x.get(k)) + "  ->  " + cls(y.get(k)) + " " + fpv(y.get(k)));
      }
      final List<?> lx = x.getList("list"), ly = y.getList("list");
      int i = 0;
      for (String k : vals.keySet()) { out("B list[" + k + "] " + (cls(lx.get(i)).equals(cls(ly.get(i))) ? "same " : "DIFF ") + cls(lx.get(i)) + " -> " + cls(ly.get(i))); i++; }
      final Map<?, ?> mx = x.getMap("map"), my = y.getMap("map");
      for (String k : vals.keySet()) out("B map[" + k + "] " + (cls(mx.get(k)).equals(cls(my.get(k))) ? "same " : "DIFF ") + cls(mx.get(k)) + " -> " + cls(my.get(k)));
      db.close(); t.close();
    } catch (Throwable t) { out("B FAILED " + chain(t)); }
  }
  static String cls(Object o) { return o == null ? "null" : o.getClass().getSimpleName(); }
  static String fpv(Object o) { return o instanceof byte[] b ? Arrays.toString(b) : o instanceof float[] f ? Arrays.toString(f) : String.valueOf(o); }

  /** C: bucket counts and strategy. */
  static void buckets() {
    try {
      final Database db = fresh("C");
      db.command("sql", "CREATE DOCUMENT TYPE D BUCKETS 3").close();
      db.command("sql", "CREATE VERTEX TYPE V BUCKETS 2").close();
      db.command("sql", "ALTER TYPE D BUCKETSELECTIONSTRATEGY `thread`").close();
      db.begin(); for (int i = 0; i < 10; i++) db.newDocument("D").set("n", i).save(); db.commit();
      out("C source: D buckets " + db.getSchema().getType("D").getBuckets(false).size() + ", V buckets " + db.getSchema().getType("V").getBuckets(false).size() + ", D strategy " + db.getSchema().getType("D").getBucketSelectionStrategy().getName());
      exp(db, "jsonl", "C.jsonl.tgz");
      final Database t = fresh("C2"); imp(t, "C.jsonl.tgz");
      out("C import: D buckets " + t.getSchema().getType("D").getBuckets(false).size() + ", V buckets " + t.getSchema().getType("V").getBuckets(false).size() + ", D strategy " + t.getSchema().getType("D").getBucketSelectionStrategy().getName());
      db.close(); t.close();
    } catch (Throwable t) { out("C FAILED " + chain(t)); }
  }

  /** D: one undeclared property per vertex, exported and imported in a graph format. */
  static void graphProps(String fmt) {
    final Map<String, Object> vals = new LinkedHashMap<>();
    vals.put("bool", true); vals.put("byte", (byte) 5); vals.put("short", (short) 7); vals.put("int", 42); vals.put("long", 3L); vals.put("float", 1.5f); vals.put("double", 2.5);
    vals.put("nan", Double.NaN); vals.put("inf", Double.POSITIVE_INFINITY); vals.put("bigdec", new BigDecimal("1.50")); vals.put("string", "héllo 世界"); vals.put("empty", "");
    vals.put("date", new Date(1_700_000_000_000L)); vals.put("ldate", LocalDate.of(2026, 1, 2)); vals.put("ldt", LocalDateTime.of(2026, 1, 2, 3, 4, 5)); vals.put("instant", Instant.ofEpochSecond(1_700_000_000L, 123_456_789L));
    vals.put("bin", new byte[] { 1, 2, 3 }); vals.put("floats", new float[] { 1f, 2f }); vals.put("list", new ArrayList<>(List.of(1, "a"))); vals.put("map", new LinkedHashMap<>(Map.of("k", "v"))); vals.put("null", null);
    for (var e : vals.entrySet()) {
      final String k = e.getKey();
      try {
        final Database db = fresh("D" + fmt);
        db.command("sql", "CREATE VERTEX TYPE V").close();
        db.begin(); final MutableVertex v = db.newVertex("V").set("id", 1); if (e.getValue() != null) v.set("p", e.getValue()); v.save(); db.commit();
        final String file = "min-" + k + "." + fmt + ".tgz";
        try { exp(db, fmt, file); } catch (Throwable t) { out("D " + fmt + " export " + k + " FAILED " + chain(t)); db.close(); continue; }
        final Database t = fresh("D2" + fmt);
        try { imp(t, file); } catch (Throwable x) { out("D " + fmt + " import " + k + " FAILED " + chain(x)); db.close(); t.close(); continue; }
        Object got = null; String n = "?";
        try (ResultSet rs = t.query("sql", "SELECT FROM V")) { final Document d = (Document) rs.next().getRecord().get(); got = d.get("p"); n = "" + d.getPropertyNames().size(); }
        Object src = null; try (ResultSet rs = db.query("sql", "SELECT FROM V")) { src = ((Document) rs.next().getRecord().get()).get("p"); }
        out("D " + fmt + " " + k + " vs source db: " + (cls(src).equals(cls(got)) && fpv(src).equals(fpv(got)) ? "same " : "CHANGED ") + cls(src) + " " + fpv(src) + " -> " + cls(got) + " " + fpv(got));
        out("D " + fmt + " " + k + ": " + (cls(e.getValue()).equals(cls(got)) && fpv(e.getValue()).equals(fpv(got)) ? "same " : "CHANGED ") + cls(e.getValue()) + " " + fpv(e.getValue()) + " -> " + cls(got) + " " + fpv(got));
        db.close(); t.close();
      } catch (Throwable t) { out("D " + fmt + " " + k + " FAILED " + chain(t)); }
    }
  }

  static String edges(Database t) {
    final List<String> l = new ArrayList<>();
    for (DocumentType ty : t.getSchema().getTypes()) if (ty instanceof EdgeType) { final java.util.Iterator<com.arcadedb.database.Record> it = t.iterateType(ty.getName(), false); while (it.hasNext()) { final Edge e = (Edge) it.next(); l.add(e.getTypeName() + "#" + e.get("id") + ":" + e.getOutVertex().get("id") + "->" + e.getInVertex().get("id")); } }
    Collections.sort(l); return l.toString();
  }
  /** E: vertex and edge subtypes through the graph formats. */
  static void graphSubtypes() {
    for (String fmt : new String[] { "graphml", "graphson" }) {
      try {
        final Database db = fresh("E" + fmt);
        db.command("sql", "CREATE VERTEX TYPE VB").close(); db.command("sql", "CREATE VERTEX TYPE VC EXTENDS VB").close();
        db.command("sql", "CREATE EDGE TYPE EB").close(); db.command("sql", "CREATE EDGE TYPE EC EXTENDS EB").close();
        db.begin(); final MutableVertex a = db.newVertex("VB").set("id", 1).save(), b = db.newVertex("VC").set("id", 2).save();
        a.newEdge("EB", b, "id", 10).save(); b.newEdge("EC", a, "id", 11).save(); a.newEdge("EC", a, "id", 12).save(); db.commit();
        exp(db, fmt, "E." + fmt + ".tgz");
        final Database t = fresh("E2" + fmt); imp(t, "E." + fmt + ".tgz");
        final StringBuilder sb = new StringBuilder();
        for (DocumentType ty : t.getSchema().getTypes()) sb.append(ty.getName()).append(ty.getSuperTypes().stream().map(DocumentType::getName).toList()).append("=").append(t.countType(ty.getName(), false)).append(" ");
        out("E " + fmt + " source VB=1 VC=1 EB=1 EC=2 (VC extends VB, EC extends EB); import types: " + sb + "; edge endpoints: " + edges(t));
        db.close(); t.close();
      } catch (Throwable t) { out("E " + fmt + " FAILED " + chain(t)); }
    }
  }
}
