// REMOVE WHEN: the JSONL round-trip hunt of 2026-10-21 is read and any finding filed or dropped.
// RoundTripFix = RoundTrip with three harness fixes: (1) c_mand is the FIRST spec (validate() after each set rejected every property that came before the mandatory c_mand, so arm full tested 316 of 761);
// (2) a null-valued property inside an embedded document counts as absent (as at top level); (3) an edge whose V row was rejected falls back to the Node vertices as endpoints; (4) an edge is created with c_mand in newEdge (newEdge validates at once).
// java RoundTripFix.java DIR [arms] [comma list of spec names to drop, e.g. the typed links whose forward-reference import abort hides everything else in arm full]
// java RoundTrip.java DIR [arms]   (arms: comma list of full,json,iso; default all three)
//
// Differential for the JSONL EXPORT/IMPORT round trip over DECLARED typed properties (follow-up to upstream #10391, fixed by #10429).
// Three record kinds (D document, V vertex, E edge) each declare, for every Type of the engine, a scalar property s_<T> and a
// LIST OF / MAP OF property l_<T> / m_<T>, plus untyped LIST/MAP, EMBEDDED with and without an embedded type, LINK, constraint
// properties (mandatory/notNull/readonly/default/min/max/regexp) and undeclared properties. Row r of each kind holds sample r of
// every property (min/max, zero, -0.0, NaN/Infinity, empty and non-BMP text, empty and nested collections, null inside a
// collection, null map value, epoch edges, pre-1970 and far dates, high-precision decimals). A value the source engine refuses
// (validate() on the record) is reported once as "RESULT setup ... REJECT" and left out of the comparison.
//
// Arms (every output line: RESULT <arm> <D|V|E>/<prop> same|DIFF|IMPORT-ERROR|EXPORT-ERROR|NOT-TESTED <detail>):
//   full    one database with everything -> Exporter(jsonl) to a file -> Importer into a fresh database -> every record, every
//           property compared (same Java class of value and of each collection element, BigDecimal by compareTo AND scale, byte[]
//           and primitive arrays by content, floats by bits so -0.0 and NaN count, dates exactly, links by the id of their target,
//           embedded documents by type and properties); edge endpoints; schema (property type/ofType/flags, indexes, buckets);
//           index lookups (same ids from the source and from the imported index).
//   json    no files: record.toJSON(prop) -> text -> new JSONObject(text) -> db.newDocument/newVertex/newEdge.fromJSON(...) in a
//           second database with the same schema, one record per (row, property), compared the same way. Note: the JSONL
//           exporter does NOT use record.toJSON; it uses JsonGraphSerializer + ValueTypeHints.annotate. This arm tests the
//           engine's own JSON path, the file path is arm full/iso.
//   iso     one database per property (all three kinds in it): attributes a failure of arm full to a property. When the import
//           fails with more than one row, the property is repeated one row per database (bisected) so the failing row is named.
// The program never stops at the first error: each export, import, record and property is wrapped.
import com.arcadedb.database.*;
import com.arcadedb.database.Record;
import com.arcadedb.graph.*;
import com.arcadedb.index.Index;
import com.arcadedb.integration.exporter.Exporter;
import com.arcadedb.integration.importer.Importer;
import com.arcadedb.query.opencypher.temporal.CypherDuration;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.*;
import com.arcadedb.serializer.json.JSONObject;
import java.io.File;
import java.math.BigDecimal;
import java.nio.file.*;
import java.time.*;
import java.util.*;
import java.util.function.*;

public class RoundTripFix {
  static final String[] KINDS = {"D", "V", "E"};
  static final Map<String, Map<String, Integer>> SUM = new LinkedHashMap<>();

  // ------------------------------------------------------------------------------------------------------------ output
  static String one(String s, int max) {
    s = s.replace('\n', ' ').replace('\r', ' ');
    return s.length() > max ? s.substring(0, max) + "..." : s;
  }
  static void res(String arm, String key, String status, String detail) {
    SUM.computeIfAbsent(arm, k -> new LinkedHashMap<>()).merge(status, 1, Integer::sum);
    System.out.println("RESULT " + arm + " " + key + " " + status + (detail == null || detail.isEmpty() ? "" : " " + one(detail, 420)));
  }
  static String msg(Throwable t) {
    Throwable r = t;
    while (r.getCause() != null && r.getCause() != r) r = r.getCause();
    String m = t.getClass().getSimpleName() + ": " + one(String.valueOf(t.getMessage()), 160);
    return r == t ? m : m + " <- " + r.getClass().getSimpleName() + ": " + one(String.valueOf(r.getMessage()), 120);
  }

  // Per (kind, property) verdict over rows.
  static class Agg {
    int tested, diffRows, errRows;
    List<String> diffs = new ArrayList<>();
    String err;
    boolean exportErr;
    void ok() { tested++; }
    void diff(int row, String m) { tested++; diffRows++; if (diffs.size() < 3) diffs.add("row " + row + ": " + m); }
    void error(boolean exp, String m) { tested++; errRows++; exportErr = exp; if (err == null) err = m; }
    String status() { return errRows > 0 ? (exportErr ? "EXPORT-ERROR" : "IMPORT-ERROR") : diffRows > 0 ? "DIFF" : tested == 0 ? "NOT-TESTED" : "same"; }
    String detail() {
      if (errRows > 0) return err + " (" + errRows + " row(s)" + (diffRows > 0 ? ", " + diffRows + " other DIFF" : "") + ")";
      if (diffRows > 0) return String.join(" | ", diffs) + (diffRows > 3 ? " (" + diffRows + " rows)" : "");
      return tested == 0 ? "no row was storable" : "rows=" + tested;
    }
    void merge(Agg o) {
      tested += o.tested; diffRows += o.diffRows; errRows += o.errRows;
      for (String d : o.diffs) if (diffs.size() < 3) diffs.add(d);
      if (err == null) err = o.err;
      exportErr |= o.exportErr;
    }
  }

  // ------------------------------------------------------------------------------------------------------------ values
  @SafeVarargs static <T> List<Object> L(T... v) { return new ArrayList<>(Arrays.asList((Object[]) v)); }
  static Map<String, Object> M(Object... kv) {
    Map<String, Object> m = new LinkedHashMap<>();
    for (int i = 0; i < kv.length; i += 2) m.put((String) kv[i], kv[i + 1]);
    return m;
  }
  static BigDecimal bd(String s) { return new BigDecimal(s); }
  static Object deepCopy(Object o) {
    if (o instanceof byte[] b) return b.clone();
    if (o instanceof short[] b) return b.clone();
    if (o instanceof int[] b) return b.clone();
    if (o instanceof long[] b) return b.clone();
    if (o instanceof float[] b) return b.clone();
    if (o instanceof double[] b) return b.clone();
    if (o instanceof List<?> l) { List<Object> c = new ArrayList<>(); for (Object e : l) c.add(deepCopy(e)); return c; }
    if (o instanceof Map<?, ?> m) { Map<Object, Object> c = new LinkedHashMap<>(); for (Map.Entry<?, ?> e : m.entrySet()) c.put(e.getKey(), deepCopy(e.getValue())); return c; }
    if (o instanceof Calendar c) return c.clone();
    if (o instanceof Date d) return new Date(d.getTime());
    return o;
  }

  static class Ctx { Database db; List<RID> nodes = new ArrayList<>(); }
  record Spec(String name, Type type, String of, List<Function<Ctx, Object>> samples, Consumer<Property> tweak, boolean constraint) {}
  static Function<Ctx, Object> K(Object v) { return c -> deepCopy(v); }
  static List<Function<Ctx, Object>> Ks(Object... vs) { List<Function<Ctx, Object>> l = new ArrayList<>(); for (Object v : vs) l.add(K(v)); return l; }

  static List<Function<Ctx, Object>> scalar(Type t) {
    switch (t) {
      case BOOLEAN: return Ks(true, false);
      case BYTE: return Ks((byte) 0, (byte) -1, Byte.MIN_VALUE, Byte.MAX_VALUE);
      case SHORT: return Ks((short) 0, (short) -1, Short.MIN_VALUE, Short.MAX_VALUE);
      case INTEGER: return Ks(0, -1, Integer.MIN_VALUE, Integer.MAX_VALUE, 16777217);
      case LONG: return Ks(0L, -1L, Long.MIN_VALUE, Long.MAX_VALUE, (1L << 53) + 1, -(1L << 53) - 1, 1L << 53, 4294967296L);
      case FLOAT: return Ks(0f, -0f, 1.5f, 0.1f, Float.MIN_VALUE, Float.MAX_VALUE, -Float.MAX_VALUE, Float.MIN_NORMAL, Float.NaN,
          Float.POSITIVE_INFINITY, Float.NEGATIVE_INFINITY, 1.0E10f);
      case DOUBLE: return Ks(0d, -0d, 1.5d, 0.1, Double.MIN_VALUE, Double.MAX_VALUE, -Double.MAX_VALUE, Double.MIN_NORMAL, Double.NaN,
          Double.POSITIVE_INFINITY, Double.NEGATIVE_INFINITY, 1e22, 123456789.123456789, 9007199254740992d);
      case DECIMAL: return Ks(bd("3.70"), bd("0"), bd("0.00"), bd("-3.70"), bd("1E+3"), bd("100"), bd("1.0"), bd("0.1"), bd("0E-10"),
          bd("12345678901234567890.123456789012345678901234567890"), bd("1E+400"), bd("1E-400"),
          BigDecimal.valueOf(Long.MAX_VALUE).add(BigDecimal.ONE), bd("-0.000"));
      case STRING: return Ks("", " ", "plain", "\u00fcn\u00ef c\u00f4d\u00e9", "\uD83D\uDE00 non-BMP \uD835\uDCB3", "a\u0000b",
          "line1\nline2\r\n\ttab \"q\" back\\slash", "\uD800", "null", "NaN", "Infinity", "t", "#12:0", "2020-01-02", "1.50",
          "{\"t\":\"Emb\",\"a\":1}", "[1,2]", "\u2028\u2029", "  padded  ", "\uFEFF", "x".repeat(70000));
      case BINARY: {
        byte[] all = new byte[256]; for (int i = 0; i < 256; i++) all[i] = (byte) i;
        byte[] big = new byte[65536]; for (int i = 0; i < big.length; i++) big[i] = (byte) (i * 31);
        return Ks(new byte[0], new byte[] {0}, new byte[] {1, 2, 3}, all, new byte[] {-128, 127}, big);
      }
      case DATE: return Ks(LocalDate.of(1970, 1, 1), LocalDate.of(1969, 12, 31), LocalDate.of(1, 1, 1), LocalDate.of(9999, 12, 31),
          LocalDate.of(2020, 1, 2), LocalDate.of(1900, 2, 28), LocalDate.of(2000, 2, 29), LocalDate.of(1582, 10, 10), LocalDate.of(-1, 1, 1),
          LocalDate.of(0, 1, 1), LocalDate.of(10000, 1, 1), LocalDate.MAX, LocalDate.MIN, new Date(18263L * 86400000L));
      case DATETIME: case DATETIME_MICROS: case DATETIME_NANOS: case DATETIME_SECOND:
        return Ks(new Date(0), new Date(-1), new Date(1), new Date(-62135769600000L), new Date(253402300799999L), new Date(Long.MIN_VALUE), new Date(Long.MAX_VALUE),
            LocalDateTime.of(1970, 1, 1, 0, 0), LocalDateTime.of(1969, 12, 31, 23, 59, 59, 999_000_000), LocalDateTime.of(1, 1, 1, 0, 0),
            LocalDateTime.of(9999, 12, 31, 23, 59, 59, 999_999_999), LocalDateTime.of(2020, 1, 2, 3, 4, 5, 123_456_789),
            LocalDateTime.of(1900, 1, 1, 0, 0, 0, 500_000_000), LocalDateTime.of(2020, 1, 2, 3, 4, 5), Instant.EPOCH,
            Instant.parse("2020-01-02T03:04:05.123456789Z"), OffsetDateTime.parse("2020-01-02T03:04:05.123+05:30"));
      case ZONED_DATETIME: return Ks(ZonedDateTime.of(2020, 1, 2, 3, 4, 5, 123_456_789, ZoneId.of("Europe/Amsterdam")),
          ZonedDateTime.of(2020, 1, 2, 3, 4, 5, 0, ZoneOffset.UTC), ZonedDateTime.of(2020, 1, 2, 3, 4, 5, 0, ZoneId.of("UTC")),
          ZonedDateTime.of(2020, 11, 1, 1, 30, 0, 0, ZoneId.of("America/New_York")),
          ZonedDateTime.of(2020, 11, 1, 1, 30, 0, 0, ZoneId.of("America/New_York")).withLaterOffsetAtOverlap(),
          ZonedDateTime.of(2020, 1, 2, 3, 4, 5, 0, ZoneOffset.ofHoursMinutes(5, 30)), ZonedDateTime.of(2020, 1, 2, 3, 4, 5, 0, ZoneId.of("Asia/Kolkata")),
          ZonedDateTime.of(1, 1, 1, 0, 0, 0, 0, ZoneOffset.UTC), ZonedDateTime.of(9999, 12, 31, 23, 59, 59, 999_999_999, ZoneOffset.MAX));
      case OFFSET_TIME: return Ks(OffsetTime.of(12, 0, 0, 0, ZoneOffset.UTC), OffsetTime.of(23, 59, 59, 999_999_999, ZoneOffset.ofHoursMinutes(5, 30)),
          OffsetTime.MIN, OffsetTime.MAX, OffsetTime.of(0, 0, 0, 0, ZoneOffset.ofHours(-18)));
      case LOCAL_TIME: return Ks(LocalTime.MIDNIGHT, LocalTime.NOON, LocalTime.MAX, LocalTime.of(0, 0, 0, 1));
      case DURATION: return Ks(new CypherDuration(0, 0, 0, 0), new CypherDuration(1, 2, 3, 4), new CypherDuration(-1, -2, -3, -4),
          new CypherDuration(14, 0, 0, 0), new CypherDuration(0, 0, 86400L * 365, 999_999_999), new CypherDuration(0, 0, -1, 500_000_000));
      case ARRAY_OF_SHORTS: return Ks(new short[0], new short[] {1, -1, Short.MIN_VALUE, Short.MAX_VALUE});
      case ARRAY_OF_INTEGERS: return Ks(new int[0], new int[] {1, -1, Integer.MIN_VALUE, Integer.MAX_VALUE});
      case ARRAY_OF_LONGS: return Ks(new long[0], new long[] {1, -1, Long.MIN_VALUE, Long.MAX_VALUE, (1L << 53) + 1});
      case ARRAY_OF_FLOATS: return Ks(new float[0], new float[] {0f, -0f, Float.NaN, Float.POSITIVE_INFINITY, Float.NEGATIVE_INFINITY, 1.5f});
      case ARRAY_OF_DOUBLES: return Ks(new double[0], new double[] {0d, -0d, Double.NaN, Double.POSITIVE_INFINITY, Double.NEGATIVE_INFINITY, 0.1});
      default: return Ks();
    }
  }
  static List<Function<Ctx, Object>> links() {
    List<Function<Ctx, Object>> l = new ArrayList<>();
    for (int i = 0; i < 3; i++) { final int k = i; l.add(c -> c.nodes.get(k)); }
    return l;
  }
  static List<Function<Ctx, Object>> embeddeds() {
    return Ks(M("@type", "Emb", "a", "x", "b", bd("3.70"), "c", LocalDate.of(2020, 1, 2), "d", Double.NaN, "e", new byte[] {1, 2},
            "f", L(LocalDate.of(2020, 1, 2), LocalDate.of(1969, 12, 31)), "g", M("k", bd("3.70")), "h", L(new byte[] {1}, new byte[0])),
        M("@type", "Emb", "a", null), M("@type", "Emb"), M("@type", "Emb", "a", "\uD83D\uDE00", "b", bd("1E+3"), "d", -0d));
  }
  static List<Function<Ctx, Object>> listBase() {
    return Ks(L(), L(1L), L(1L, "a"), L(L(1L, 2L), L()), L(M("a", 1L)), L((Object) null), L(bd("3.70"), L(bd("1.0"))), L(Double.NaN, -0d));
  }
  static List<Function<Ctx, Object>> mapBase() {
    return Ks(M(), M("a", 1L), M("a", L(1L)), M("a", M("b", bd("3.70"))), M("k", null), M("a", Double.NaN), M("a", new byte[] {1}));
  }
  static List<Function<Ctx, Object>> base(Type t) {
    return switch (t) { case LIST -> listBase(); case MAP -> mapBase(); case EMBEDDED -> embeddeds(); case LINK -> links(); default -> scalar(t); };
  }
  static Function<Ctx, Object> at(List<Function<Ctx, Object>> s, int i) { return s.get(Math.min(i, s.size() - 1)); }
  static List<Function<Ctx, Object>> listsOf(List<Function<Ctx, Object>> s) {
    List<Function<Ctx, Object>> o = new ArrayList<>();
    o.add(c -> L());
    o.add(c -> L(at(s, 0).apply(c)));
    o.add(c -> { List<Object> l = new ArrayList<>(); for (Function<Ctx, Object> f : s) l.add(f.apply(c)); return l; });
    o.add(c -> L(at(s, 0).apply(c), null, at(s, 1).apply(c)));
    o.add(c -> L(at(s, 0).apply(c), at(s, 0).apply(c)));
    o.add(c -> { List<Object> l = new ArrayList<>(); for (int i = s.size() - 1; i >= 0; i--) l.add(s.get(i).apply(c)); return l; });
    return o;
  }
  static List<Function<Ctx, Object>> mapsOf(List<Function<Ctx, Object>> s, boolean stringExtras) {
    List<Function<Ctx, Object>> o = new ArrayList<>();
    o.add(c -> M());
    o.add(c -> M("k", at(s, 0).apply(c)));
    o.add(c -> { Map<String, Object> m = new LinkedHashMap<>(); for (int i = 0; i < s.size(); i++) m.put("k" + i, s.get(i).apply(c)); return m; });
    o.add(c -> M("k", null, "j", at(s, 0).apply(c)));
    o.add(c -> M("", at(s, 0).apply(c), "t", at(s, 0).apply(c), "a.b", at(s, 1).apply(c), "\u00e9\uD83D\uDE00", at(s, 2).apply(c)));
    o.add(c -> M("@type", at(s, 0).apply(c)));
    if (stringExtras) {
      o.add(c -> M("t", "Emb", "a", "x"));
      o.add(c -> M("t", "D"));
      o.add(c -> M("t", "Node"));
      o.add(c -> M("@type", "Emb"));
    }
    return o;
  }
  static List<Function<Ctx, Object>> anyValues() {
    List<Function<Ctx, Object>> l = Ks(1, 1L, (short) 1, (byte) 1, 1.5f, 1.5d, Double.NaN, Double.POSITIVE_INFINITY, Float.NaN, -0d, Long.MAX_VALUE,
        bd("3.70"), bd("1E+3"), "s", "", true, LocalDate.of(2020, 1, 2), LocalDateTime.of(2020, 1, 2, 3, 4, 5, 123_456_789),
        new Date(0), new Date(-1), Instant.parse("2020-01-02T03:04:05.123456789Z"), OffsetDateTime.parse("2020-01-02T03:04:05.123+05:30"),
        ZonedDateTime.of(2020, 1, 2, 3, 4, 5, 0, ZoneId.of("Europe/Amsterdam")), LocalTime.of(1, 2, 3), OffsetTime.of(1, 2, 3, 4, ZoneOffset.UTC),
        new CypherDuration(1, 2, 3, 4), UUID.fromString("123e4567-e89b-12d3-a456-426614174000"), new GregorianCalendar(2020, 0, 2),
        new byte[] {1, 2, 3}, new short[] {1}, new int[] {1, 2}, new long[] {1L}, new float[] {Float.NaN}, new double[] {Double.NaN},
        L(1L, L(2L, L(3L))), M("a", M("b", L(1L))), M("@type", "Emb", "a", "x"), M("t", "Emb", "a", "x"), M("t", "D"), M("t", "x"));
    l.add(c -> c.nodes.get(0));
    return l;
  }
  static String ofName(Type t) {
    return switch (t) { case ARRAY_OF_SHORTS -> "Short[]"; case ARRAY_OF_INTEGERS -> "Integer[]"; case ARRAY_OF_LONGS -> "Long[]";
      case ARRAY_OF_FLOATS -> "Float[]"; case ARRAY_OF_DOUBLES -> "Double[]"; default -> t.name(); };
  }

  static List<Spec> buildSpecs() {
    List<Spec> out = new ArrayList<>();
    for (Type t : Type.values()) {
      if (t == Type.LIST || t == Type.MAP) continue;
      if (t == Type.EMBEDDED) {
        out.add(new Spec("s_EMBEDDED", t, "Emb", embeddeds(), null, false));
        out.add(new Spec("s_EMBEDDED_any", t, null, embeddeds(), null, false));
      } else if (t == Type.LINK) {
        out.add(new Spec("s_LINK", t, null, links(), null, false));
        out.add(new Spec("s_LINK_Node", t, "Node", links(), null, false));
      } else
        out.add(new Spec("s_" + t.name(), t, null, scalar(t), null, false));
    }
    for (Type t : Type.values()) {
      List<Function<Ctx, Object>> b = base(t);
      out.add(new Spec("l_" + t.name(), Type.LIST, ofName(t), listsOf(b), null, false));
      out.add(new Spec("m_" + t.name(), Type.MAP, ofName(t), mapsOf(b, t == Type.STRING), null, false));
    }
    out.add(new Spec("l_Emb", Type.LIST, "Emb", listsOf(embeddeds()), null, false));
    out.add(new Spec("m_Emb", Type.MAP, "Emb", mapsOf(embeddeds(), false), null, false));
    out.add(new Spec("l_Node", Type.LIST, "Node", listsOf(links()), null, false));
    out.add(new Spec("m_Node", Type.MAP, "Node", mapsOf(links(), false), null, false));
    List<Function<Ctx, Object>> any = anyValues();
    List<Function<Ctx, Object>> ls = new ArrayList<>(), ms = new ArrayList<>();
    ls.add(c -> L());
    ms.add(c -> M());
    ls.add(c -> { List<Object> l = new ArrayList<>(); for (Function<Ctx, Object> f : any) l.add(f.apply(c)); return l; });
    ms.add(c -> { Map<String, Object> m = new LinkedHashMap<>(); int i = 0; for (Function<Ctx, Object> f : any) m.put("k" + i++, f.apply(c)); return m; });
    for (Function<Ctx, Object> f : any) { ls.add(c -> L(f.apply(c))); ms.add(c -> M("k", f.apply(c))); }
    ls.add(c -> L(1L, null, "a"));
    ms.addAll(mapsOf(any.subList(0, 3), true));
    out.add(new Spec("l_any", Type.LIST, null, ls, null, false));
    out.add(new Spec("m_any", Type.MAP, null, ms, null, false));
    int n = 0;
    for (Function<Ctx, Object> f : any) out.add(new Spec("u_" + (n++), null, null, List.of(f), null, false)); // undeclared
    out.add(new Spec("c_def", Type.INTEGER, null, List.of(), p -> p.setDefaultValue(5), true));
    out.add(new Spec("c_min", Type.INTEGER, null, Ks(0, 5, 10), p -> p.setMin("0").setMax("10"), true));
    out.add(new Spec("c_re", Type.STRING, null, Ks("abc", "z"), p -> p.setRegexp("^[a-z]+$"), true));
    out.add(new Spec("c_ro", Type.STRING, null, Ks("ro", "ro2"), p -> p.setReadonly(true), true));
    return out; // c_mand is appended in main once the number of rows is known
  }

  // ------------------------------------------------------------------------------------------------------------ schema + data
  static final String[][] LSM_IDX = {{"id"}, {"s_STRING"}, {"s_LONG"}, {"s_DOUBLE"}, {"s_FLOAT"}, {"s_DECIMAL"}, {"s_DATE"}, {"s_DATETIME"},
      {"s_DATETIME_NANOS"}, {"s_BOOLEAN"}, {"s_BINARY"}, {"l_STRING"}, {"l_LONG"}, {"s_STRING", "s_LONG"}};
  static final String[][] HASH_IDX = {{"s_INTEGER"}, {"s_SHORT"}};

  static List<Spec> buildSchema(Database db, List<Spec> specs, boolean indexes) {
    Schema s = db.getSchema();
    List<Spec> accepted = new ArrayList<>();
    s.createVertexType("Node").createProperty("id", Type.LONG);
    DocumentType emb = s.createDocumentType("Emb");
    emb.createProperty("a", Type.STRING);
    emb.createProperty("b", Type.DECIMAL);
    emb.createProperty("c", Type.DATE);
    emb.createProperty("d", Type.DOUBLE);
    emb.createProperty("e", Type.BINARY);
    emb.createProperty("f", Type.LIST, "DATE");
    emb.createProperty("g", Type.MAP, "DECIMAL");
    emb.createProperty("h", Type.LIST, "BINARY");
    DocumentType[] ts = {s.createDocumentType("D"), s.createVertexType("V"), s.createEdgeType("E")};
    for (DocumentType t : ts) t.createProperty("id", Type.LONG);
    for (Spec sp : specs) {
      boolean okAll = true;
      for (DocumentType t : ts) {
        if (sp.type() == null) continue;
        try {
          Property p = sp.of() == null ? t.createProperty(sp.name(), sp.type()) : t.createProperty(sp.name(), sp.type(), sp.of());
          if (sp.tweak() != null && !(sp.name().equals("c_mand") && t instanceof EdgeType && System.getProperty("edgemand") == null)) sp.tweak().accept(p); // (5) c_mand is not mandatory on E: the importer cannot restore it, see edge-mandatory repro
        } catch (Throwable e) {
          res("setup", t.getName() + "/" + sp.name(), "REJECT", "schema: declare " + sp.type() + (sp.of() != null ? " OF " + sp.of() : "") + ": " + msg(e));
          okAll = false;
        }
      }
      if (okAll) accepted.add(sp);
    }
    if (indexes) {
      Set<String> names = new HashSet<>();
      for (Spec sp : accepted) names.add(sp.name());
      names.add("id");
      for (DocumentType t : ts)
        for (int pass = 0; pass < 2; pass++)
          for (String[] cols : pass == 0 ? LSM_IDX : HASH_IDX) {
            if (!names.containsAll(Arrays.asList(cols))) continue;
            try {
              boolean unique = cols.length == 1 && cols[0].equals("id") && pass == 0;
              t.createTypeIndex(pass == 0 ? Schema.INDEX_TYPE.LSM_TREE : Schema.INDEX_TYPE.HASH, unique, cols);
            } catch (Throwable e) {
              res("setup", t.getName() + "/index" + Arrays.toString(cols), "REJECT", "index: " + msg(e));
            }
          }
    }
    return accepted;
  }

  /** Writes the rows. Returns the keys "kind/prop/row" whose value was stored (setKeys); rejected ones are reported once. */
  static Set<String> populate(Database db, List<Spec> specs, int R, BitSet active) {
    Set<String> setKeys = new HashSet<>();
    Ctx ctx = new Ctx();
    ctx.db = db;
    db.transaction(() -> {
      for (int i = 0; i < 3; i++) {
        MutableVertex n = db.newVertex("Node").set("id", (long) i);
        n.save();
        ctx.nodes.add(n.getIdentity());
      }
    });
    List<RID> vRids = new ArrayList<>();
    Set<String> rejReported = new HashSet<>();
    for (String kind : KINDS)
      for (int r = 0; r < R; r++) {
        final int row = r;
        final String k = kind;
        List<String> stored = new ArrayList<>();
        try {
          db.transaction(() -> {
            MutableDocument rec;
            if (k.equals("D")) rec = db.newDocument("D");
            else if (k.equals("V")) rec = db.newVertex("V");
            else {
              RID fr = vRids.size() > row && vRids.get(row) != null ? vRids.get(row) : ctx.nodes.get(row % 3);
              RID to = vRids.size() > (row + 1) % R && vRids.get((row + 1) % R) != null ? vRids.get((row + 1) % R) : ctx.nodes.get((row + 1) % 3);
              Vertex from = db.lookupByRID(fr, true).asVertex();
              boolean hasMand = false;
              for (Spec sp : specs) if (sp.name().equals("c_mand")) hasMand = true;
              rec = (MutableEdge) (hasMand ? from.newEdge("E", to, "c_mand", "mandatory-" + row) : from.newEdge("E", to));
            }
            rec.set("id", (long) row);
            if (active == null || active.get(row))
              for (Spec sp : specs) {
                if (row >= sp.samples().size()) continue;
                String key = k + "/" + sp.name();
                try {
                  rec.set(sp.name(), sp.samples().get(row).apply(ctx));
                  rec.validate();
                  stored.add(key + "/" + row);
                } catch (Throwable e) {
                  try { rec.remove(sp.name()); } catch (Throwable ignore) { }
                  if (rejReported.add(key + "/" + e.getClass().getSimpleName()))
                    res("setup", key, "REJECT", "first at row " + row + ": " + msg(e));
                }
              }
            rec.save();
            if (k.equals("V")) vRids.add(rec.getIdentity());
          });
          setKeys.addAll(stored);
        } catch (Throwable e) {
          res("setup", k + "/(row " + row + ")", "REJECT", "save: " + msg(e));
          if (k.equals("V")) { /* keep indexes aligned for the edges */ vRids.add(null); }
        }
      }
    return setKeys;
  }

  static Map<Long, Document> load(Database db, String kind) {
    Map<Long, Document> m = new TreeMap<>();
    Iterator<Record> it = db.iterateType(kind, false);
    while (it.hasNext()) {
      Document d = it.next().asDocument();
      m.put(d.getLong("id"), d);
    }
    return m;
  }

  // ------------------------------------------------------------------------------------------------------------ comparison
  static String esc(CharSequence s) {
    StringBuilder b = new StringBuilder();
    for (int i = 0; i < s.length() && b.length() < 90; i++) {
      char ch = s.charAt(i);
      if (ch < 32 || ch > 126) b.append(String.format("\\u%04x", (int) ch)); else b.append(ch);
    }
    return (s.length() > 90 ? b + "...(len " + s.length() + ")" : b.toString());
  }
  static String show(Object o) {
    if (o == null) return "null";
    String c = o.getClass().getSimpleName();
    String v;
    if (o instanceof byte[] b) v = b.length <= 12 ? Arrays.toString(b) : "len" + b.length + "#" + Arrays.hashCode(b);
    else if (o instanceof short[] b) v = Arrays.toString(b);
    else if (o instanceof int[] b) v = Arrays.toString(b);
    else if (o instanceof long[] b) v = Arrays.toString(b);
    else if (o instanceof float[] b) v = Arrays.toString(b);
    else if (o instanceof double[] b) v = Arrays.toString(b);
    else if (o instanceof BigDecimal d) v = d + " [scale " + d.scale() + "]";
    else if (o instanceof CharSequence s) v = esc(s);
    else if (o instanceof Double d) v = d + (d == 0 ? " bits " + Long.toHexString(Double.doubleToRawLongBits(d)) : "");
    else if (o instanceof Float d) v = d + (d == 0 ? " bits " + Integer.toHexString(Float.floatToRawIntBits(d)) : "");
    else if (o instanceof EmbeddedDocument e) { StringBuilder sb = new StringBuilder(e.getTypeName() + "{"); for (String n : e.getPropertyNames()) sb.append(n).append('=').append(show(e.get(n))).append(' '); v = sb + "}"; }
    else if (o instanceof List<?> l) { StringBuilder sb = new StringBuilder("["); int i = 0; for (Object e : l) { if (i++ >= 5) { sb.append("...").append(l.size()); break; } sb.append(show(e)).append(", "); } v = sb + "]"; }
    else if (o instanceof Map<?, ?> m) { StringBuilder sb = new StringBuilder("{"); int i = 0; for (Map.Entry<?, ?> e : m.entrySet()) { if (i++ >= 5) { sb.append("...").append(m.size()); break; } sb.append(show(e.getKey())).append("=").append(show(e.getValue())).append(", "); } v = sb + "}"; }
    else v = String.valueOf(o);
    return one(c + "(" + v + ")", 170);
  }
  static String linkId(Database d, Identifiable i) {
    try {
      Record r = d.lookupByRID(i.getIdentity(), false);
      if (r == null) return "dangling";
      Document doc = r.asDocument();
      return doc.getTypeName() + "#" + doc.get("id");
    } catch (Throwable t) { return "unresolvable(" + t.getClass().getSimpleName() + ")"; }
  }
  /** null when the two values are the same value of the same class, else what differs. */
  static String cmp(Object a, Database da, Object b, Database db, String path) {
    String p = path.isEmpty() ? "" : path + ": ";
    if (a == null && b == null) return null;
    if (a == null || b == null) return p + show(a) + " vs " + show(b);
    if (a instanceof EmbeddedDocument ea) {
      if (!(b instanceof EmbeddedDocument eb)) return p + show(a) + " vs " + show(b);
      if (!Objects.equals(ea.getTypeName(), eb.getTypeName())) return p + "embedded type " + ea.getTypeName() + " vs " + eb.getTypeName();
      Set<String> na = new TreeSet<>(ea.getPropertyNames()), nb = new TreeSet<>(eb.getPropertyNames());
      na.removeIf(n -> ea.get(n) == null); nb.removeIf(n -> eb.get(n) == null);
      if (!na.equals(nb)) return p + "embedded properties " + na + " vs " + nb;
      for (String n : na) { String d = cmp(ea.get(n), da, eb.get(n), db, path + "." + n); if (d != null) return d; }
      return null;
    }
    if (a instanceof Identifiable ia) {
      if (!(b instanceof Identifiable ib) || b instanceof EmbeddedDocument || a.getClass() != b.getClass()) return p + show(a) + " vs " + show(b);
      String x = linkId(da, ia), y = linkId(db, ib);
      return x.equals(y) ? null : p + "link target " + x + " vs " + y;
    }
    if (a instanceof List<?> la) {
      if (!(b instanceof List<?> lb)) return p + show(a) + " vs " + show(b);
      if (la.size() != lb.size()) return p + "list size " + la.size() + " vs " + lb.size() + " " + show(a) + " vs " + show(b);
      for (int i = 0; i < la.size(); i++) { String d = cmp(la.get(i), da, lb.get(i), db, path + "[" + i + "]"); if (d != null) return d; }
      return null;
    }
    if (a instanceof Map<?, ?> ma) {
      if (!(b instanceof Map<?, ?> mb)) return p + show(a) + " vs " + show(b);
      if (ma.size() != mb.size()) return p + "map size " + ma.size() + " vs " + mb.size() + " " + show(a) + " vs " + show(b);
      for (Map.Entry<?, ?> e : ma.entrySet()) {
        if (!mb.containsKey(e.getKey())) return p + "key " + show(e.getKey()) + " missing after: " + show(b);
        String d = cmp(e.getValue(), da, mb.get(e.getKey()), db, path + "{" + e.getKey() + "}");
        if (d != null) return d;
      }
      return null;
    }
    if (a.getClass() != b.getClass()) return p + "class " + show(a) + " vs " + show(b);
    boolean same;
    if (a instanceof byte[] x) same = Arrays.equals(x, (byte[]) b);
    else if (a instanceof short[] x) same = Arrays.equals(x, (short[]) b);
    else if (a instanceof int[] x) same = Arrays.equals(x, (int[]) b);
    else if (a instanceof long[] x) same = Arrays.equals(x, (long[]) b);
    else if (a instanceof float[] x) same = Arrays.equals(x, (float[]) b);
    else if (a instanceof double[] x) same = Arrays.equals(x, (double[]) b);
    else if (a instanceof Double x) same = Double.doubleToLongBits(x) == Double.doubleToLongBits((Double) b);
    else if (a instanceof Float x) same = Float.floatToIntBits(x) == Float.floatToIntBits((Float) b);
    else if (a instanceof BigDecimal x) same = x.compareTo((BigDecimal) b) == 0 && x.scale() == ((BigDecimal) b).scale();
    else if (a instanceof Calendar x) same = x.getTimeInMillis() == ((Calendar) b).getTimeInMillis();
    else same = a.equals(b);
    return same ? null : p + show(a) + " vs " + show(b);
  }

  // ------------------------------------------------------------------------------------------------------------ one pass of the comparison
  static boolean tested(Spec sp, String kind, int row, Set<String> setKeys) {
    return sp.samples().isEmpty() || setKeys.contains(kind + "/" + sp.name() + "/" + row);
  }

  /** Compares every record of {@code src} with {@code dst}; returns the verdicts keyed "kind/prop". Never throws. */
  static Map<String, Agg> compare(String arm, Database src, Database dst, List<Spec> specs, Set<String> setKeys, Throwable exportErr, Throwable importErr) {
    Map<String, Agg> out = new LinkedHashMap<>();
    for (String kind : KINDS) {
      Map<Long, Document> a = new TreeMap<>(), b = new TreeMap<>();
      try { a = load(src, kind); } catch (Throwable t) { res(arm, kind + "/(source read)", "DIFF", msg(t)); }
      try { if (dst != null) b = load(dst, kind); } catch (Throwable t) { res(arm, kind + "/(target read)", "IMPORT-ERROR", msg(t)); }
      Agg cnt = new Agg(), props = new Agg(), ends = new Agg();
      out.put(kind + "/(count)", cnt);
      out.put(kind + "/(property-set)", props);
      if (kind.equals("E")) out.put("E/(endpoints)", ends);
      if (a.size() != b.size()) {
        if (exportErr != null) cnt.error(true, msg(exportErr));
        else if (importErr != null) cnt.error(false, msg(importErr) + " ; records " + a.size() + " -> " + b.size());
        else cnt.diff(-1, "records " + a.size() + " -> " + b.size());
      } else cnt.ok();
      for (Spec sp : specs) out.computeIfAbsent(kind + "/" + sp.name(), x -> new Agg());
      out.computeIfAbsent(kind + "/id", x -> new Agg());
      for (Map.Entry<Long, Document> e : a.entrySet()) {
        int row = (int) (long) e.getKey();
        Document da = e.getValue(), db = b.get(e.getKey());
        if (db == null) {
          for (Spec sp : specs) if (tested(sp, kind, row, setKeys)) {
            Agg g = out.get(kind + "/" + sp.name());
            if (exportErr != null) g.error(true, msg(exportErr));
            else if (importErr != null) g.error(false, msg(importErr));
            else g.diff(row, "record missing after import");
          }
          continue;
        }
        Set<String> na = new TreeSet<>(da.getPropertyNames()), nb = new TreeSet<>(db.getPropertyNames());
        na.removeIf(n -> da.get(n) == null);
        nb.removeIf(n -> db.get(n) == null);
        if (na.equals(nb)) props.ok(); else props.diff(row, "properties " + na + " vs " + nb);
        for (Spec sp : specs) {
          if (!tested(sp, kind, row, setKeys)) continue;
          Agg g = out.get(kind + "/" + sp.name());
          try {
            String d = cmp(da.get(sp.name()), src, db.get(sp.name()), dst, "");
            if (d == null) g.ok(); else g.diff(row, d);
          } catch (Throwable t) { g.diff(row, "compare threw " + msg(t)); }
        }
        if (kind.equals("E")) {
          try {
            Edge ea = da.asEdge(), eb = db.asEdge();
            String o = linkId(src, ea.getOut()) + "->" + linkId(src, ea.getIn()), n = linkId(dst, eb.getOut()) + "->" + linkId(dst, eb.getIn());
            if (o.equals(n)) ends.ok(); else ends.diff(row, o + " vs " + n);
          } catch (Throwable t) { ends.diff(row, "endpoints threw " + msg(t)); }
        }
      }
      for (Long id : b.keySet()) if (!a.containsKey(id)) props.diff((int) (long) id, "extra record after import");
    }
    return out;
  }
  static void print(String arm, Map<String, Agg> m, String prefix) {
    for (Map.Entry<String, Agg> e : m.entrySet()) res(arm, e.getKey(), e.getValue().status(), prefix + e.getValue().detail());
  }

  // ------------------------------------------------------------------------------------------------------------ schema + index checks
  static String propSig(Property p) {
    return p.getType() + " of=" + p.getOfType() + " mand=" + p.isMandatory() + " notNull=" + p.isNotNull() + " ro=" + p.isReadonly() + " hidden=" + p.isHidden()
        + " min=" + p.getMin() + " max=" + p.getMax() + " re=" + p.getRegexp() + " def=" + p.getDefaultValueDefinition();
  }
  static Set<String> indexSigs(DocumentType t) {
    Set<String> s = new TreeSet<>();
    for (Index i : t.getAllIndexes(false)) s.add(i.getType() + " unique=" + i.isUnique() + " props=" + i.getPropertyNames() + " nulls=" + i.getNullStrategy());
    return s;
  }
  static void schemaCompare(String arm, Database src, Database dst, Throwable importErr) {
    for (DocumentType st : src.getSchema().getTypes()) {
      String tn = st.getName();
      DocumentType dt = null;
      try { dt = dst.getSchema().existsType(tn) ? dst.getSchema().getType(tn) : null; } catch (Throwable ignore) { }
      if (dt == null) { res(arm, "schema/" + tn, importErr != null ? "IMPORT-ERROR" : "DIFF", "type missing after import" + (importErr != null ? ": " + msg(importErr) : "")); continue; }
      List<String> meta = new ArrayList<>();
      if (st.getClass() != dt.getClass()) meta.add("class " + st.getClass().getSimpleName() + " vs " + dt.getClass().getSimpleName());
      if (st.getBuckets(false).size() != dt.getBuckets(false).size()) meta.add("buckets " + st.getBuckets(false).size() + " vs " + dt.getBuckets(false).size());
      List<String> sa = new ArrayList<>(), sb = new ArrayList<>();
      for (DocumentType x : st.getSuperTypes()) sa.add(x.getName());
      for (DocumentType x : dt.getSuperTypes()) sb.add(x.getName());
      if (!sa.equals(sb)) meta.add("super " + sa + " vs " + sb);
      if (st instanceof EdgeType se && dt instanceof EdgeType de && se.isBidirectional() != de.isBidirectional()) meta.add("bidirectional " + se.isBidirectional() + " vs " + de.isBidirectional());
      res(arm, "schema/" + tn + "(type)", meta.isEmpty() ? "same" : "DIFF", String.join("; ", meta));
      for (Property p : st.getProperties()) {
        Property q = dt.existsProperty(p.getName()) ? dt.getProperty(p.getName()) : null;
        if (q == null) { res(arm, "schema/" + tn + "." + p.getName(), "DIFF", "property missing after import (" + propSig(p) + ")"); continue; }
        String x = propSig(p), y = propSig(q);
        res(arm, "schema/" + tn + "." + p.getName(), x.equals(y) ? "same" : "DIFF", x.equals(y) ? "" : x + " vs " + y);
      }
      for (String n : dt.getPropertyNames()) if (!st.existsProperty(n)) res(arm, "schema/" + tn + "." + n, "DIFF", "property appeared after import");
      Set<String> ia = indexSigs(st), ib = indexSigs(dt);
      Set<String> lost = new TreeSet<>(ia); lost.removeAll(ib);
      Set<String> added = new TreeSet<>(ib); added.removeAll(ia);
      res(arm, "schema/" + tn + "(indexes)", lost.isEmpty() && added.isEmpty() ? "same" : "DIFF", ia.size() + " indexes; lost " + lost + " added " + added);
    }
  }
  static Set<Long> ids(Database db, String kind, String p, Object v, boolean list) {
    Set<Long> s = new TreeSet<>();
    try (ResultSet rs = db.query("sql", "SELECT id FROM " + kind + " WHERE " + p + (list ? " CONTAINS :v" : " = :v"), Map.of("v", v))) {
      while (rs.hasNext()) s.add(rs.next().<Long>getProperty("id"));
    } catch (Throwable t) { s.add(-1L); s.add((long) t.getClass().getSimpleName().hashCode()); }
    return s;
  }
  static void indexLookups(String arm, Database src, Database dst, Set<String> names) {
    for (String kind : KINDS) {
      Map<Long, Document> a;
      try { a = load(src, kind); } catch (Throwable t) { continue; }
      for (String[] cols : LSM_IDX) {
        if (cols.length != 1 || cols[0].equals("id") || !names.contains(cols[0])) continue;
        String p = cols[0];
        boolean list = p.startsWith("l_");
        Agg g = new Agg();
        for (Map.Entry<Long, Document> e : a.entrySet()) {
          try {
            Object v = e.getValue().get(p);
            if (list && v instanceof List<?> l) v = l.isEmpty() ? null : l.get(0);
            if (v == null) continue;
            Set<Long> x = ids(src, kind, p, v, list), y = ids(dst, kind, p, v, list);
            if (x.equals(y)) g.ok(); else g.diff((int) (long) e.getKey(), "lookup " + show(v) + " -> source ids " + x + " imported ids " + y);
          } catch (Throwable t) { g.diff((int) (long) e.getKey(), "lookup threw " + msg(t)); }
        }
        res(arm, "index-lookup " + kind + "/" + p, g.status(), g.detail());
      }
    }
  }

  // ------------------------------------------------------------------------------------------------------------ arms
  static void rmrf(Path p) {
    try { if (Files.exists(p)) try (var w = Files.walk(p)) { w.sorted(Comparator.reverseOrder()).forEach(x -> x.toFile().delete()); } } catch (Throwable ignore) { }
  }
  static Database fresh(Path p) {
    DatabaseFactory f = new DatabaseFactory(p.toString());
    if (f.exists()) f.open().drop();
    return f.create();
  }
  static Database reopen(Database db, Path p) {
    db.close();
    return new DatabaseFactory(p.toString()).open();
  }

  /** Export + import of {@code src} (open, populated). Returns [dst or null, exportErr, importErr]. */
  static Object[] roundTrip(Database src, Path file, Path dstPath) {
    Throwable ee = null, ie = null;
    Database dst = null;
    try {
      System.out.println("#META export " + one(String.valueOf(new Exporter(src, file.toString()).setFormat("jsonl").setOverwrite(true).exportDatabase()), 200)
          + " bytes=" + new File(file.toString()).length());
    } catch (Throwable t) { ee = t; }
    if (ee == null) {
      try {
        dst = fresh(dstPath);
        System.out.println("#META import " + one(String.valueOf(new Importer(dst, "file://" + file).setAllowLocalUrls(true).load()), 200));
      } catch (Throwable t) { ie = t; }
      try {
        if (dst != null) dst = reopen(dst, dstPath);
      } catch (Throwable t) { ie = ie == null ? t : ie; }
    }
    return new Object[] {dst, ee, ie};
  }

  static void fullAndJson(Path dir, List<Spec> specs, int R, Set<String> arms) throws Exception {
    Path srcPath = dir.resolve("full-src"), dstPath = dir.resolve("full-dst");
    Database src = fresh(srcPath);
    List<Spec> acc = buildSchema(src, specs, true);
    Set<String> setKeys = populate(src, acc, R, null);
    src = reopen(src, srcPath);
    Set<String> names = new HashSet<>();
    for (Spec sp : acc) names.add(sp.name());
    if (arms.contains("full")) {
      Object[] rt = roundTrip(src, dir.resolve("full.jsonl"), dstPath);
      Database dst = (Database) rt[0];
      Throwable ee = (Throwable) rt[1], ie = (Throwable) rt[2];
      if (ee != null) System.out.println("#META export failed: " + msg(ee));
      if (ie != null) System.out.println("#META import failed: " + msg(ie));
      try { print("full", compare("full", src, dst, acc, setKeys, ee, ie), ""); } catch (Throwable t) { res("full", "(compare)", "DIFF", msg(t)); }
      if (dst != null) {
        try { schemaCompare("full", src, dst, ie); } catch (Throwable t) { res("full", "schema", "DIFF", "compare threw " + msg(t)); }
        try { indexLookups("full", src, dst, names); } catch (Throwable t) { res("full", "index-lookup", "DIFF", "compare threw " + msg(t)); }
        dst.drop();
      }
    }
    if (arms.contains("json")) jsonArm(dir, acc, R, src, setKeys);
    src.drop();
  }

  static void jsonArm(Path dir, List<Spec> acc, int R, Database src, Set<String> setKeys) {
    Path tp = dir.resolve("json-dst");
    List<Spec> specs = new ArrayList<>();
    for (Spec sp : acc) if (!sp.constraint()) specs.add(sp);
    final Database tdb = fresh(tp);
    Database tgt = tdb;
    buildSchema(tdb, specs, false);
    Ctx ctx = new Ctx();
    ctx.db = tdb;
    tdb.transaction(() -> { for (int i = 0; i < 3; i++) { MutableVertex n = tdb.newVertex("Node").set("id", (long) i); n.save(); ctx.nodes.add(n.getIdentity()); } });
    Map<String, Agg> out = new LinkedHashMap<>();
    Map<String, RID> made = new HashMap<>();
    Map<String, Document> srcRecs = new HashMap<>();
    for (String kind : KINDS) {
      Map<Long, Document> a;
      try { a = load(src, kind); } catch (Throwable t) { res("json", kind + "/(source read)", "DIFF", msg(t)); continue; }
      for (Map.Entry<Long, Document> e : a.entrySet()) {
        int row = (int) (long) e.getKey();
        for (Spec sp : specs) {
          if (!tested(sp, kind, row, setKeys) || sp.samples().isEmpty()) continue;
          String key = kind + "/" + sp.name();
          Agg g = out.computeIfAbsent(key, x -> new Agg());
          JSONObject parsed;
          try {
            JSONObject j = e.getValue().toJSON(sp.name());
            parsed = new JSONObject(j.toString());
          } catch (Throwable t) { g.error(true, msg(t)); continue; }
          try {
            final RID[] rid = new RID[1];
            tdb.transaction(() -> {
              MutableDocument rec;
              if (kind.equals("D")) rec = tdb.newDocument("D");
              else if (kind.equals("V")) rec = tdb.newVertex("V");
              else rec = (MutableEdge) tdb.lookupByRID(ctx.nodes.get(0), true).asVertex().newEdge("E", ctx.nodes.get(1));
              rec.fromJSON(parsed);
              rec.set("id", (long) row);
              rec.save();
              rid[0] = rec.getIdentity();
            });
            made.put(key + "/" + row, rid[0]);
            srcRecs.put(key + "/" + row, e.getValue());
          } catch (Throwable t) { g.error(false, "fromJSON/save of " + one(parsed.toString(), 100) + ": " + msg(t)); }
        }
      }
    }
    try { tgt = reopen(tgt, tp); } catch (Throwable t) { res("json", "(reopen)", "IMPORT-ERROR", msg(t)); return; }
    for (Map.Entry<String, RID> e : made.entrySet()) {
      String[] parts = e.getKey().split("/");
      String key = parts[0] + "/" + parts[1];
      int row = Integer.parseInt(parts[2]);
      Agg g = out.get(key);
      try {
        Document got = tgt.lookupByRID(e.getValue(), true).asDocument();
        String d = cmp(srcRecs.get(e.getKey()).get(parts[1]), src, got.get(parts[1]), tgt, "");
        if (d == null) g.ok(); else g.diff(row, d);
      } catch (Throwable t) { g.diff(row, "read back threw " + msg(t)); }
    }
    print("json", out, "");
    tgt.drop();
  }

  static void isoArm(Path dir, List<Spec> specs, int R) {
    int n = 0;
    for (Spec sp : specs) {
      if (sp.constraint() && sp.name().equals("c_mand")) continue;
      Map<String, Agg> all = isoOnce(dir, sp, R, null, n++);
      boolean failed = false;
      for (Agg g : all.values()) if (g.errRows > 0) failed = true;
      if (failed && sp.samples().size() > 1) {
        Map<String, Agg> merged = new LinkedHashMap<>();
        for (int r = 0; r < sp.samples().size(); r++) {
          BitSet bs = new BitSet(); bs.set(r);
          for (Map.Entry<String, Agg> e : isoOnce(dir, sp, R, bs, n++).entrySet()) {
            Agg g = e.getValue();
            if (g.errRows > 0 && g.err != null) g.err = "row " + r + ": " + g.err;
            merged.computeIfAbsent(e.getKey(), x -> new Agg()).merge(g);
          }
        }
        for (Map.Entry<String, Agg> e : merged.entrySet()) if (e.getKey().endsWith("/" + sp.name())) res("iso", e.getKey(), e.getValue().status(), "bisected: " + e.getValue().detail());
        for (Map.Entry<String, Agg> e : all.entrySet()) if (!e.getKey().endsWith("/" + sp.name()) && !e.getKey().contains("(") ) { /* id rows add no information */ }
      } else {
        for (Map.Entry<String, Agg> e : all.entrySet()) if (e.getKey().endsWith("/" + sp.name())) res("iso", e.getKey(), e.getValue().status(), e.getValue().detail());
      }
    }
  }
  static Map<String, Agg> isoOnce(Path dir, Spec sp, int R, BitSet active, int n) {
    Path sPath = dir.resolve("iso-src"), dPath = dir.resolve("iso-dst"), file = dir.resolve("iso.jsonl");
    Map<String, Agg> out = new LinkedHashMap<>();
    Database src = null, dst = null;
    try {
      src = fresh(sPath);
      List<Spec> acc = buildSchema(src, List.of(sp), true);
      if (acc.isEmpty() && sp.type() != null) {
        for (String k : KINDS) { Agg g = new Agg(); out.put(k + "/" + sp.name(), g); }
        return out;
      }
      Set<String> setKeys = populate(src, acc.isEmpty() ? List.of(sp) : acc, R, active);
      src = reopen(src, sPath);
      Object[] rt = roundTrip(src, file, dPath);
      dst = (Database) rt[0];
      out = compare("iso", src, dst, List.of(sp), setKeys, (Throwable) rt[1], (Throwable) rt[2]);
      if (dst != null && active == null) {
        indexLookups("iso", src, dst, Set.of(sp.name()));
        schemaCompare("iso-schema", src, dst, (Throwable) rt[2]);
      }
    } catch (Throwable t) {
      for (String k : KINDS) { Agg g = new Agg(); g.error(false, "harness: " + msg(t)); out.put(k + "/" + sp.name(), g); }
    } finally {
      try { if (src != null) src.drop(); } catch (Throwable ignore) { }
      try { if (dst != null) dst.drop(); } catch (Throwable ignore) { }
      rmrf(sPath); rmrf(dPath); try { Files.deleteIfExists(file); } catch (Throwable ignore) { }
    }
    return out;
  }

  // ------------------------------------------------------------------------------------------------------------ main
  public static void main(String[] a) throws Exception {
    Path dir = Paths.get(a[0]);
    Files.createDirectories(dir);
    Set<String> arms = new HashSet<>(Arrays.asList((a.length > 1 ? a[1] : "full,json,iso").split(",")));
    System.out.println("RESULT meta engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    List<Spec> specs = buildSpecs();
    if (a.length > 2) { Set<String> drop = new HashSet<>(Arrays.asList(a[2].split(","))); specs.removeIf(x -> drop.contains(x.name())); System.out.println("RESULT meta dropped " + a[2]); }
    int R = 2;
    for (Spec sp : specs) R = Math.max(R, sp.samples().size());
    List<Function<Ctx, Object>> mand = new ArrayList<>();
    for (int i = 0; i < R; i++) { final int k = i; mand.add(c -> "mandatory-" + k); }
    specs.add(0, new Spec("c_mand", Type.STRING, null, mand, p -> p.setMandatory(true).setNotNull(true), true));
    System.out.println("RESULT meta specs " + specs.size() + " rows " + R);
    if (arms.contains("full") || arms.contains("json"))
      try { fullAndJson(dir, specs, R, arms); } catch (Throwable t) { res("full", "(harness)", "DIFF", msg(t)); t.printStackTrace(); }
    if (arms.contains("iso"))
      try { isoArm(dir, specs, R); } catch (Throwable t) { res("iso", "(harness)", "DIFF", msg(t)); t.printStackTrace(); }
    for (Map.Entry<String, Map<String, Integer>> e : SUM.entrySet()) {
      System.out.println("RESULT SUMMARY " + e.getKey() + " " + e.getValue());
    }
    System.out.println("RESULT SUMMARY done");
    System.exit(0);
  }
}
