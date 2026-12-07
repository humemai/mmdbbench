// Targeted check for upstream #8307 (literals are replaced by generated parameters before the SQL / Cypher statement and plan cache lookup), commits dcc1e83f42 .. eae8a7c13e,
// between af98f36528 and a77e4fef37.
// REMOVE WHEN: the 2026-10-11 regression sweep (a77e4fef37 against af98f36528) is handed back.
//
// java LiteralShapeDiff <empty directory> [seed]
// Two databases with the same data and the same indexes (INTEGER, LONG, DOUBLE, FLOAT, DECIMAL, STRING, case-insensitive STRING, DATETIME, BOOLEAN, LIST): "on" with the engine's
// default and "off" with arcadedb.queryLiteralParameterization=false (on a build without the setting both are the same code, which is the control). Every shape (single and
// multi literal, comparisons, IN lists, BETWEEN, LIKE, expressions, projections, ORDER BY/LIMIT, OR chains of 18 literals, inserts and updates read back with the Java class of
// each stored value, Cypher property filters, inline maps, UNWIND lists) is asked with literal tuples from a pool that straddles every numeric width, a fractional operand
// against an integer column, text escapes, case variants, unicode, empty strings, date forms, null. The answers (rows with the Java class of each value) must be equal
// between "on" and "off". Then 4 threads ask the first text of 20 fresh shapes at the same time. Output: one MISMATCH line per difference, ANS lines (a digest per query,
// so the output of two builds can be diffed), SUMMARY.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.math.BigDecimal;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;

public class LiteralShapeDiff {
  static final String[] NUM = { "0", "1", "-1", "5", "5.0", "5.5", "-5.5", "5.000001", "7", "2147483647", "2147483648", "-2147483648", "-2147483649", "9007199254740993",
      "9223372036854775807", "-9223372036854775808", "1e2", "0.1", "1.50", "2.0", "0x10", "'5'", "null", "true" };
  static final String[] STR = { "'a'", "'A'", "'b'", "\"a\"", "''", "'it''s'", "'it\\'s'", "'x y'", "'%'", "'ünï'", "'日本'", "'a\\nb'", "'\\u0041'", "'ab'", "'B'" };
  static final String[] DT = { "'2026-01-01 00:00:00'", "'2026-01-01'", "date('2026-01-01')", "1767225600000", "'2026-13-45'", "'2026-01-02 12:00:00'", "null" };
  static final Random R = new Random(1);

  static final class Shape { String lang, name, text; String[] slots; boolean ordered; Shape(String l, String n, String t, String... s) { lang = l; name = n; text = t; slots = s; } }
  static String[] pool(String k) { return k.equals("N") ? NUM : k.equals("S") ? STR : DT; }
  static String fill(Shape s, String[] vals) { String t = s.text; for (String v : vals) t = t.replaceFirst("@", java.util.regex.Matcher.quoteReplacement(v)); return t; }

  static List<Shape> shapes() {
    List<Shape> L = new ArrayList<>();
    for (String col : new String[] { "i", "l", "d", "f", "dec" }) {
      L.add(new Shape("sql", "eq-" + col, "SELECT id FROM T WHERE " + col + " = @", "N"));
      L.add(new Shape("sql", "gt-" + col, "SELECT id FROM T WHERE " + col + " > @", "N"));
      L.add(new Shape("sql", "range-" + col, "SELECT id FROM T WHERE " + col + " >= @ AND " + col + " < @", "N", "N"));
      L.add(new Shape("sql", "between-" + col, "SELECT id FROM T WHERE " + col + " BETWEEN @ AND @", "N", "N"));
      L.add(new Shape("sql", "in3-" + col, "SELECT id FROM T WHERE " + col + " IN [@, @, @]", "N", "N", "N"));
      L.add(new Shape("sql", "in1-" + col, "SELECT id FROM T WHERE " + col + " IN [@]", "N"));
      L.add(new Shape("sql", "ne-" + col, "SELECT id FROM T WHERE " + col + " <> @", "N"));
      L.add(new Shape("cypher", "c-eq-" + col, "MATCH (p:P) WHERE p." + col + " = @ RETURN p.id AS id", "N"));
      L.add(new Shape("cypher", "c-range-" + col, "MATCH (p:P) WHERE p." + col + " >= @ AND p." + col + " < @ RETURN p.id AS id", "N", "N"));
      L.add(new Shape("cypher", "c-in-" + col, "MATCH (p:P) WHERE p." + col + " IN [@, @] RETURN p.id AS id", "N", "N"));
    }
    for (String col : new String[] { "s", "sc" }) {
      L.add(new Shape("sql", "eq-" + col, "SELECT id FROM T WHERE " + col + " = @", "S"));
      L.add(new Shape("sql", "in2-" + col, "SELECT id FROM T WHERE " + col + " IN [@, @]", "S", "S"));
      L.add(new Shape("sql", "like-" + col, "SELECT id FROM T WHERE " + col + " LIKE @", "S"));
      L.add(new Shape("sql", "gt-" + col, "SELECT id FROM T WHERE " + col + " > @", "S"));
      L.add(new Shape("cypher", "c-eq-" + col, "MATCH (p:P) WHERE p." + col + " = @ RETURN p.id AS id", "S"));
      L.add(new Shape("cypher", "c-starts-" + col, "MATCH (p:P) WHERE p." + col + " STARTS WITH @ RETURN p.id AS id", "S"));
      L.add(new Shape("cypher", "c-contains-" + col, "MATCH (p:P) WHERE p." + col + " CONTAINS @ RETURN p.id AS id", "S"));
    }
    L.add(new Shape("sql", "eq-dt", "SELECT id FROM T WHERE dt = @", "D"));
    L.add(new Shape("sql", "gt-dt", "SELECT id FROM T WHERE dt > @", "D"));
    L.add(new Shape("sql", "range-dt", "SELECT id FROM T WHERE dt >= @ AND dt < @", "D", "D"));
    L.add(new Shape("cypher", "c-gt-dt", "MATCH (p:P) WHERE p.dt > @ RETURN p.id AS id", "D"));
    L.add(new Shape("sql", "multi4", "SELECT id FROM T WHERE i = @ AND l = @ AND d = @ AND s = @", "N", "N", "N", "S"));
    L.add(new Shape("sql", "or2", "SELECT id FROM T WHERE i = @ OR l = @", "N", "N"));
    L.add(new Shape("sql", "or-str-num", "SELECT id FROM T WHERE s = @ OR i = @", "S", "N"));
    StringBuilder or18 = new StringBuilder("SELECT id FROM T WHERE i = @"); String[] s18 = new String[18]; Arrays.fill(s18, "N"); for (int i = 1; i < 18; i++) or18.append(" OR i = @");
    L.add(new Shape("sql", "or18", or18.toString(), s18));
    L.add(new Shape("sql", "same-twice", "SELECT id FROM T WHERE i = @ AND i = @", "N", "N"));
    L.add(new Shape("sql", "expr-add", "SELECT id FROM T WHERE i + @ > @", "N", "N"));
    L.add(new Shape("sql", "expr-mul-proj", "SELECT id, i * @ AS x FROM T WHERE id < 40", "N"));
    L.add(new Shape("sql", "proj-alias", "SELECT @ AS x, @ AS y FROM T WHERE id < 3", "N", "S"));
    L.add(new Shape("sql", "proj-noalias", "SELECT @, @ FROM T WHERE id < 3", "N", "S"));
    L.add(new Shape("sql", "select-const", "SELECT @ + @ AS x", "N", "N"));
    L.add(new Shape("sql", "orderby-limit", "SELECT id FROM T WHERE i > @ ORDER BY id LIMIT 7", "N")); L.get(L.size() - 1).ordered = true;
    L.add(new Shape("sql", "orderby-expr", "SELECT id, i + @ AS x FROM T WHERE id < 30 ORDER BY i + @, id", "N", "N")); L.get(L.size() - 1).ordered = true;
    L.add(new Shape("sql", "groupby", "SELECT i, count(*) AS c FROM T WHERE l > @ GROUP BY i", "N"));
    L.add(new Shape("sql", "count", "SELECT count(*) AS c FROM T WHERE d < @", "N"));
    L.add(new Shape("sql", "method", "SELECT id FROM T WHERE s.toLowerCase() = @", "S"));
    L.add(new Shape("sql", "contains-list", "SELECT id FROM T WHERE lst CONTAINS @", "N"));
    L.add(new Shape("sql", "bool", "SELECT id FROM T WHERE b = true AND i = @", "N"));
    L.add(new Shape("sql", "nullcmp", "SELECT id FROM T WHERE i = @ OR l IS NULL AND s = @", "N", "S"));
    L.add(new Shape("sql", "subselect", "SELECT id FROM T WHERE i IN (SELECT i FROM T WHERE id = @)", "N"));
    L.add(new Shape("cypher", "c-multi", "MATCH (p:P) WHERE p.i = @ AND p.s = @ RETURN p.id AS id", "N", "S"));
    L.add(new Shape("cypher", "c-or", "MATCH (p:P) WHERE p.i = @ OR p.l = @ RETURN p.id AS id", "N", "N"));
    L.add(new Shape("cypher", "c-return-lit", "RETURN @ AS x, @ AS y", "N", "S"));
    L.add(new Shape("cypher", "c-return-noalias", "RETURN @, @", "N", "S"));
    L.add(new Shape("cypher", "c-unwind", "UNWIND [@, @] AS x RETURN x", "N", "N"));
    L.add(new Shape("cypher", "c-inline-map", "MATCH (p:P {i: @}) RETURN p.id AS id", "N"));
    L.add(new Shape("cypher", "c-orderby-limit", "MATCH (p:P) WHERE p.i > @ RETURN p.id AS id ORDER BY id LIMIT 7", "N")); L.get(L.size() - 1).ordered = true;
    L.add(new Shape("cypher", "c-count", "MATCH (p:P) WHERE p.d < @ RETURN count(p) AS c", "N"));
    L.add(new Shape("cypher", "c-with", "MATCH (p:P) WITH p, @ AS k WHERE p.i = k RETURN p.id AS id", "N"));
    L.add(new Shape("cypher", "c-case", "MATCH (p:P) WHERE p.id < 20 RETURN p.id AS id, CASE WHEN p.i > @ THEN @ ELSE @ END AS c", "N", "S", "S"));
    L.add(new Shape("cypher", "c-expr", "MATCH (p:P) WHERE p.i * @ > @ RETURN p.id AS id", "N", "N"));
    L.add(new Shape("cypher", "c-hop", "MATCH (p:P)-[e:E]->(q:P) WHERE p.i = @ AND e.w > @ RETURN p.id AS a, q.id AS b", "N", "N"));
    return L;
  }

  static String canon(String lang, Database db, String text, boolean ordered) {
    try (ResultSet rs = db.query(lang.equals("sql") ? "sql" : "opencypher", text)) {
      List<String> rows = new ArrayList<>();
      while (rs.hasNext()) {
        Result r = rs.next(); StringBuilder b = new StringBuilder();
        List<String> names = new ArrayList<>(r.getPropertyNames()); Collections.sort(names);
        for (String n : names) { if (n.startsWith("@")) continue; Object v = r.getProperty(n); b.append(n).append('=').append(v).append('(').append(v == null ? "null" : v.getClass().getSimpleName()).append(") "); }
        rows.add(b.toString());
      }
      if (!ordered) Collections.sort(rows);
      return rows.size() + " " + String.join(" | ", rows);
    } catch (Exception e) {
      return "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0].replaceAll("__lit_i\\d+", "LIT");
    }
  }
  static String digest(String s) {
    try { byte[] d = MessageDigest.getInstance("MD5").digest(s.getBytes("UTF-8")); StringBuilder b = new StringBuilder(); for (int i = 0; i < 6; i++) b.append(String.format("%02x", d[i])); return b.toString() + "/" + (s.startsWith("ERR") ? s.substring(0, Math.min(s.length(), 90)) : s.split(" ", 2)[0]); }
    catch (Exception e) { throw new RuntimeException(e); }
  }

  static void load(Database db, long seed) {
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.command("sql", "CREATE VERTEX TYPE P");
    db.command("sql", "CREATE EDGE TYPE E");
    db.command("sql", "CREATE DOCUMENT TYPE W");
    for (String t : new String[] { "T", "P" }) {
      db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
      db.command("sql", "CREATE PROPERTY " + t + ".i INTEGER");
      db.command("sql", "CREATE PROPERTY " + t + ".l LONG");
      db.command("sql", "CREATE PROPERTY " + t + ".d DOUBLE");
      db.command("sql", "CREATE PROPERTY " + t + ".f FLOAT");
      db.command("sql", "CREATE PROPERTY " + t + ".dec DECIMAL");
      db.command("sql", "CREATE PROPERTY " + t + ".s STRING");
      db.command("sql", "CREATE PROPERTY " + t + ".sc STRING");
      db.command("sql", "CREATE PROPERTY " + t + ".dt DATETIME");
      db.command("sql", "CREATE PROPERTY " + t + ".b BOOLEAN");
      for (String c : new String[] { "i", "l", "d", "f", "dec", "s", "sc", "dt" }) db.command("sql", "CREATE INDEX ON " + t + " (" + c + ") NOTUNIQUE");
    }
    db.command("sql", "CREATE PROPERTY E.w INTEGER");
    final String[] ss = { "a", "A", "b", "B", "ab", "it's", "x y", "%", "ünï", "日本", "a\nb", "", "Ab" };
    Random r = new Random(seed);
    db.transaction(() -> {
      List<com.arcadedb.graph.MutableVertex> vs = new ArrayList<>();
      for (int k = 0; k < 400; k++) {
        int i = r.nextInt(14) - 6; if (k % 41 == 0) i = Integer.MAX_VALUE; if (k % 43 == 0) i = Integer.MIN_VALUE;
        Long l = (long) i * 3; if (k % 37 == 0) l = Long.MAX_VALUE; if (k % 39 == 0) l = Long.MIN_VALUE; if (k % 47 == 0) l = 9007199254740993L; if (k % 53 == 0) l = null;
        Double d = i + 0.5 * (k % 3); if (k % 59 == 0) d = null;
        BigDecimal dec = new BigDecimal(i).setScale(k % 3); if (k % 61 == 0) dec = null;
        String s = ss[r.nextInt(ss.length)]; if (k % 67 == 0) s = null;
        long dt = 1767225600000L + (long) (k % 50) * 3600_000L;
        for (String type : new String[] { "T", "P" }) {
          com.arcadedb.database.MutableDocument m = type.equals("T") ? db.newDocument("T") : db.newVertex("P");
          m.set("id", k); if (k % 71 != 0) m.set("i", i); if (l != null) m.set("l", l); if (d != null) { m.set("d", d); m.set("f", (float) (double) d); } if (dec != null) m.set("dec", dec);
          if (s != null) { m.set("s", s); m.set("sc", s); } m.set("dt", new Date(dt)); m.set("b", k % 2 == 0);
          if (type.equals("T")) m.set("lst", List.of(i, i + 1));
          m.save(); if (type.equals("P")) vs.add((com.arcadedb.graph.MutableVertex) m);
        }
      }
      for (int k = 0; k < 800; k++) { com.arcadedb.graph.MutableEdge e = vs.get(r.nextInt(vs.size())).newEdge("E", vs.get(r.nextInt(vs.size()))); e.set("w", r.nextInt(10)); e.save(); }
    });
  }

  static List<String[]> tuples(Shape s, Random r) {
    List<String[]> out = new ArrayList<>();
    if (s.slots.length == 1) { for (String v : pool(s.slots[0])) out.add(new String[] { v }); return out; }
    for (int k = 0; k < 45; k++) { String[] t = new String[s.slots.length]; for (int j = 0; j < t.length; j++) { String[] p = pool(s.slots[j]); t[j] = p[r.nextInt(p.length)]; } out.add(t); }
    return out;
  }

  static int checks = 0, bad = 0, errs = 0;
  public static void main(String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final long seed = a.length > 1 ? Long.parseLong(a[1]) : 5;
    GlobalConfiguration cfg = GlobalConfiguration.findByKey("arcadedb.queryLiteralParameterization");
    System.out.println("setting arcadedb.queryLiteralParameterization " + (cfg == null ? "absent in this build (both databases run the same code)" : "present, default " + cfg.getDefValue()));
    DatabaseFactory fon = new DatabaseFactory(a[0] + "/on"), foff = new DatabaseFactory(a[0] + "/off");
    if (fon.exists()) fon.open().drop(); if (foff.exists()) foff.open().drop();
    Database on = fon.create(), off = foff.create();
    if (cfg != null) off.getConfiguration().setValue(cfg, false);
    load(on, seed); load(off, seed);
    if (cfg != null) System.out.println("effective on=" + on.getConfiguration().getValueAsBoolean(cfg) + " off=" + off.getConfiguration().getValueAsBoolean(cfg));
    Random r = new Random(seed * 13);
    for (Shape s : shapes()) {
      int n = 0, b0 = bad;
      for (String[] tup : tuples(s, r)) {
        String text = fill(s, tup);
        String x = canon(s.lang, on, text, s.ordered), y = canon(s.lang, off, text, s.ordered);
        String x2 = canon(s.lang, on, text, s.ordered);   // the same text again: the exact-text cache
        checks++; n++;
        if (x.startsWith("ERR")) errs++;
        if (!x.equals(y) || !x.equals(x2)) { bad++; System.out.println("MISMATCH " + s.name + " | " + text + " | on: " + x + " | off: " + y + (x.equals(x2) ? "" : " | on again: " + x2)); }
        else System.out.println("ANS " + s.name + " | " + text + " | " + digest(x));
      }
      System.out.println("shape " + s.name + ": " + n + " texts, " + (bad - b0) + " mismatches");
    }
    // write shapes: values written through literals, read back with their Java class
    String[][] writes = { { "sql", "INSERT INTO W SET k = ?, a = @, s = @", "NS" }, { "sql", "UPDATE W SET a = @, s = @ WHERE k = ?", "NS" }, { "cypher", "CREATE (w:WV {k: ?}) SET w.a = @, w.s = @", "NS" } };
    for (String[] w : writes) {
      int n = 0, b0 = bad;
      for (int k = 0; k < 60; k++) {
        String av = NUM[r.nextInt(NUM.length)], sv = STR[r.nextInt(STR.length)];
        String[] res = new String[2];
        for (int d = 0; d < 2; d++) {
          Database db = d == 0 ? on : off;
          String t = w[1].replaceFirst("@", java.util.regex.Matcher.quoteReplacement(av)).replaceFirst("@", java.util.regex.Matcher.quoteReplacement(sv)).replace("?", String.valueOf(k));
          try {
            db.begin();
            if (w[0].equals("sql")) {
              if (w[1].startsWith("UPDATE")) db.command("sql", "INSERT INTO W SET k = " + k + ", a = 0, s = 'x'").close();
              db.command("sql", t).close();
              res[d] = canon("sql", db, "SELECT k, a, s FROM W WHERE k = " + k, false);
            } else {
              db.command("opencypher", t).close();
              res[d] = canon("cypher", db, "MATCH (w:WV {k: " + k + "}) RETURN w.k AS k, w.a AS a, w.s AS s", false);
            }
            db.rollback();
          } catch (Exception e) { try { db.rollback(); } catch (Exception e2) { } res[d] = "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0].replaceAll("__lit_i\\d+", "LIT"); }
        }
        checks++; n++;
        if (!res[0].equals(res[1])) { bad++; System.out.println("MISMATCH write " + w[1] + " | a=" + av + " s=" + sv + " | on: " + res[0] + " | off: " + res[1]); }
        else System.out.println("ANS write " + w[1] + " | a=" + av + " s=" + sv + " | " + digest(res[0]));
      }
      System.out.println("write " + w[1] + ": " + n + " texts, " + (bad - b0) + " mismatches");
    }
    // concurrent first sight of fresh shapes: 4 threads, each its own literal, all asking at once
    int cbad = 0, cn = 0;
    ExecutorService ex = Executors.newFixedThreadPool(4);
    for (int sh = 0; sh < 20; sh++) {
      final String shape = "SELECT id FROM T WHERE i = @ AND l > @ AND " + (sh % 2 == 0 ? "d" : "f") + " < @" + " AND id <> 100000".repeat(sh / 2);   // distinct shape per round (the number of extra conjuncts and d / f)
      final String[][] tup = new String[4][3];
      for (int t = 0; t < 4; t++) for (int j = 0; j < 3; j++) tup[t][j] = NUM[r.nextInt(14)];
      final CyclicBarrier bar = new CyclicBarrier(4);
      List<Future<String>> fs = new ArrayList<>();
      for (int t = 0; t < 4; t++) { final int tt = t; fs.add(ex.submit(() -> { bar.await(); String txt = shape; for (String v : tup[tt]) txt = txt.replaceFirst("@", v); return canon("sql", on, txt, false); })); }
      for (int t = 0; t < 4; t++) {
        String txt = shape; for (String v : tup[t]) txt = txt.replaceFirst("@", v);
        String got = fs.get(t).get(), exp = canon("sql", off, txt, false); cn++; checks++;
        if (!got.equals(exp)) { cbad++; bad++; System.out.println("MISMATCH concurrent round " + sh + " thread " + t + " | " + txt + " | on: " + got + " | off: " + exp); }
      }
    }
    ex.shutdown();
    System.out.println("concurrent first sight: " + cn + " texts, " + cbad + " mismatches");
    on.close(); off.close();
    System.out.println("SUMMARY checks " + checks + " mismatches " + bad + " errors-in-on " + errs);
  }
}
