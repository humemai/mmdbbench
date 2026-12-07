import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.Index;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import java.io.File;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

/** Round trips (BACKUP/restore, EXPORT/IMPORT jsonl, graphml, graphson) of a wide database; every difference prints a RESULT line. java RoundTrip.java <dir> */
public class RoundTrip {
  static final int N = 400;
  static String dir;

  static void out(String s) { System.out.println("RESULT " + s); }

  static void ddl(Database db, String s) {
    try { db.command("sql", s).close(); } catch (Throwable t) { out("DDL FAILED: " + s + " -> " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' ')); }
  }

  public static void main(String[] a) throws Exception {
    dir = a[0];
    out("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(dir + "/src");
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    build(db);
    final Map<String, Map<String, String>> s0 = snapshot(db);
    final List<String> sch0 = schemaDump(db), q0 = answers(db), g0 = gav(db);
    out("source records: " + counts(s0));
    out("source schema lines: " + sch0.size() + ", gav: " + g0);

    // 1 backup/restore
    try {
      try (ResultSet rs = db.command("sql", "BACKUP DATABASE")) { out("backup: " + rs.next().toJSON()); }
      db.close();
      final File[] arch = new File(dir + "/backups/src").listFiles();
      final DatabaseFactory rf = new DatabaseFactory(dir + "/restored");
      if (rf.exists()) rf.open().drop();
      new com.arcadedb.integration.restore.Restore("file://" + arch[0].getAbsolutePath(), dir + "/restored").restoreDatabase();
      try (Database r = rf.open()) { compare("backup-restore", s0, sch0, q0, g0, r, true); }
    } catch (Throwable t) { out("backup-restore FAILED " + t); t.printStackTrace(System.out); }

    for (String fmt : new String[] { "jsonl", "graphml", "graphson" }) {
      final String name = "rt." + fmt + ".tgz";
      try (Database src = f.open()) {
        try (ResultSet rs = src.command("sql", "EXPORT DATABASE file://" + name + " WITH format = '" + fmt + "', overwrite = true")) { out("export " + fmt + ": " + rs.next().toJSON()); }
      } catch (Throwable t) { out("export " + fmt + " FAILED " + chain(t)); continue; }
      final DatabaseFactory imf = new DatabaseFactory(dir + "/imp-" + fmt);
      if (imf.exists()) imf.open().drop();
      try (Database im = imf.create()) {
        try {
          im.command("sql", "IMPORT DATABASE file://" + new File("exports/" + name).getAbsolutePath()).close();
        } catch (Throwable t) { out("import " + fmt + " FAILED " + chain(t)); continue; }
        compare("export-import-" + fmt, s0, sch0, q0, g0, im, false);
      } catch (Throwable t) { out("export-import-" + fmt + " FAILED " + t); t.printStackTrace(System.out); }
    }
  }

  static void build(Database db) {
    for (String s : new String[] {
        "CREATE DOCUMENT TYPE Base", "CREATE PROPERTY Base.uid LONG", "CREATE INDEX ON Base (uid) UNIQUE",
        "CREATE DOCUMENT TYPE T EXTENDS Base BUCKETS 3",
        "CREATE PROPERTY T.s STRING", "CREATE PROPERTY T.i INTEGER", "CREATE PROPERTY T.l LONG", "CREATE PROPERTY T.sh SHORT", "CREATE PROPERTY T.bt BYTE",
        "CREATE PROPERTY T.f FLOAT", "CREATE PROPERTY T.d DOUBLE", "CREATE PROPERTY T.dec DECIMAL", "CREATE PROPERTY T.b BOOLEAN",
        "CREATE PROPERTY T.dt DATE", "CREATE PROPERTY T.ts DATETIME", "CREATE PROPERTY T.tss DATETIME_SECOND", "CREATE PROPERTY T.tsn DATETIME_NANOS", "CREATE PROPERTY T.tsm DATETIME_MICROS",
        "CREATE PROPERTY T.bin BINARY", "CREATE PROPERTY T.lst LIST", "CREATE PROPERTY T.tags LIST OF STRING", "CREATE PROPERTY T.mp MAP", "CREATE PROPERTY T.emb EMBEDDED",
        "CREATE PROPERTY T.lnk LINK", "CREATE PROPERTY T.ll LIST OF LINK", "CREATE PROPERTY T.vec ARRAY_OF_FLOATS", "CREATE PROPERTY T.txt STRING", "CREATE PROPERTY T.h LONG", "CREATE PROPERTY T.nul STRING",
        "CREATE INDEX ON T (s) NOTUNIQUE", "CREATE INDEX ON T (i) NOTUNIQUE", "CREATE INDEX ON T (txt) FULL_TEXT", "CREATE INDEX ON T (h) NOTUNIQUE_HASH",
        "CREATE INDEX ON T (tags BY ITEM) NOTUNIQUE", "CREATE INDEX ON T (l, sh) NOTUNIQUE",
        "CREATE DOCUMENT TYPE C",
        "CREATE PROPERTY C.uid LONG", "CREATE PROPERTY C.m STRING (mandatory true, notnull true)", "CREATE PROPERTY C.ro STRING (readonly true)",
        "CREATE PROPERTY C.mm INTEGER (min 5, max 100)", "CREATE PROPERTY C.df STRING (default 'dflt')", "CREATE PROPERTY C.dd DATETIME (default sysdate())",
        "CREATE PROPERTY C.rx STRING (regexp '^[a-z]+$')", "CREATE PROPERTY C.ms STRING (min 2, max 8)", "CREATE INDEX ON C (uid) UNIQUE", "CREATE INDEX ON C (m, mm) UNIQUE",
        "CREATE VERTEX TYPE VBase", "CREATE PROPERTY VBase.uid LONG", "CREATE INDEX ON VBase (uid) UNIQUE", "CREATE VERTEX TYPE VChild EXTENDS VBase BUCKETS 2",
        "CREATE PROPERTY VChild.name STRING", "CREATE PROPERTY VChild.ev DATETIME_MICROS", "CREATE INDEX ON VChild (name) NOTUNIQUE",
        "CREATE EDGE TYPE EBase", "CREATE PROPERTY EBase.uid LONG", "CREATE EDGE TYPE EChild EXTENDS EBase", "CREATE PROPERTY EChild.w DOUBLE", "CREATE PROPERTY EChild.note STRING",
        "CREATE TIMESERIES TYPE TS TIMESTAMP ts TAGS (host STRING) FIELDS (v DOUBLE, n INTEGER)" })
      ddl(db, s);
    final Random r = new Random(41);
    final String[] strings = { "héllo 世界 🎉", "", "with \"quotes\", a \\ backslash,\na newline\tand a tab", "x".repeat(10_000), "\u0000nul", "ﬀ ligature, İ dotted, ß", "astral \uD83D\uDE00 pair", "<xml>&amp;</xml>" };
    final float[] floats = { Float.NaN, -0.0f, Float.POSITIVE_INFINITY, Float.MIN_VALUE, 1.5f };
    final double[] doubles = { Double.NaN, -0.0, Double.NEGATIVE_INFINITY, 1e-308, Double.MAX_VALUE };
    final String[] words = { "alpha", "beta", "gamma", "delta", "epsilon" };
    final List<RID> rids = new ArrayList<>();
    db.begin();
    for (int i = 0; i < N; i++) {
      final MutableDocument d = db.newDocument("T");
      d.set("uid", (long) i);
      if (i % 11 != 0) d.set("s", strings[i % strings.length]);
      d.set("i", i % 2 == 0 ? Integer.MIN_VALUE + i : Integer.MAX_VALUE - i, "l", i % 2 == 0 ? Long.MIN_VALUE + i : Long.MAX_VALUE - i);
      d.set("sh", (short) (i % 30000), "bt", (byte) (i % 250 - 125), "f", floats[i % 5], "d", doubles[i % 5]);
      d.set("dec", new BigDecimal(i % 3 == 0 ? "123.4500" : i % 3 == 1 ? "-0.000001" : "1E+3").setScale(i % 3 == 2 ? 0 : 6 + i % 2, java.math.RoundingMode.HALF_UP), "b", i % 3 == 0);
      d.set("dt", LocalDate.of(1900 + i % 300, 1 + i % 12, 1 + i % 28));
      d.set("ts", new Date(1_700_000_000_000L + i * 1_001L));
      d.set("tss", LocalDateTime.of(2026, 1, 1, 0, 0, 0).plusSeconds(i));
      d.set("tsn", Instant.ofEpochSecond(1_700_000_000L + i, 123_456_789L + i));
      d.set("tsm", LocalDateTime.of(2026, 1, 1, 0, 0).plusNanos(i * 1_001_000L));
      final byte[] bin = i % 7 == 0 ? new byte[0] : new byte[16 + i % 50];
      r.nextBytes(bin);
      d.set("bin", bin);
      d.set("lst", new ArrayList<>(Arrays.asList(1, "a", null, 2.5, List.of("n", 2), Map.of("k", "v"), 3L, 1.5f, true)));
      d.set("tags", new ArrayList<>(List.of(words[i % 5], words[(i + 1) % 5], "t" + i)));
      final Map<String, Object> mp = new LinkedHashMap<>();
      mp.put("a", i); mp.put("nul", null); mp.put("nested", Map.of("deep", List.of(1, 2, 3))); mp.put("", "emptykey");
      d.set("mp", mp);
      d.newEmbeddedDocument("T", "emb").set("inner", "embedded " + i, "n", (double) i / 3);
      if (i > 0) d.set("lnk", rids.get(i - 1));
      if (i > 2) d.set("ll", new ArrayList<>(List.of(rids.get(i - 1), rids.get(i - 2), rids.get(0))));
      final float[] v = new float[16];
      for (int k = 0; k < 16; k++) v[k] = r.nextFloat() * 2 - 1;
      d.set("vec", v);
      d.set("txt", words[i % 5] + " " + words[(i * 7) % 5] + " record" + i);
      d.set("h", (long) (i % 97));
      d.set("nul", (String) null);
      // schemaless
      d.set("free_s", "free" + i); d.set("free_i", i); d.set("free_l", List.of(i, "x")); d.set("free_dt", new Date(86_400_000L * i)); d.set("free_bd", new BigDecimal("1.50"));
      d.save();
      rids.add(d.getIdentity());
    }
    db.commit();
    ddl(db, "CREATE INDEX ON T (vec) LSM_VECTOR METADATA { \"dimensions\": 16, \"similarity\": \"COSINE\" }");
    db.transaction(() -> db.command("sql", "DELETE FROM T WHERE uid % 13 = 5").close());
    db.transaction(() -> {
      for (int i = 0; i < 40; i++) {
        final MutableDocument c = db.newDocument("C").set("uid", (long) i, "m", "m" + (i % 10), "mm", 5 + i, "ro", "ro" + i, "rx", "abc", "ms", "abcd");
        c.save();
      }
    });
    db.transaction(() -> {
      final List<MutableVertex> vs = new ArrayList<>();
      for (int i = 0; i < 120; i++)
        vs.add(db.newVertex(i % 2 == 0 ? "VChild" : "VBase").set("uid", (long) i).set(i % 2 == 0 ? "name" : "nm", "p" + i).save());
      for (int i = 0; i < 120; i++) {
        vs.get(i).set("ev", LocalDateTime.of(2026, 1, 1, 0, 0).plusNanos(i * 1_001_000L));
        vs.get(i).save();
      }
      int e = 0;
      for (int i = 0; i < 120; i++) {
        for (int k = 1; k <= 3; k++)
          vs.get(i).newEdge("EChild", vs.get((i * k + 7) % 120), "uid", (long) e++, "w", i * 0.5 + k, "note", "n" + e);
        vs.get(i).newEdge("EChild", vs.get(i), "uid", (long) e++, "w", -1.0, "note", "self");
        vs.get(i).newEdge("EBase", vs.get((i + 1) % 120), "uid", (long) e++);
        vs.get(i).newEdge("EChild", vs.get((i + 1) % 120), "uid", (long) e++, "w", 9.0, "note", "multi-a");
        vs.get(i).newEdge("EChild", vs.get((i + 1) % 120), "uid", (long) e++, "w", 9.0, "note", "multi-b");
      }
    });
    db.transaction(() -> db.command("sql", "DELETE FROM VBase WHERE uid = 13").close());
    for (int i = 0; i < 200; i++)
      ddl2(db, "INSERT INTO TS SET ts = " + (1_700_000_000_000L + i * 1000L) + ", host = 'h" + (i % 4) + "', v = " + (i * 0.25) + ", n = " + i);
    ddl(db, "CREATE GRAPH ANALYTICAL VIEW gav1 VERTEX TYPES (VBase, VChild) EDGE TYPES (EChild) PROPERTIES (uid) EDGE PROPERTIES (w) UPDATE MODE SYNCHRONOUS COMPACTION THRESHOLD 777");
  }

  static void ddl2(Database db, String s) { try { db.transaction(() -> db.command("sql", s).close()); } catch (Throwable t) { out("INSERT FAILED " + s + " -> " + t); } }

  static String fp(Object v, Database db) {
    if (v == null) return "null";
    if (v instanceof byte[] x) return "byte[]" + Arrays.toString(x);
    if (v instanceof float[] x) return "float[]" + Arrays.toString(x);
    if (v instanceof Float x) return "Float:" + Float.floatToRawIntBits(x);
    if (v instanceof Double x) return "Double:" + Double.doubleToRawLongBits(x);
    if (v instanceof BigDecimal x) return "BigDecimal:" + x.toPlainString() + "/scale" + x.scale();
    if (v instanceof Collection<?> l) { final StringBuilder b = new StringBuilder(v.getClass().getSimpleName().startsWith("Array") || v instanceof List ? "List[" : "Coll["); for (Object o : l) b.append(fp(o, db)).append(','); return b.append(']').toString(); }
    if (v instanceof Map<?, ?> m) { final StringBuilder b = new StringBuilder("Map{"); for (Object k : new TreeSet<>(m.keySet())) b.append(k).append(':').append(fp(m.get(k), db)).append(','); return b.append('}').toString(); }
    if (v instanceof EmbeddedDocument e) { final StringBuilder b = new StringBuilder("Emb:" + e.getTypeName() + "{"); for (String p : new TreeSet<>(e.getPropertyNames())) b.append(p).append(':').append(fp(e.get(p), db)).append(','); return b.append('}').toString(); }
    if (v instanceof RID rid) { try { return "Link->" + ((Document) db.lookupByRID(rid, true)).get("uid"); } catch (Throwable t) { return "Link->DANGLING"; } }
    if (v instanceof Date d) return "Date:" + d.getTime();
    return v.getClass().getSimpleName() + ":" + v;
  }

  /** key "Kind:uid" -> properties fingerprint map (as "prop=fp" sorted lines) */
  static Map<String, Map<String, String>> snapshot(Database db) {
    final Map<String, Map<String, String>> out = new TreeMap<>();
    for (String type : new String[] { "T", "C", "VBase", "EBase" }) {
      try (ResultSet rs = db.query("sql", "SELECT FROM " + type)) {
        while (rs.hasNext()) {
          final Document d = (Document) rs.next().getRecord().get();
          final Map<String, String> m = new TreeMap<>();
          m.put("@type", d.getTypeName());
          for (String p : d.getPropertyNames()) m.put(p, fp(d.get(p), db));
          if (d instanceof Edge e) { m.put("@out", String.valueOf(e.getOutVertex().get("uid"))); m.put("@in", String.valueOf(e.getInVertex().get("uid"))); }
          if (d instanceof Vertex v) { m.put("@outdeg", "" + v.countEdges(Vertex.DIRECTION.OUT)); m.put("@indeg", "" + v.countEdges(Vertex.DIRECTION.IN)); }
          out.put(type + ":" + d.get("uid") + (d instanceof Edge ? "" : ""), m);
        }
      } catch (Throwable t) { out.put("ERR:" + type, Map.of("e", t.toString())); }
    }
    try (ResultSet rs = db.query("sql", "SELECT FROM TS ORDER BY ts")) {
      int i = 0;
      while (rs.hasNext()) { final Result x = rs.next(); final Map<String, String> m = new TreeMap<>(); for (String p : x.getPropertyNames()) m.put(p, fp(x.getProperty(p), db)); out.put("TS:" + (i++), m); }
    } catch (Throwable t) { out.put("ERR:TS", Map.of("e", t.toString())); }
    return out;
  }

  static String counts(Map<String, Map<String, String>> s) {
    final Map<String, Integer> c = new TreeMap<>();
    s.forEach((k, v) -> c.merge(k.substring(0, k.indexOf(':')) + "/" + v.getOrDefault("@type", "?"), 1, Integer::sum));
    return c.toString();
  }

  static List<String> schemaDump(Database db) {
    final List<String> l = new ArrayList<>();
    final Schema sc = db.getSchema();
    for (DocumentType t : sc.getTypes()) {
      final StringBuilder b = new StringBuilder("type " + t.getName() + " kind=" + t.getClass().getSimpleName().replace("Local", "") + " supers=");
      final List<String> sup = new ArrayList<>(); for (DocumentType s : t.getSuperTypes()) sup.add(s.getName()); Collections.sort(sup);
      b.append(sup).append(" buckets=").append(t.getBuckets(false).size());
      l.add(b.toString());
      for (Property p : t.getProperties()) {
        l.add("  prop " + t.getName() + "." + p.getName() + " " + p.getType() + " of=" + p.getOfType() + " mand=" + p.isMandatory() + " notnull=" + p.isNotNull() + " ro=" + p.isReadonly()
            + " min=" + p.getMin() + " max=" + p.getMax() + " def=" + p.getDefaultValueDefinition() + " rx=" + p.getRegexp());
      }
    }
    final Map<String, Long> idx = new TreeMap<>();
    for (Index ix : sc.getIndexes()) {
      if (ix.getName().contains("TS") && ix.getTypeName() != null && ix.getTypeName().equals("TS")) continue;
      final String key = "  index " + ix.getTypeName() + " " + ix.getPropertyNames() + " " + ix.getType() + " unique=" + ix.isUnique() + " nulls=" + ix.getNullStrategy();
      long n = 0; try { n = ix.countEntries(); } catch (Throwable t) { n = -1; }
      idx.merge(key, n, Long::sum);
    }
    idx.forEach((k, v) -> l.add(k + " entries=" + v));
    return l;
  }

  static List<String> gav(Database db) {
    final List<String> l = new ArrayList<>();
    try {
      final String js = ((LocalSchema) db.getSchema()).toJSON().toString();
      final int i = js.indexOf("graphAnalyticalViews");
      l.add(i < 0 ? "none" : js.substring(i, Math.min(js.length(), i + 600)));
    } catch (Throwable t) { l.add("ERR " + t); }
    return l;
  }

  static String one(Database db, String sql, Object... args) {
    try (ResultSet rs = db.query("sql", sql, args)) {
      final List<String> l = new ArrayList<>(); while (rs.hasNext()) { final Result x = rs.next(); l.add(x.toJSON().toString()); } Collections.sort(l); return String.valueOf(l.size() > 8 ? l.subList(0, 8) + "...(" + l.size() + ")" : l);
    } catch (Throwable t) { return t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' '); }
  }

  static String tryWrite(Database db, String sql) {
    try { db.begin(); db.command("sql", sql).close(); db.commit(); return "accepted"; } catch (Throwable t) { try { db.rollback(); } catch (Throwable ignore) {} return "rejected " + t.getClass().getSimpleName(); }
  }

  static List<String> answers(Database db) {
    final List<String> o = new ArrayList<>();
    o.add("uid=17 " + one(db, "SELECT uid, s, i FROM T WHERE uid = 17"));
    o.add("uid range " + one(db, "SELECT uid FROM T WHERE uid BETWEEN 100 AND 112 ORDER BY uid"));
    o.add("i>0 count " + one(db, "SELECT count(*) AS c FROM T WHERE i > 0"));
    o.add("i<-2e9 " + one(db, "SELECT uid FROM T WHERE i < -2147483000 ORDER BY uid"));
    o.add("composite l,sh " + one(db, "SELECT uid FROM T WHERE l = -9223372036854775808 AND sh = 0"));
    o.add("by item tags " + one(db, "SELECT count(*) AS c FROM T WHERE tags CONTAINS 'gamma'"));
    o.add("by item tags t77 " + one(db, "SELECT uid FROM T WHERE tags CONTAINS 't77'"));
    o.add("fulltext " + one(db, "SELECT count(*) AS c FROM T WHERE SEARCH_INDEX('T[txt]', 'gamma') = true"));
    o.add("hash h=7 " + one(db, "SELECT count(*) AS c FROM T WHERE h = 7"));
    o.add("s unicode " + one(db, "SELECT count(*) AS c FROM T WHERE s = ?", "héllo 世界 🎉"));
    o.add("subtype lookup " + one(db, "SELECT count(*) AS c FROM Base WHERE uid = 17"));
    o.add("C composite " + one(db, "SELECT uid FROM C WHERE m = 'm3' AND mm = 8"));
    o.add("VChild name " + one(db, "SELECT uid FROM VChild WHERE name = 'p42'"));
    o.add("vbase poly " + one(db, "SELECT count(*) AS c FROM VBase WHERE uid = 42"));
    o.add("traverse " + one(db, "SELECT uid FROM (SELECT expand(out('EChild')) FROM VBase WHERE uid = 5) ORDER BY uid"));
    o.add("traverse in/EBase " + one(db, "SELECT count(*) AS c FROM (SELECT expand(in('EBase')) FROM VBase WHERE uid = 5)"));
    o.add("TS agg " + one(db, "SELECT count(*) AS c, sum(v) AS s, max(n) AS mx FROM TS"));
    o.add("TS range " + one(db, "SELECT count(*) AS c FROM TS WHERE ts BETWEEN 1700000010000 AND 1700000020000"));
    final Random r = new Random(3);
    for (int q = 0; q < 5; q++) {
      final StringBuilder v = new StringBuilder();
      for (int k = 0; k < 16; k++) v.append(k == 0 ? "" : ", ").append(r.nextFloat() * 2 - 1);
      final List<Object> ids = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT uid FROM (SELECT expand(vectorNeighbors('T[vec]', [" + v + "], 10, 200)))")) { while (rs.hasNext()) ids.add(rs.next().getProperty("uid")); }
      catch (Throwable t) { ids.add(t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' ')); }
      o.add("vector q" + q + " " + ids);
    }
    // constraints and uniqueness must still be enforced (each probe rolls back or is removed after)
    o.add("dup uid T " + tryWrite(db, "INSERT INTO T SET uid = 17"));
    o.add("dup uid via subtype C " + tryWrite(db, "INSERT INTO C SET uid = 3, m = 'zz', mm = 50"));
    o.add("dup composite C " + tryWrite(db, "INSERT INTO C SET uid = 900, m = 'm3', mm = 8"));
    o.add("missing mandatory " + tryWrite(db, "INSERT INTO C SET uid = 901, mm = 50"));
    o.add("null notnull " + tryWrite(db, "INSERT INTO C SET uid = 902, m = null, mm = 50"));
    o.add("min violated " + tryWrite(db, "INSERT INTO C SET uid = 903, m = 'q', mm = 4"));
    o.add("max violated " + tryWrite(db, "INSERT INTO C SET uid = 904, m = 'q', mm = 101"));
    o.add("regexp violated " + tryWrite(db, "INSERT INTO C SET uid = 905, m = 'q', mm = 50, rx = 'ABC'"));
    o.add("string max len " + tryWrite(db, "INSERT INTO C SET uid = 906, m = 'q', mm = 50, ms = 'abcdefghijk'"));
    o.add("readonly update " + tryWrite(db, "UPDATE C SET ro = 'changed' WHERE uid = 1"));
    o.add("default applied " + one(db, "SELECT df, dd IS NOT NULL AS hasdd FROM C WHERE uid = 1"));
    o.add("new vertex bucket sel " + tryWrite(db, "CREATE VERTEX VChild SET uid = 5000, name = 'zz'"));
    try { db.begin(); db.command("sql", "DELETE FROM VChild WHERE uid = 5000").close(); db.commit(); } catch (Throwable t) { try { db.rollback(); } catch (Throwable ig) {} }
    return o;
  }

  static void compare(String what, Map<String, Map<String, String>> s0, List<String> sch0, List<String> q0, List<String> g0, Database r, boolean full) {
    final Map<String, Map<String, String>> s1 = snapshot(r);
    out(what + ": restored records: " + counts(s1));
    final Set<String> missing = new TreeSet<>(s0.keySet()); missing.removeAll(s1.keySet());
    final Set<String> extra = new TreeSet<>(s1.keySet()); extra.removeAll(s0.keySet());
    if (!missing.isEmpty()) out(what + ": " + missing.size() + " records missing, e.g. " + missing.stream().limit(3).toList());
    if (!extra.isEmpty()) out(what + ": " + extra.size() + " extra records, e.g. " + extra.stream().limit(3).toList());
    final Map<String, Integer> cnt = new TreeMap<>(); final Map<String, String> ex = new TreeMap<>();
    int recDiff = 0;
    for (var e : s0.entrySet()) {
      final Map<String, String> y = s1.get(e.getKey()); if (y == null) continue;
      final String kind = e.getKey().substring(0, e.getKey().indexOf(':'));
      final Set<String> ps = new TreeSet<>(e.getValue().keySet()); ps.addAll(y.keySet());
      boolean d = false;
      for (String p : ps) {
        final String fx = e.getValue().getOrDefault(p, "<absent>"), fy = y.getOrDefault(p, "<absent>");
        if (!fx.equals(fy)) { d = true; final String k = kind + "." + p; cnt.merge(k, 1, Integer::sum); ex.putIfAbsent(k, cut(fx) + "  ->  " + cut(fy) + " (" + e.getKey() + ")"); }
      }
      if (d) recDiff++;
    }
    cnt.forEach((k, c) -> out(what + ": property " + k + " differs in " + c + " records, e.g. " + ex.get(k)));
    out(what + ": " + recDiff + " records differ");
    final List<String> sch1 = schemaDump(r);
    for (String l : sch0) if (!sch1.contains(l)) out(what + ": schema line lost/changed: " + l);
    for (String l : sch1) if (!sch0.contains(l)) out(what + ": schema line new: " + l);
    final List<String> g1 = gav(r);
    if (!g0.equals(g1)) out(what + ": GAV differs: " + cut(g0.toString()) + "  ->  " + cut(g1.toString()));
    final List<String> q1 = answers(r);
    int qd = 0;
    for (int i = 0; i < Math.max(q0.size(), q1.size()); i++) { final String x = i < q0.size() ? q0.get(i) : "-", y = i < q1.size() ? q1.get(i) : "-"; if (!x.equals(y)) { qd++; out(what + ": answer differs: " + cut(x) + "  VS  " + cut(y)); } }
    out(what + (recDiff == 0 && missing.isEmpty() && extra.isEmpty() && qd == 0 ? " ok" : " DIFF") + ": " + qd + " answers differ");
  }

  static String chain(Throwable t) { final StringBuilder b = new StringBuilder(); for (Throwable x = t; x != null; x = x.getCause()) { b.append(x.getClass().getSimpleName()).append(": ").append(String.valueOf(x.getMessage()).replace('\n', ' ')); StackTraceElement[] st = x.getStackTrace(); if (st.length > 0) b.append(" @").append(st[0]); b.append(" <- "); } return b.toString(); }
  static String cut(String s) { return s.length() > 260 ? s.substring(0, 260) + "..." : s; }
}
