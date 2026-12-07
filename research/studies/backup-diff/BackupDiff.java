import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

/**
 * Round trips against the source: a database holding awkward values (unicode, empty and 10 KB strings, NaN, -0.0,
 * infinities, extreme integers, a 38-digit decimal, nanosecond and microsecond datetimes, binary with zero bytes,
 * nested lists and maps with nulls, embedded documents, links, float vectors with an LSM_VECTOR index, a graph with
 * edge properties, deleted records leaving holes, UNIQUE / NOTUNIQUE / FULL_TEXT / hash indexes) is (1) backed up with
 * BACKUP DATABASE and restored with Restore, (2) exported with EXPORT DATABASE and imported with IMPORT DATABASE. Each
 * record is fingerprinted as its properties' Java class and value (arrays and nested values expanded); the restored
 * fingerprints must equal the source's (with RIDs for the backup, without RIDs and links for the import). Index answers
 * are compared too: point lookups by the unique key, the full-text index, and the vector index's top 10.
 *
 *   java BackupDiff <dir>
 */
public class BackupDiff {
  public static void main(String[] args) throws Exception {
    final String dir = args[0];
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(dir + "/src");
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    for (String ddl : new String[] { "CREATE DOCUMENT TYPE T", "CREATE PROPERTY T.id LONG", "CREATE PROPERTY T.s STRING",
        "CREATE PROPERTY T.i INTEGER", "CREATE PROPERTY T.l LONG", "CREATE PROPERTY T.sh SHORT", "CREATE PROPERTY T.bt BYTE",
        "CREATE PROPERTY T.f FLOAT", "CREATE PROPERTY T.d DOUBLE", "CREATE PROPERTY T.dec DECIMAL", "CREATE PROPERTY T.b BOOLEAN",
        "CREATE PROPERTY T.dt DATE", "CREATE PROPERTY T.ts DATETIME", "CREATE PROPERTY T.tsn DATETIME_NANOS",
        "CREATE PROPERTY T.tsm DATETIME_MICROS", "CREATE PROPERTY T.bin BINARY", "CREATE PROPERTY T.lst LIST",
        "CREATE PROPERTY T.mp MAP", "CREATE PROPERTY T.emb EMBEDDED", "CREATE PROPERTY T.lnk LINK", "CREATE PROPERTY T.vec ARRAY_OF_FLOATS",
        "CREATE PROPERTY T.txt STRING", "CREATE PROPERTY T.h LONG", "CREATE INDEX ON T (id) UNIQUE", "CREATE INDEX ON T (s) NOTUNIQUE",
        "CREATE INDEX ON T (txt) FULL_TEXT", "CREATE INDEX ON T (h) NOTUNIQUE_HASH", "CREATE VERTEX TYPE P", "CREATE PROPERTY P.name STRING",
        "CREATE INDEX ON P (name) UNIQUE", "CREATE EDGE TYPE K", "CREATE PROPERTY K.w DOUBLE" })
      db.command("sql", ddl);

    final Random r = new Random(41);
    final String[] strings = { "héllo 世界 🎉", "", "with \"quotes\", a \\ backslash,\na newline\tand a tab", "x".repeat(10_000), "\u0000nul",
        "ﬀ ligature, İ dotted, ß" };
    // -Dnoinf=true: leave the infinities out (#8871 stops the import at the first one), to compare everything else
    final boolean noInf = Boolean.getBoolean("noinf");
    final float[] floats = { Float.NaN, -0.0f, noInf ? 2.5f : Float.POSITIVE_INFINITY, Float.MIN_VALUE, 1.5f };
    final double[] doubles = { Double.NaN, -0.0, noInf ? -2.5 : Double.NEGATIVE_INFINITY, 1e-308, Double.MAX_VALUE };
    final String[] words = { "alpha", "beta", "gamma", "delta", "epsilon" };
    db.begin();
    MutableDocument previous = null;
    for (int i = 0; i < 3000; i++) {
      final MutableDocument d = db.newDocument("T");
      d.set("id", (long) i);
      if (i % 11 != 0)
        d.set("s", strings[i % strings.length]);
      d.set("i", i % 2 == 0 ? Integer.MIN_VALUE + i : Integer.MAX_VALUE - i, "l", i % 2 == 0 ? Long.MIN_VALUE + i : Long.MAX_VALUE - i);
      d.set("sh", (short) (i % 30000), "bt", (byte) (i % 250 - 125), "f", floats[i % floats.length], "d", doubles[i % doubles.length]);
      d.set("dec", new BigDecimal("12345678901234567890.123456789012345678").add(BigDecimal.valueOf(i)), "b", i % 3 == 0);
      d.set("dt", LocalDate.of(1900 + i % 300, 1 + i % 12, 1 + i % 28));
      d.set("ts", new Date(1_700_000_000_000L + i * 1_001L));
      d.set("tsn", Instant.ofEpochSecond(1_700_000_000L + i, 123_456_789L + i));
      d.set("tsm", LocalDateTime.of(2026, 1, 1, 0, 0).plusNanos(i * 1_001_000L));
      final byte[] bin = new byte[16 + i % 50];
      r.nextBytes(bin);
      bin[0] = 0;
      d.set("bin", bin);
      d.set("lst", new ArrayList<>(Arrays.asList(1, "a", null, 2.5, List.of("n", 2), Map.of("k", "v"))));
      final Map<String, Object> mp = new LinkedHashMap<>();
      mp.put("a", i);
      mp.put("nul", null);
      mp.put("nested", Map.of("deep", List.of(1, 2, 3)));
      d.set("mp", mp);
      final MutableEmbeddedDocument e = d.newEmbeddedDocument("T", "emb");
      e.set("inner", "embedded " + i, "n", (double) i / 3);
      if (previous != null)
        d.set("lnk", previous.getIdentity());
      final float[] v = new float[16];
      for (int k = 0; k < 16; k++)
        v[k] = r.nextFloat() * 2 - 1;
      d.set("vec", v);
      d.set("txt", words[i % 5] + " " + words[(i * 7) % 5] + " record" + i);
      d.set("h", (long) (i % 97));
      d.save();
      previous = d;
    }
    db.commit();
    db.command("sql", "CREATE INDEX ON T (vec) LSM_VECTOR METADATA { \"dimensions\": 16, \"similarity\": \"COSINE\" }");
    db.transaction(() -> db.command("sql", "DELETE FROM T WHERE id % 13 = 5"));
    db.transaction(() -> {
      final List<Vertex> ps = new ArrayList<>();
      for (int i = 0; i < 300; i++)
        ps.add(db.newVertex("P").set("name", "p" + i).save());
      for (int i = 0; i < 300; i++)
        for (int k = 1; k <= 3; k++)
          ps.get(i).asVertex().modify().newEdge("K", ps.get((i * k + 7) % 300), "w", i * 0.5 + k);
    });
    db.transaction(() -> db.command("sql", "DELETE FROM P WHERE name = 'p13'"));

    final Map<String, List<String>> s0 = snapshot(db, true), s0n = snapshot(db, false);
    final List<String> q0 = indexAnswers(db);
    System.out.printf("RESULT source: %d T, %d P, %d K records%n", s0.get("T").size(), s0.get("P").size(), s0.get("K").size());

    // 1. backup and restore
    // the statement writes into arcadedb.server.backupDirectory (set to <dir>/backups by run.sh) under the database name
    try (ResultSet rs = db.command("sql", "BACKUP DATABASE")) {
      System.out.println("RESULT backup: " + rs.next().toJSON());
    }
    db.close();
    final java.io.File[] archives = new java.io.File(dir + "/backups/src").listFiles();
    if (archives == null || archives.length == 0)
      throw new IllegalStateException("no backup archive in " + dir + "/backups/src");
    final String bk = "file://" + archives[0].getAbsolutePath();
    final DatabaseFactory rf = new DatabaseFactory(dir + "/restored");
    if (rf.exists())
      rf.open().drop();
    new com.arcadedb.integration.restore.Restore(bk, dir + "/restored").restoreDatabase();
    try (Database restored = rf.open()) {
      compare("backup -> restore", s0, snapshot(restored, true), q0, indexAnswers(restored));
    }

    // 2. export and import
    final Database src = f.open();
    // the statement writes exports/<name> under the working directory and takes a file name only
    try (ResultSet rs = src.command("sql", "EXPORT DATABASE file://bd-export.jsonl.tgz WITH overwrite = true")) {
      System.out.println("RESULT export: " + rs.next().toJSON());
    }
    src.close();
    final String exportFile = new java.io.File("exports/bd-export.jsonl.tgz").getAbsolutePath();
    final DatabaseFactory imf = new DatabaseFactory(dir + "/imported");
    if (imf.exists())
      imf.open().drop();
    try (Database imported = imf.create()) {
      imported.command("sql", "IMPORT DATABASE file://" + exportFile);
      compare("export -> import", s0n, snapshot(imported, false), q0, indexAnswers(imported));
      try (Database again = f.open()) {
        propertyDiff("export -> import", again, imported);
      }
    }
  }

  /** Per type, the sorted fingerprints of every record: property name, Java class, and value. */
  static Map<String, List<String>> snapshot(Database db, boolean withRids) {
    final Map<String, List<String>> out = new TreeMap<>();
    for (String type : new String[] { "T", "P", "K" }) {
      final List<String> l = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT FROM " + type)) {
        while (rs.hasNext()) {
          final Document d = (Document) rs.next().getRecord().get();
          final StringBuilder b = new StringBuilder(withRids ? d.getIdentity() + " " : "");
          for (String p : new TreeSet<>(d.getPropertyNames()))
            if (withRids || !p.equals("lnk"))
              b.append(p).append('=').append(fp(d.get(p))).append(' ');
          if (d instanceof Edge e)
            b.append(withRids ? "out=" + e.getOut() + " in=" + e.getIn() : "out.name=" + e.getOutVertex().getString("name") + " in.name="
                + e.getInVertex().getString("name"));
          if (d instanceof Vertex v)
            b.append("outdeg=").append(v.countEdges(Vertex.DIRECTION.OUT, "K")).append(" indeg=").append(v.countEdges(Vertex.DIRECTION.IN, "K"));
          l.add(b.toString());
        }
      }
      Collections.sort(l);
      out.put(type, l);
    }
    return out;
  }

  static String fp(Object v) {
    if (v == null)
      return "null";
    if (v instanceof byte[] a)
      return "byte[]" + Arrays.toString(a);
    if (v instanceof float[] a)
      return "float[]" + Arrays.toString(a);
    if (v instanceof Float x)
      return "Float:" + Float.floatToRawIntBits(x);
    if (v instanceof Double x)
      return "Double:" + Double.doubleToRawLongBits(x);
    if (v instanceof List<?> l) {
      final StringBuilder b = new StringBuilder("List[");
      for (Object o : l)
        b.append(fp(o)).append(',');
      return b.append(']').toString();
    }
    if (v instanceof Map<?, ?> m) {
      final StringBuilder b = new StringBuilder("Map{");
      for (Object k : new TreeSet<>(m.keySet()))
        b.append(k).append(':').append(fp(m.get(k))).append(',');
      return b.append('}').toString();
    }
    if (v instanceof EmbeddedDocument e) {
      final StringBuilder b = new StringBuilder("Emb{");
      for (String p : new TreeSet<>(e.getPropertyNames()))
        b.append(p).append(':').append(fp(e.get(p))).append(',');
      return b.append('}').toString();
    }
    return v.getClass().getSimpleName() + ":" + v;
  }

  /** Answers through the indexes: unique lookups, a full-text search, and the vector index's top 10 for fixed vectors. */
  static List<String> indexAnswers(Database db) {
    final List<String> out = new ArrayList<>();
    for (long id : new long[] { 0, 5, 18, 1000, 2999 })
      try (ResultSet rs = db.query("sql", "SELECT id, s FROM T WHERE id = ?", id)) {
        out.add("id=" + id + " -> " + (rs.hasNext() ? rs.next().toJSON().toString().length() : "none"));
      }
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE SEARCH_INDEX('T[txt]', 'gamma') = true")) {
      out.add("fulltext gamma -> " + rs.next().getProperty("c"));
    } catch (Exception e) {
      out.add("fulltext gamma -> " + e.getClass().getSimpleName());
    }
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE h = 7")) {
      out.add("hash h=7 -> " + rs.next().getProperty("c"));
    }
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE s = ?", "héllo 世界 🎉")) {
      out.add("notunique s -> " + rs.next().getProperty("c"));
    }
    final Random r = new Random(3);
    for (int q = 0; q < 5; q++) {
      final StringBuilder v = new StringBuilder();
      for (int k = 0; k < 16; k++)
        v.append(k == 0 ? "" : ", ").append(r.nextFloat() * 2 - 1);
      final List<Object> ids = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT id FROM (SELECT expand(vectorNeighbors('T[vec]', [" + v + "], 10, 200)))")) {
        while (rs.hasNext())
          ids.add(rs.next().getProperty("id"));
      } catch (Exception e) {
        ids.add(e.getClass().getSimpleName() + ": " + e.getMessage());
      }
      out.add("vector q" + q + " -> " + ids);
    }
    try (ResultSet rs = db.query("sql", "SELECT name FROM P WHERE name = 'p42'")) {
      out.add("P p42 -> " + rs.hasNext());
    }
    return out;
  }

  /** Per property of T, how many records (matched by id) differ between the two databases, with one example. */
  static void propertyDiff(String what, Database a, Database b) {
    final Map<String, Integer> count = new TreeMap<>();
    final Map<String, String> example = new TreeMap<>();
    try (ResultSet rs = a.query("sql", "SELECT FROM T")) {
      while (rs.hasNext()) {
        final Document x = (Document) rs.next().getRecord().get();
        Document y = null;
        try (ResultSet ry = b.query("sql", "SELECT FROM T WHERE id = ?", x.getLong("id"))) {
          if (ry.hasNext())
            y = (Document) ry.next().getRecord().get();
        }
        if (y == null) {
          count.merge("(record missing)", 1, Integer::sum);
          continue;
        }
        final Set<String> props = new TreeSet<>(x.getPropertyNames());
        props.addAll(y.getPropertyNames());
        for (String p : props) {
          if (p.equals("lnk"))
            continue;
          final String fx = fp(x.get(p)), fy = fp(y.get(p));
          if (!fx.equals(fy)) {
            count.merge(p, 1, Integer::sum);
            example.putIfAbsent(p, (fx.length() > 120 ? fx.substring(0, 120) + "..." : fx) + "  ->  " + (fy.length() > 120 ? fy.substring(0, 120) + "..." : fy));
          }
        }
      }
    }
    count.forEach((p, c) -> System.out.printf("RESULT %s: property %-5s differs in %d records, e.g. %s%n", what, p, c, example.getOrDefault(p, "")));
  }

  static void compare(String what, Map<String, List<String>> a, Map<String, List<String>> b, List<String> qa, List<String> qb) {
    int diffs = 0;
    for (String type : a.keySet()) {
      final List<String> x = a.get(type), y = b.getOrDefault(type, List.of());
      if (x.size() != y.size())
        System.out.printf("RESULT %s: %s count %d -> %d%n", what, type, x.size(), y.size());
      final Set<String> missing = new TreeSet<>(x), extra = new TreeSet<>(y);
      missing.removeAll(new HashSet<>(y));
      extra.removeAll(new HashSet<>(x));
      diffs += missing.size();
      int shown = 0;
      for (String m : missing) {
        if (shown++ >= 3)
          break;
        // show the property where the first differing record differs
        System.out.printf("RESULT %s: %s source record differs: %s%n", what, type, m.length() > 300 ? m.substring(0, 300) + "..." : m);
      }
      shown = 0;
      for (String m : extra) {
        if (shown++ >= 3)
          break;
        System.out.printf("RESULT %s: %s restored record:        %s%n", what, type, m.length() > 300 ? m.substring(0, 300) + "..." : m);
      }
    }
    int qd = 0;
    for (int i = 0; i < Math.max(qa.size(), qb.size()); i++) {
      final String x = i < qa.size() ? qa.get(i) : "-", y = i < qb.size() ? qb.get(i) : "-";
      if (!x.equals(y)) {
        qd++;
        System.out.printf("RESULT %s: index answer differs: %s  vs  %s%n", what, x, y);
      }
    }
    System.out.printf("RESULT %-18s %s: %d records differ, %d index answers differ%n", what, diffs == 0 && qd == 0 ? "ok   " : "DIFF ", diffs, qd);
  }
}
