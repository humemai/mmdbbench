import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.query.QueryEngine;
import com.google.gson.*;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;
import java.util.regex.*;

/**
 * Parser / planner fuzz harness (no oracle): mutate seed statements, classify every outcome, cluster the unexpected ones,
 * watchdog every query with a 10 s timeout that dumps the worker stack.
 * Usage:
 *   PFuzz DB fuzz LANG(sql|cypher) MODE(parse|exec) FROM_CASE TO_CASE MUT_PER_SEED RNG_SEED TAG
 *   PFuzz DB deep LANG TAG [FROM_CASE]
 * Exit code 3 = hang (the case id is on the last "HANG" line of /out/TAG.log; the driver restarts at id+1).
 */
public class PFuzz {
  static Database db;
  static String lang;          // "sql" or "opencypher"
  static String langFile;      // sql | cypher
  static ExecutorService ex;
  static PrintStream log;
  static String tag;
  static long timeoutMs = Long.getLong("timeoutMs", 6_000);
  static final Map<String, int[]> clusters = new TreeMap<>();
  static final Map<String, Integer> expected = new TreeMap<>();
  static final Map<String, Integer> written = new HashMap<>();
  static int nOk, nExpected, nUnexpected, nSlow;
  static PrintStream unexpOut;

  // ------------------------------------------------------------------ fixture
  static void cmd(String s) {
    try { db.command("sql", s).close(); } catch (Exception e) { System.out.println("FIXTURE FAIL " + s + " -> " + e.getMessage()); }
  }

  static void fixture() {
    cmd("CREATE VERTEX TYPE Person IF NOT EXISTS");
    cmd("CREATE PROPERTY Person.id INTEGER");
    cmd("CREATE PROPERTY Person.name STRING");
    cmd("CREATE PROPERTY Person.age INTEGER");
    cmd("CREATE PROPERTY Person.score DOUBLE");
    cmd("CREATE PROPERTY Person.city STRING");
    cmd("CREATE PROPERTY Person.tags LIST");
    cmd("CREATE PROPERTY Person.active BOOLEAN");
    cmd("CREATE PROPERTY Person.born DATETIME");
    cmd("CREATE PROPERTY Person.nn INTEGER (mandatory true, notnull true)");
    cmd("CREATE INDEX ON Person (id) UNIQUE");
    cmd("CREATE INDEX ON Person (name) NOTUNIQUE");
    cmd("CREATE INDEX ON Person (age) NOTUNIQUE");
    cmd("CREATE INDEX ON Person (city, age) NOTUNIQUE");
    cmd("CREATE EDGE TYPE Knows IF NOT EXISTS");
    cmd("CREATE PROPERTY Knows.since INTEGER");
    cmd("CREATE VERTEX TYPE City IF NOT EXISTS");
    cmd("CREATE EDGE TYPE LivesIn IF NOT EXISTS");
    cmd("CREATE DOCUMENT TYPE Doc IF NOT EXISTS");
    cmd("CREATE PROPERTY Doc.id INTEGER");
    cmd("CREATE PROPERTY Doc.txt STRING");
    cmd("CREATE PROPERTY Doc.n INTEGER");
    cmd("CREATE PROPERTY Doc.f DOUBLE");
    cmd("CREATE INDEX ON Doc (n) NOTUNIQUE");
    cmd("CREATE INDEX ON Doc (id) UNIQUE_HASH");
    cmd("CREATE INDEX ON Doc (txt) FULL_TEXT");
    if (!db.getSchema().existsType("V")) cmd("CREATE VERTEX TYPE V IF NOT EXISTS");
    if (!db.getSchema().existsType("E")) cmd("CREATE EDGE TYPE E IF NOT EXISTS");
    String[] cities = {"Rome", "Oslo", "Lima", "Kyiv", "Cairo"};
    db.transaction(() -> {
      for (int i = 0; i < 5; i++) db.command("sql", "CREATE VERTEX City SET name = ?, id = ?", cities[i], i).close();
      for (int i = 0; i < 100; i++) {
        MutableVertex v = db.newVertex("Person");
        v.set("id", i);
        if (i % 17 != 0) v.set("name", "n" + i);
        if (i % 13 != 0) v.set("age", i % 40);
        v.set("score", i * 1.5);
        if (i % 7 != 0) v.set("city", cities[i % 5]);
        v.set("tags", i % 3 == 0 ? List.of("a", "b") : List.of("c"));
        v.set("active", i % 2 == 0);
        v.set("born", java.time.LocalDateTime.of(1980 + i % 30, 1 + i % 12, 1 + i % 28, 12, 0));
        v.set("nn", i * 3);
        v.set("extra", i % 5 == 0 ? Map.of("k", i, "s", "x") : null);
        v.save();
      }
    });
    db.transaction(() -> {
      for (int i = 0; i < 300; i++)
        db.command("sql", "CREATE EDGE Knows FROM (SELECT FROM Person WHERE id = ?) TO (SELECT FROM Person WHERE id = ?) SET since = ?", i % 100, (i * 7 + 3) % 100, 2000 + i % 25).close();
      for (int i = 0; i < 100; i++)
        db.command("sql", "CREATE EDGE LivesIn FROM (SELECT FROM Person WHERE id = ?) TO (SELECT FROM City WHERE id = ?)", i, i % 5).close();
      for (int i = 0; i < 100; i++) {
        MutableDocument d = db.newDocument("Doc");
        d.set("id", i); d.set("txt", "the quick brown fox " + i + (i % 2 == 0 ? " jumps" : " sleeps")); d.set("n", i % 10); d.set("f", i / 4.0);
        d.set("tags", List.of("x" + (i % 3))); d.set("m", Map.of("a", i));
        d.save();
      }
    });
  }

  // ------------------------------------------------------------------ query execution under watchdog
  static final class Outcome {
    Throwable t; boolean ok; long ms; int rows;
  }

  static Object[] bindArgs(Random r) { return new Object[0]; }

  static Outcome run(String q, String mode, Map<String, Object> params, long caseId) {
    final Outcome o = new Outcome();
    final long t0 = System.nanoTime();
    Future<?> f = ex.submit(() -> {
      try {
        if (mode.equals("parse")) {
          QueryEngine qe = db.getQueryEngine(lang);
          qe.analyze(q);
        } else {
          try (ResultSet rs = db.query(lang, q, params)) {
            int n = 0;
            while (rs.hasNext() && n < 5000) {
              Result row = rs.next();
              if (n < 5) row.toJSON();
              n++;
            }
            o.rows = n;
          }
        }
        o.ok = true;
      } catch (Throwable t) {
        o.t = t;
      }
    });
    try {
      f.get(timeoutMs, TimeUnit.MILLISECONDS);
    } catch (TimeoutException te) {
      // find the worker thread's stack
      StringBuilder sb = new StringBuilder();
      for (Map.Entry<Thread, StackTraceElement[]> e : Thread.getAllStackTraces().entrySet())
        if (e.getKey().getName().startsWith("pfuzz-worker")) for (StackTraceElement s : e.getValue()) sb.append("    at ").append(s).append('\n');
      String stack = sb.toString();
      log.println("HANG case=" + caseId + " qlen=" + q.length() + " mode=" + mode + " q=" + abbreviate(q, 600));
      log.println(stack);
      saveFull("hang", caseId, q, null);
      log.flush();
      System.out.println("HANG case=" + caseId + " qlen=" + q.length());
      System.out.println(stack.lines().limit(25).reduce("", (a, b) -> a + b + "\n"));
      System.out.flush();
      flushSummary();
      Runtime.getRuntime().halt(3);
    } catch (Exception e) {
      throw new RuntimeException(e);
    }
    o.ms = (System.nanoTime() - t0) / 1_000_000;
    return o;
  }

  static String abbreviate(String s, int n) {
    String x = s.length() > n ? s.substring(0, n) + "...[" + s.length() + " chars]" : s;
    return x.replace("\n", "\\n").replace("\r", "\\r");
  }

  static final Set<String> UNEXPECTED_ROOTS = Set.of(
      "java.lang.NullPointerException", "java.lang.ClassCastException", "java.lang.ArrayIndexOutOfBoundsException",
      "java.lang.IndexOutOfBoundsException", "java.lang.StringIndexOutOfBoundsException", "java.lang.IllegalStateException",
      "java.util.ConcurrentModificationException", "java.lang.NumberFormatException", "java.lang.StackOverflowError",
      "java.lang.OutOfMemoryError", "java.lang.ArithmeticException", "java.lang.UnsupportedOperationException",
      "java.lang.NegativeArraySizeException", "java.util.NoSuchElementException", "java.lang.IllegalArgumentException",
      "java.lang.AssertionError", "java.lang.ArrayStoreException", "java.util.regex.PatternSyntaxException",
      "java.lang.InternalError", "java.util.EmptyStackException", "java.lang.ExceptionInInitializerError",
      "java.lang.NoClassDefFoundError", "java.lang.VerifyError", "java.time.DateTimeException", "java.time.format.DateTimeParseException",
      "java.util.MissingResourceException", "java.lang.CloneNotSupportedException", "java.io.UncheckedIOException",
      "java.lang.RuntimeException", "java.lang.Exception", "java.lang.Error");

  /** returns null when the failure is an ordinary ArcadeDB error, else "tier|rootclass @ frames". */
  static String classify(Throwable t) {
    List<Throwable> chain = new ArrayList<>();
    for (Throwable c = t; c != null && chain.size() < 25; c = c.getCause()) {
      chain.add(c);
      if (c.getCause() == c) break;
    }
    Throwable top = chain.get(0);
    // deepest cause with an unexpected class
    Throwable bad = null;
    for (Throwable c : chain) if (UNEXPECTED_ROOTS.contains(c.getClass().getName())) bad = c;
    boolean topArcade = top.getClass().getName().startsWith("com.arcadedb.");
    String tier;
    Throwable focus;
    if (bad != null) {
      tier = topArcade ? "T2wrapped" : "T1raw";
      focus = bad;
      // a generic RuntimeException/Exception wrapper around an arcade exception is just a wrapper
      String bn = bad.getClass().getName();
      if ((bn.equals("java.lang.RuntimeException") || bn.equals("java.lang.Exception")) && chain.size() > 1) {
        boolean inner = false;
        for (Throwable c : chain) if (c != bad && UNEXPECTED_ROOTS.contains(c.getClass().getName()) && !c.getClass().getName().equals("java.lang.RuntimeException") && !c.getClass().getName().equals("java.lang.Exception")) inner = true;
        if (!inner) {
          // RuntimeException with arcade cause: treat by the cause
          Throwable root = chain.get(chain.size() - 1);
          if (root.getClass().getName().startsWith("com.arcadedb.")) return null;
          focus = root;
        }
      }
    } else if (!topArcade) {
      tier = "T1raw"; focus = chain.get(chain.size() - 1);
    } else {
      // arcade exception: flag a missing or literal 'null' message as T3
      String m = top.getMessage();
      if (m == null || m.equals("null")) { tier = "T3nullmsg"; focus = top; }
      else return null;
    }
    StringBuilder sb = new StringBuilder();
    sb.append(tier).append('|').append(focus.getClass().getName()).append(" @");
    int k = 0;
    for (StackTraceElement s : focus.getStackTrace()) {
      if (s.getClassName().startsWith("com.arcadedb.") ) {
        sb.append(' ').append(s.getClassName().substring(s.getClassName().lastIndexOf('.') + 1)).append('.').append(s.getMethodName());
        if (++k == 3) break;
      }
    }
    if (k == 0) {
      StackTraceElement[] st = focus.getStackTrace();
      for (int i = 0; i < Math.min(2, st.length); i++) sb.append(' ').append(st[i].getClassName()).append('.').append(st[i].getMethodName());
    }
    return sb.toString();
  }

  static String stackText(Throwable t, int frames) {
    StringBuilder sb = new StringBuilder();
    int depth = 0;
    for (Throwable c = t; c != null && depth < 8; c = c.getCause(), depth++) {
      sb.append(depth == 0 ? "" : "Caused by: ").append(c.getClass().getName()).append(": ").append(abbreviate(String.valueOf(c.getMessage()), 300)).append('\n');
      int n = 0;
      for (StackTraceElement s : c.getStackTrace()) { sb.append("    at ").append(s).append('\n'); if (++n >= frames) break; }
      if (c.getCause() == c) break;
    }
    return sb.toString();
  }

  static void saveFull(String kind, long caseId, String q, String extra) {
    try {
      String sha = hex(MessageDigest.getInstance("SHA-1").digest(q.getBytes(StandardCharsets.UTF_8))).substring(0, 12);
      boolean small = q.length() <= 200_000;
      JsonObject j = new JsonObject();
      j.addProperty("kind", kind); j.addProperty("case", caseId); j.addProperty("sha", sha); j.addProperty("qlen", q.length());
      j.addProperty("q", small ? q : q.substring(0, 2000) + "...[truncated]"); if (extra != null) j.addProperty("extra", extra);
      synchronized (unexpOut) { unexpOut.println(new Gson().toJson(j)); unexpOut.flush(); }
    } catch (Exception e) { throw new RuntimeException(e); }
  }

  static String hex(byte[] b) { StringBuilder sb = new StringBuilder(); for (byte x : b) sb.append(String.format("%02x", x)); return sb.toString(); }

  /** classify and account one outcome; returns true when unexpected. */
  static boolean account(long caseId, String q, Outcome o) {
    if (o.ms > 2000) { nSlow++; log.println("SLOW case=" + caseId + " ms=" + o.ms + " qlen=" + q.length() + " q=" + abbreviate(q, 300)); saveFull("slow", caseId, q, "ms=" + o.ms); }
    if (o.ok) { nOk++; return false; }
    String key = classify(o.t);
    if (key == null) {
      nExpected++;
      expected.merge(o.t.getClass().getSimpleName(), 1, Integer::sum);
      return false;
    }
    nUnexpected++;
    int[] c = clusters.computeIfAbsent(key, k -> new int[1]);
    c[0]++;
    int w = written.merge(key, 1, Integer::sum);
    if (w <= 4) {
      saveFull("unexpected", caseId, q, key + "\n" + stackText(o.t, 14));
      log.println("UNEXPECTED[" + key + "] case=" + caseId + " qlen=" + q.length() + " q=" + abbreviate(q, 400));
    }
    return true;
  }

  static void flushSummary() {
    try (PrintStream p = new PrintStream(new FileOutputStream("/out/" + tag + ".summary.txt"), true)) {
      p.println("ok=" + nOk + " expectedErr=" + nExpected + " unexpected=" + nUnexpected + " slow=" + nSlow);
      p.println("-- expected exception classes");
      expected.forEach((k, v) -> p.println("  " + v + "\t" + k));
      p.println("-- unexpected clusters");
      clusters.forEach((k, v) -> p.println("  " + v[0] + "\t" + k));
    } catch (IOException e) { e.printStackTrace(); }
  }

  // ------------------------------------------------------------------ mutation
  static final Pattern TOK = Pattern.compile("'(?:[^'\\\\]|\\\\.)*'?|\"(?:[^\"\\\\]|\\\\.)*\"?|`[^`]*`?|/\\*.*?(?:\\*/|$)|--[^\\n]*|//[^\\n]*|\\s+|[A-Za-z_$@#:][A-Za-z0-9_$.]*|\\d+(?:\\.\\d+)?(?:[eE][+-]?\\d+)?|.", Pattern.DOTALL);

  static List<String> tokens(String s) {
    List<String> out = new ArrayList<>();
    int n = s.length(), i = 0;
    while (i < n) {
      char c = s.charAt(i); int j = i + 1;
      if (Character.isWhitespace(c)) { while (j < n && Character.isWhitespace(s.charAt(j))) j++; }
      else if (c == '\'' || c == '"' || c == '`') {
        while (j < n && s.charAt(j) != c) { if (s.charAt(j) == '\\' && c != '`') j++; j++; }
        j = Math.min(n, j + 1);
      } else if (c == '/' && i + 1 < n && s.charAt(i + 1) == '*') {
        int e = s.indexOf("*/", i + 2); j = e < 0 ? n : e + 2;
      } else if ((c == '-' && i + 1 < n && s.charAt(i + 1) == '-') || (c == '/' && i + 1 < n && s.charAt(i + 1) == '/')) {
        while (j < n && s.charAt(j) != '\n') j++;
      } else if (Character.isLetter(c) || c == '_' || c == '$' || c == '@' || c == '#' || c == ':') {
        while (j < n && (Character.isLetterOrDigit(s.charAt(j)) || s.charAt(j) == '_' || s.charAt(j) == '$' || s.charAt(j) == '.')) j++;
      } else if (Character.isDigit(c)) {
        while (j < n && (Character.isDigit(s.charAt(j)) || s.charAt(j) == '.')) j++;
        if (j < n && (s.charAt(j) == 'e' || s.charAt(j) == 'E')) { j++; if (j < n && (s.charAt(j) == '+' || s.charAt(j) == '-')) j++; while (j < n && Character.isDigit(s.charAt(j))) j++; }
      } else if (Character.isHighSurrogate(c) && j < n && Character.isLowSurrogate(s.charAt(j))) j++;
      out.add(s.substring(i, j)); i = j;
    }
    return out;
  }

  static final String[] VOCAB = ("select from where and or not in is null true false like between contains containsany containsall containstext matches instanceof "
      + "order by group limit skip offset unwind timeout let parallel fetchplan as distinct count sum min max avg first last traverse match return with create "
      + "delete insert into update set upsert remove merge on case when then else end optional call yield union all exists any none single reduce extract filter "
      + "( ) [ ] { } , ; : . * + - / % = == != <> < > <= >= -> <- --> <-- | & ! ? $ @ # ^ ~ \\ ` ' \" /* */ // -- 0 1 -1 1.5 1e3 0x1F 999999999999999999999 'a' '' \"b\" `c` null "
      + "?  :p $p $1 {p} @rid @type @this @class #1:0 #-1:-1 $parent $current $matched $depth out in both outE inE bothE outV inV  V E Person Knows Doc id name age "
      + "bucket cluster edge vertex type document index property schema database begin commit rollback if foreach return while script sleep console lock "
      + "extends link embedded list map set STRING INTEGER DATETIME ").split(" +");

  static final String[] SPECIAL = {
      "'", "\"", "`", "/*", "*/", "--", "//", "\u0000", "\u0001\u0002", "\u001b[0m", "\u007f", "\u0085", "\u2028", "\u2029", "\ufeff", "\u202e",
      "\ud83d\ude00", "\ud83d", "\ude00", "\uffff", "\ufffe", "é", "ß", "İ", "Ω", "日本語", "\\", "\\u0041", "\\'", "''''", "\\\\", "\r\n", "\t",
      "9223372036854775807", "9223372036854775808", "-9223372036854775808", "-9223372036854775809", "2147483648", "1e999999", "1e-999999", "0.0000000000000000000000000001",
      "123456789012345678901234567890123456789012345678901234567890", "NaN", "Infinity", "-Infinity", "0x", "0xFFFFFFFFFFFFFFFFFF", "0b102", "1_000", "1.e3", ".5", "5.", "1..2", "--1",
      "#", "#1:1", "#99999:99999999", "#-1:-1", "#0:0", "#1:", "@rid", "$", "$$", "${x}", "{{x}}", "%s", "%n", "${jndi:ldap://x}", "<script>", "../../etc/passwd",
      "SELECT", "{", "}", "[", "]", "(", ")", "()", "[]", "{}", ":", ";", ",", "..", "...", "?", "??", ":?", "::", "->", "<-", "<->", "-[", "]-", "-[]-", "()-[]->()", "(:)", "(n:)", "[:", "{:}",
  };

  static String repeat(String s, int n) {
    StringBuilder sb = new StringBuilder(s.length() * n);
    for (int i = 0; i < n; i++) sb.append(s);
    return sb.toString();
  }

  static final int[] DEPTHS = {1, 10, 100, 1000, 10000};
  static final int[] FDEPTHS = {1, 2, 3, 5, 10, 30, 100, 250, 1000};

  static String[] wrapper(Random r, int kind, int d) {
    switch (kind) {
      case 0: return new String[] {repeat("(", d), repeat(")", d)};
      case 1: return new String[] {repeat("[", d), repeat("]", d)};
      case 2: return new String[] {repeat("{a:", d), repeat("}", d)};
      case 3: { String[] fs = {"abs", "coalesce", "ifnull", "size", "toString", "length", "max", "sum", "count", "toLower", "format", "distinct"}; String f = fs[r.nextInt(fs.length)]; return new String[] {repeat(f + "(", d), repeat(")", d)}; }
      case 4: return new String[] {repeat("CASE WHEN true THEN ", d), repeat(" END", d)};
      case 5: return new String[] {repeat("NOT ", d), ""};
      case 6: return new String[] {repeat("- ", d), ""};
      case 7: return new String[] {repeat("(SELECT FROM ", d), repeat(")", d)};
      case 8: return new String[] {repeat("CALL { ", d), repeat(" }", d)};
      case 9: return new String[] {repeat("[x IN ", d), repeat(" | x]", d)};
      case 10: return new String[] {repeat("(", d), repeat(" OR 1)", d)};
      case 11: return new String[] {repeat("EXISTS { ", d), repeat(" }", d)};
      case 12: return new String[] {repeat("[", d), repeat("][0]", d)};
      default: return new String[] {repeat("(", d), repeat(" + 1)", d)};
    }
  }

  static String mutate(List<String> corpus, int seedIdx, Random r) {
    String seed = corpus.get(seedIdx);
    List<String> t = tokens(seed);
    int n = 1 + r.nextInt(3);
    for (int i = 0; i < n; i++) t = mutateOnce(t, corpus, r);
    StringBuilder sb = new StringBuilder();
    for (String s : t) sb.append(s);
    return sb.toString();
  }

  static List<String> mutateOnce(List<String> t, List<String> corpus, Random r) {
    List<String> o = new ArrayList<>(t);
    if (o.isEmpty()) { o.add(VOCAB[r.nextInt(VOCAB.length)]); return o; }
    int op = r.nextInt(100);
    int i = r.nextInt(o.size());
    if (op < 14) { // delete 1..3 tokens
      int k = 1 + r.nextInt(3);
      for (int j = 0; j < k && i < o.size(); j++) o.remove(i);
    } else if (op < 24) { // duplicate a span
      int len = 1 + r.nextInt(Math.min(6, o.size() - i)); List<String> span = new ArrayList<>(o.subList(i, i + len));
      int times = r.nextInt(10) < 8 ? 1 : (r.nextInt(10) < 5 ? 10 : 200);
      for (int k = 0; k < times; k++) o.addAll(i, span);
    } else if (op < 32) { // swap
      int j = r.nextInt(o.size()); Collections.swap(o, i, j);
    } else if (op < 44) { // replace with vocab
      o.set(i, VOCAB[r.nextInt(VOCAB.length)]);
    } else if (op < 54) { // insert vocab
      o.add(i, " " + VOCAB[r.nextInt(VOCAB.length)] + " ");
    } else if (op < 60) { // replace with token from another seed
      List<String> other = tokens(corpus.get(r.nextInt(corpus.size())));
      if (!other.isEmpty()) o.set(i, other.get(r.nextInt(other.size())));
    } else if (op < 66) { // splice prefix + other suffix
      List<String> other = tokens(corpus.get(r.nextInt(corpus.size())));
      List<String> res = new ArrayList<>(o.subList(0, i));
      if (!other.isEmpty()) res.addAll(other.subList(r.nextInt(other.size()), other.size()));
      return res;
    } else if (op < 72) { // truncate (token or char level)
      if (r.nextBoolean()) return new ArrayList<>(o.subList(0, i));
      StringBuilder sb = new StringBuilder(); for (String s : o) sb.append(s);
      String s = sb.toString(); int c = r.nextInt(s.length() + 1);
      return new ArrayList<>(List.of(s.substring(0, c)));
    } else if (op < 82) { // nest a span
      int j = Math.min(o.size(), i + 1 + r.nextInt(Math.max(1, o.size() - i)));
      if (r.nextInt(3) == 0) j = i + 1;
      int d = FDEPTHS[(int) (Math.pow(r.nextDouble(), 2) * FDEPTHS.length)];
      String[] w = wrapper(r, r.nextInt(14), d);
      List<String> res = new ArrayList<>(o.subList(0, i)); res.add(w[0]); res.addAll(o.subList(i, j)); res.add(w[1]); res.addAll(o.subList(j, o.size()));
      return res;
    } else if (op < 91) { // special literal
      o.add(r.nextBoolean() ? i : o.size(), SPECIAL[r.nextInt(SPECIAL.length)]);
    } else if (op < 93) { // big
      int what = r.nextInt(6);
      String big;
      switch (what) {
        case 0: big = repeat("a", 100_000 + r.nextInt(900_000)); break;
        case 1: big = "'" + repeat("x", 200_000 + r.nextInt(800_000)) + "'"; break;
        case 2: { StringBuilder sb = new StringBuilder("["); for (int k = 0; k < 100_000; k++) { if (k > 0) sb.append(','); sb.append(k); } big = sb.append(']').toString(); break; }
        case 3: big = repeat("1+", 50_000) + "1"; break;
        case 4: big = repeat("é", 300_000); break;
        default: big = "`" + repeat("q", 500_000) + "`";
      }
      o.set(i, big);
    } else { // char flip
      String s = o.get(i);
      if (!s.isEmpty()) {
        int c = r.nextInt(s.length());
        String rep = String.valueOf((char) (r.nextBoolean() ? 32 + r.nextInt(95) : r.nextInt(0x3000)));
        o.set(i, s.substring(0, c) + rep + s.substring(c + 1));
      }
    }
    return o;
  }

  // ------------------------------------------------------------------ main
  static List<String> loadSeeds(String file) throws IOException {
    List<String> out = new ArrayList<>();
    try (BufferedReader br = Files.newBufferedReader(Paths.get("/seeds/" + file + ".jsonl"), StandardCharsets.UTF_8)) {
      String line; Gson g = new Gson();
      while ((line = br.readLine()) != null) out.add(g.fromJson(line, JsonObject.class).get("q").getAsString());
    }
    return out;
  }

  static Map<String, Object> randomParams(Random r) {
    Map<String, Object> m = new HashMap<>();
    Object[] vals = {1, 0L, -5, 2.5, "x", "", "it's", null, true, List.of(1, 2), List.of(), Map.of("a", 1), "日本語"};
    for (String k : new String[] {"p", "p1", "p2", "name", "id", "0", "1", "2", "param", "a", "x", "n", "limit", "skip"})
      m.put(k, vals[r.nextInt(vals.length)]);
    return m;
  }

  public static void main(String[] a) throws Exception {
    String dbPath = a[0]; String what = a[1];
    lang = a[2].equals("cypher") ? "opencypher" : a[2].equals("xlang") ? "sql" : a[2]; langFile = a[2].equals("cypher") ? "cypher" : a[2];
    final long stack = Long.getLong("stack", 0);
    ex = Executors.newSingleThreadExecutor(rn -> { Thread th = new Thread(null, rn, "pfuzz-worker", stack); th.setDaemon(true); return th; });
    DatabaseFactory f = new DatabaseFactory(dbPath);
    if (f.exists()) f.open().drop();
    db = f.create();
    fixture();
    System.out.println("fixture ok: Person=" + db.countType("Person", true) + " Knows=" + db.countType("Knows", true) + " Doc=" + db.countType("Doc", true));
    if (what.equals("fuzz")) fuzz(a);
    else if (what.equals("deep")) Deep.run(a);
    else if (what.equals("meta")) Meta.run(a);
    else if (what.equals("params")) Params.run(a);
    else if (what.equals("pos")) Pos.run(a);
    else if (what.equals("kw")) Kw.run(a);
    else if (what.equals("forms")) Forms.run(a);
    System.out.println("Person after=" + db.countType("Person", true) + " Knows=" + db.countType("Knows", true) + " Doc=" + db.countType("Doc", true));
    flushSummary();
    db.close();
    System.exit(0);
  }

  static void fuzz(String[] a) throws Exception {
    String mode = a[3]; long from = Long.parseLong(a[4]), to = Long.parseLong(a[5]); int mps = Integer.parseInt(a[6]); long rng = Long.parseLong(a[7]); tag = a[8];
    log = new PrintStream(new FileOutputStream("/out/" + tag + ".log", true), true);
    unexpOut = new PrintStream(new FileOutputStream("/out/" + tag + ".unexpected.jsonl", true), true);
    List<String> corpus = loadSeeds(langFile);
    log.println("== start " + tag + " mode=" + mode + " lang=" + lang + " seeds=" + corpus.size() + " from=" + from + " to=" + to + " mps=" + mps + " rng=" + rng + " " + new Date());
    long t0 = System.currentTimeMillis();
    long lastSeed = -1; boolean live = true;
    for (long caseId = from; caseId < to; caseId++) {
      int seedIdx = (int) (caseId / mps); int k = (int) (caseId % mps);
      if (seedIdx >= corpus.size()) break;
      String seed = corpus.get(seedIdx);
      if (seedIdx != lastSeed) {
        lastSeed = seedIdx; live = true;
        if (mode.equals("exec")) { // baseline: the seed itself must run cleanly, else skip it
          Outcome b = run(seed, "exec", Collections.emptyMap(), -1000 - seedIdx);
          if (!b.ok) live = false;
        }
      }
      if (!live) { caseId += (mps - k - 1); continue; }
      Random r = new Random(rng * 1_000_003L + caseId);
      String q;
      try { q = mutate(corpus, seedIdx, r); } catch (Throwable th) { log.println("HARNESS mutate failed case=" + caseId + " " + th); continue; }
      Map<String, Object> params = (mode.equals("exec") && r.nextInt(2) == 0) ? randomParams(r) : Collections.emptyMap();
      Outcome o = run(q, mode, params, caseId);
      account(caseId, q, o);
      if (caseId % 5000 == 0) { log.println("progress case=" + caseId + " seed=" + seedIdx + " " + (System.currentTimeMillis() - t0) / 1000 + "s ok=" + nOk + " exp=" + nExpected + " unexp=" + nUnexpected); flushSummary(); }
    }
    log.println("== done " + tag + " ok=" + nOk + " exp=" + nExpected + " unexp=" + nUnexpected + " " + (System.currentTimeMillis() - t0) / 1000 + "s");
    System.out.println("done " + tag + " ok=" + nOk + " exp=" + nExpected + " unexp=" + nUnexpected + " slow=" + nSlow + " " + (System.currentTimeMillis() - t0) / 1000 + "s");
    flushSummary();
  }
}

class Deep {
  /** name, query pairs per language; depth d. */
  static List<String[]> cases(String lang, int d) {
    List<String[]> c = new ArrayList<>();
    boolean sql = lang.equals("sql");
    String R = sql ? "SELECT " : "RETURN ";
    String SX = sql ? " AS x" : " AS x";
    String P = sql ? "SELECT FROM Person WHERE " : "MATCH (n:Person) WHERE ";
    String PE = sql ? "" : " RETURN n.id";
    String id = sql ? "id" : "n.id";
    String inner1 = "1";
    String bool = id + " = 1";
    // value contexts
    c.add(new String[] {"paren-value", R + PFuzz.repeat("(", d) + "1" + PFuzz.repeat(")", d) + SX});
    c.add(new String[] {"paren-where", P + PFuzz.repeat("(", d) + bool + PFuzz.repeat(")", d) + PE});
    c.add(new String[] {"list-nest", R + PFuzz.repeat("[", d) + "1" + PFuzz.repeat("]", d) + SX});
    c.add(new String[] {"map-nest", R + PFuzz.repeat(sql ? "{\"a\":" : "{a:", d) + "1" + PFuzz.repeat("}", d) + SX});
    c.add(new String[] {"func-nest", R + PFuzz.repeat("abs(", d) + "1" + PFuzz.repeat(")", d) + SX});
    c.add(new String[] {"coalesce-nest", R + PFuzz.repeat("coalesce(null,", d) + "1" + PFuzz.repeat(")", d) + SX});
    c.add(new String[] {"case-nest", R + PFuzz.repeat("CASE WHEN true THEN ", d) + "1" + PFuzz.repeat(" ELSE 0 END", d) + SX});
    c.add(new String[] {"case-else-nest", R + PFuzz.repeat("CASE WHEN false THEN 0 ELSE ", d) + "1" + PFuzz.repeat(" END", d) + SX});
    c.add(new String[] {"not-chain", P + PFuzz.repeat("NOT ", d) + "(" + bool + ")" + PE});
    c.add(new String[] {"not-paren-nest", P + PFuzz.repeat("NOT (", d) + bool + PFuzz.repeat(")", d) + PE});
    c.add(new String[] {"minus-chain", R + PFuzz.repeat("- ", d) + "1" + SX});
    c.add(new String[] {"minus-paren-nest", R + PFuzz.repeat("-(", d) + "1" + PFuzz.repeat(")", d) + SX});
    c.add(new String[] {"add-chain", R + PFuzz.repeat("1 + ", d) + "1" + SX});
    c.add(new String[] {"mul-chain", R + PFuzz.repeat("1 * ", d) + "1" + SX});
    c.add(new String[] {"concat-chain", R + PFuzz.repeat("'a' + ", d) + "'b'" + SX});
    c.add(new String[] {"or-chain", P + PFuzz.repeat(bool + " OR ", d) + bool + PE});
    c.add(new String[] {"and-chain", P + PFuzz.repeat(bool + " AND ", d) + bool + PE});
    c.add(new String[] {"or-distinct-chain", P + chain(id + " = ", " OR ", d) + PE});
    c.add(new String[] {"in-list", P + id + " IN [" + chain("", ",", d) + "]" + PE});
    c.add(new String[] {"in-list-strings", P + id + " IN [" + strs(d) + "]" + PE});
    c.add(new String[] {"list-literal", R + "[" + chain("", ",", d) + "]" + SX});
    c.add(new String[] {"projection-columns", R + cols(d)});
    c.add(new String[] {"order-by-cols", P + "1 = 1" + (sql ? " ORDER BY " : " RETURN n.id ORDER BY ") + chainOrd(id, d)});
    if (sql) {
      c.add(new String[] {"subquery-from", "SELECT FROM " + PFuzz.repeat("(SELECT FROM ", d) + "Person" + PFuzz.repeat(")", d)});
      c.add(new String[] {"subquery-where", "SELECT FROM Person WHERE id IN " + PFuzz.repeat("(SELECT id FROM Person WHERE id IN ", d) + "[1]" + PFuzz.repeat(")", d)});
      c.add(new String[] {"subquery-proj", "SELECT " + PFuzz.repeat("(SELECT ", d) + "1" + PFuzz.repeat(")", d) + " AS x"});
      c.add(new String[] {"union-chain", "SELECT 1 AS x " + PFuzz.repeat("UNION ALL SELECT 1 AS x ", d)});
      c.add(new String[] {"let-chain", "SELECT $v0 FROM Person LIMIT 1 LET " + lets(d)});
      c.add(new String[] {"traverse-nest", "TRAVERSE out() FROM (" + PFuzz.repeat("SELECT FROM (", d) + "SELECT FROM Person LIMIT 1" + PFuzz.repeat(")", d) + ") MAXDEPTH 1"});
      c.add(new String[] {"array-index-chain", "SELECT tags" + PFuzz.repeat("[0]", d) + " AS x FROM Person LIMIT 1"});
      c.add(new String[] {"method-chain", "SELECT name" + PFuzz.repeat(".toLowerCase()", d) + " AS x FROM Person LIMIT 1"});
      c.add(new String[] {"dot-chain", "SELECT extra" + PFuzz.repeat(".k", d) + " AS x FROM Person LIMIT 1"});
      c.add(new String[] {"ifnull-nest", "SELECT " + PFuzz.repeat("ifnull(null, ", d) + "1" + PFuzz.repeat(")", d) + " AS x"});
      c.add(new String[] {"match-chain", "MATCH {type: Person, as: a" + ", where: (id = 1)}" + PFuzz.repeat(".out(){as: b}", Math.min(d, 200)) + " RETURN a.id"});
      c.add(new String[] {"match-where-nest", "MATCH {type: Person, as: a, where: " + PFuzz.repeat("(", d) + "id = 1" + PFuzz.repeat(")", d) + "} RETURN a.id"});
      c.add(new String[] {"script-stmts", "BEGIN;" + PFuzz.repeat("SELECT 1;", d) + "COMMIT"});
    } else {
      c.add(new String[] {"pattern-paren", "MATCH " + PFuzz.repeat("(", d) + "n:Person" + PFuzz.repeat(")", d) + " RETURN n.id"});
      c.add(new String[] {"pattern-paren-path", "MATCH " + PFuzz.repeat("(", d) + "(n:Person)-[:Knows]->(m)" + PFuzz.repeat(")", d) + " RETURN n.id"});
      c.add(new String[] {"hop-chain", "MATCH (n:Person)" + PFuzz.repeat("-[:Knows]->()", d) + " RETURN count(*) AS c"});
      c.add(new String[] {"hop-chain-named", "MATCH (n:Person)" + PFuzz.repeat("-[:Knows]->(:Person)", d) + " RETURN count(*) AS c"});
      c.add(new String[] {"match-clauses", PFuzz.repeat("MATCH (n:Person {id: 1}) ", d) + "RETURN n.id"});
      c.add(new String[] {"optional-match-clauses", "MATCH (n:Person {id: 1}) " + PFuzz.repeat("OPTIONAL MATCH (n)-[:Knows]->(m) ", d) + "RETURN n.id"});
      c.add(new String[] {"with-chain", "MATCH (n:Person {id: 1}) " + PFuzz.repeat("WITH n ", d) + "RETURN n.id"});
      c.add(new String[] {"with-chain-where", "MATCH (n:Person {id: 1}) " + PFuzz.repeat("WITH n WHERE n.id = 1 ", d) + "RETURN n.id"});
      c.add(new String[] {"unwind-chain", PFuzz.repeat("UNWIND [1] AS x ", d) + "RETURN 1 AS z"});
      c.add(new String[] {"union-chain", "RETURN 1 AS x " + PFuzz.repeat("UNION ALL RETURN 1 AS x ", d)});
      c.add(new String[] {"union-distinct-chain", "RETURN 1 AS x " + PFuzz.repeat("UNION RETURN 1 AS x ", d)});
      c.add(new String[] {"call-subquery-nest", PFuzz.repeat("CALL { ", d) + "RETURN 1 AS x" + PFuzz.repeat(" }", d) + " RETURN x"});
      c.add(new String[] {"call-subquery-seq", PFuzz.repeat("CALL { RETURN 1 AS y } ", d) + "RETURN 1 AS x"});
      c.add(new String[] {"exists-subquery-nest", "MATCH (n:Person) WHERE " + PFuzz.repeat("EXISTS { MATCH (n) WHERE ", d) + "true" + PFuzz.repeat(" }", d) + " RETURN n.id"});
      c.add(new String[] {"collect-subquery-nest", "RETURN " + PFuzz.repeat("COLLECT { RETURN ", d) + "1" + PFuzz.repeat(" }", d) + " AS x"});
      c.add(new String[] {"list-comprehension-nest", "RETURN " + PFuzz.repeat("[x IN ", d) + "[1]" + PFuzz.repeat(" | x]", d) + " AS z"});
      c.add(new String[] {"list-comprehension-src-nest", "RETURN " + PFuzz.repeat("[x IN [1] | ", d) + "1" + PFuzz.repeat("]", d) + " AS z"});
      c.add(new String[] {"list-comprehension-where-nest", "RETURN " + PFuzz.repeat("[x IN [1] WHERE ", d) + "true" + PFuzz.repeat("]", d) + " AS z"});
      c.add(new String[] {"reduce-nest", "RETURN " + PFuzz.repeat("reduce(a = 0, x IN [1] | ", d) + "1" + PFuzz.repeat(")", d) + " AS z"});
      c.add(new String[] {"any-nest", "RETURN " + PFuzz.repeat("any(x IN [1] WHERE ", d) + "true" + PFuzz.repeat(")", d) + " AS z"});
      c.add(new String[] {"pattern-comprehension-nest", "MATCH (n:Person {id: 1}) RETURN " + PFuzz.repeat("[(n)-[:Knows]->(m) | ", d) + "1" + PFuzz.repeat("]", d) + " AS z"});
      c.add(new String[] {"subscript-chain", "RETURN [[1]]" + PFuzz.repeat("[0]", d) + " AS z"});
      c.add(new String[] {"property-chain", "WITH {a: 1} AS m RETURN m" + PFuzz.repeat(".a", d) + " AS z"});
      c.add(new String[] {"quantified-path", "MATCH (n:Person {id: 1})" + PFuzz.repeat("(", d) + "(a)-[:Knows]->(b)" + PFuzz.repeat(")", d) + "{1} RETURN n.id"});
      c.add(new String[] {"label-or-chain", "MATCH (n:" + chain("", "|", d).replaceAll("(\\d+)", "L$1") + "|Person) RETURN count(*) AS c"});
      c.add(new String[] {"labels-chain", "MATCH (n" + chainLabels(d) + ") RETURN count(*) AS c"});
      c.add(new String[] {"return-distinct-order", "MATCH (n:Person) RETURN DISTINCT n.id AS id ORDER BY " + chainOrd("id", d)});
    }
    return c;
  }

  static String chain(String pre, String sep, int d) {
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < d; i++) { sb.append(pre).append(i); if (i + 1 < d) sb.append(sep); }
    return sb.toString();
  }

  static String strs(int d) {
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < d; i++) { sb.append("'s").append(i).append("'"); if (i + 1 < d) sb.append(","); }
    return sb.toString();
  }

  static String cols(int d) {
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < d; i++) { sb.append("1 AS c").append(i); if (i + 1 < d) sb.append(", "); }
    return sb.toString();
  }

  static String lets(int d) {
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < d; i++) { sb.append("$v").append(i).append(" = 1"); if (i + 1 < d) sb.append(", "); }
    return sb.toString();
  }

  static String chainOrd(String id, int d) {
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < d; i++) { if (i > 0) sb.append(", "); sb.append(id); }
    return sb.toString();
  }

  static String chainLabels(int d) {
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < d; i++) sb.append(":Person");
    return sb.toString();
  }

  static final int[] DEPTHS = {1, 10, 100, 1000, 10000, 100000};

  static void run(String[] a) throws Exception {
    PFuzz.tag = a[3];
    long from = a.length > 4 ? Long.parseLong(a[4]) : 0;
    PFuzz.log = new PrintStream(new FileOutputStream("/out/" + PFuzz.tag + ".log", true), true);
    PFuzz.unexpOut = new PrintStream(new FileOutputStream("/out/" + PFuzz.tag + ".unexpected.jsonl", true), true);
    PFuzz.log.println("== deep " + PFuzz.lang + " " + new Date());
    long id = 0;
    for (int d : DEPTHS) {
      List<String[]> cs = cases(PFuzz.lang, d);
      for (String[] c : cs) {
        long cid = id++;
        if (cid < from) continue;
        String q = c[1];
        PFuzz.Outcome o = PFuzz.run(q, "exec", Collections.emptyMap(), cid);
        String res;
        if (o.ok) res = "OK rows=" + o.rows;
        else { Throwable r = o.t; Throwable root = r; while (root.getCause() != null && root.getCause() != root) root = root.getCause();
          res = "ERR " + r.getClass().getSimpleName() + (root != r ? " <- " + root.getClass().getSimpleName() : "") + " : " + PFuzz.abbreviate(String.valueOf(r.getMessage()), 90); }
        String key = PFuzz.classify(o.t == null ? new Throwable("x") : o.t);
        boolean unexpected = !o.ok && key != null;
        String line = String.format("DEEP %-30s depth=%-6d qlen=%-8d %6dms  %s%s", c[0], d, q.length(), o.ms, res, unexpected ? "   <<UNEXPECTED " + key + ">>" : "");
        System.out.println(line); PFuzz.log.println(line);
        if (unexpected) PFuzz.account(cid, q, o);
        else if (o.ms > 2000) PFuzz.account(cid, q, o);
      }
    }
  }
}

/** Metamorphic checks: one predicate tree, many renderings (whitespace, comments, case, parentheses, quoting, commuting, literal forms, parameters) and tree rewrites. */
class Meta {
  static final class Col {
    final String name, type; final boolean nullable;
    Col(String n, String t, boolean nl) { name = n; type = t; nullable = nl; }
  }
  static final Col ID = new Col("id", "I", false), NN = new Col("nn", "I", false), SCORE = new Col("score", "D", false), ACTIVE = new Col("active", "B", false),
      AGE = new Col("age", "I", true), NAME = new Col("name", "S", true), CITY = new Col("city", "S", true);
  static final Col[] COLS = {ID, NN, SCORE, ACTIVE, AGE, NAME, CITY};
  static final Col[] NONNULL = {ID, NN, SCORE, ACTIVE};

  static abstract class P {}
  static final class Atom extends P { String kind; Col c; String op; Object[] vals; }
  static final class And extends P { P a, b; And(P a, P b) { this.a = a; this.b = b; } }
  static final class Or extends P { P a, b; Or(P a, P b) { this.a = a; this.b = b; } }
  static final class Not extends P { P a; Not(P a) { this.a = a; } }
  static final class Const extends P { boolean v; Const(boolean v) { this.v = v; } }

  static Object lit(Col c, Random r) {
    switch (c.name) {
      case "id": return r.nextInt(110) - 3;
      case "nn": return r.nextInt(100) * 3 + (r.nextInt(4) == 0 ? 1 : 0);
      case "score": return r.nextInt(100) * 1.5 + (r.nextInt(5) == 0 ? 0.5 : 0);
      case "active": return r.nextBoolean();
      case "age": return r.nextInt(44) - 2;
      case "name": return "n" + (r.nextInt(5) == 0 ? "" : String.valueOf(r.nextInt(100)));
      default: return new String[] {"Rome", "Oslo", "Lima", "Kyiv", "Cairo", "Nowhere"}[r.nextInt(6)];
    }
  }

  static Atom atom(Random r, boolean nonNull) {
    Col[] cs = nonNull ? NONNULL : COLS;
    Col c = cs[r.nextInt(cs.length)];
    Atom a = new Atom(); a.c = c;
    int k = r.nextInt(100);
    boolean str = c.type.equals("S"), bool = c.type.equals("B");
    if (bool) { a.kind = "CMP"; a.op = r.nextBoolean() ? "=" : "<>"; a.vals = new Object[] {r.nextBoolean()}; return a; }
    if (k < 50) { a.kind = "CMP"; a.op = new String[] {"=", "<>", "<", "<=", ">", ">="}[r.nextInt(6)]; a.vals = new Object[] {lit(c, r)}; }
    else if (k < 65) { a.kind = "IN"; int n = 1 + r.nextInt(3); a.vals = new Object[n]; for (int i = 0; i < n; i++) a.vals[i] = lit(c, r); }
    else if (k < 75 && !str) { a.kind = "BETWEEN"; Object x = lit(c, r), y = lit(c, r); boolean sw = ((Number) x).doubleValue() > ((Number) y).doubleValue(); a.vals = sw ? new Object[] {y, x} : new Object[] {x, y}; }
    else if (k < 83) { a.kind = r.nextBoolean() ? "ISNULL" : "ISNOTNULL"; a.vals = new Object[0]; }
    else if (k < 92 && str) { a.kind = "PREFIX"; String s = (String) lit(c, r); a.vals = new Object[] {s.substring(0, Math.min(s.length(), 1 + r.nextInt(2)))}; }
    else { a.kind = "CMP"; a.op = "="; a.vals = new Object[] {lit(c, r)}; }
    return a;
  }

  static P gen(Random r, int depth, boolean nonNull) {
    int k = r.nextInt(100);
    if (depth == 0 || k < 30) return atom(r, nonNull);
    if (k < 60) return new And(gen(r, depth - 1, nonNull), gen(r, depth - 1, nonNull));
    if (k < 85) return new Or(gen(r, depth - 1, nonNull), gen(r, depth - 1, nonNull));
    return new Not(gen(r, depth - 1, nonNull));
  }

  // ---- rewrites that cannot change the meaning
  static String opposite(String op) { switch (op) { case "=": return "<>"; case "<>": return "="; case "<": return ">="; case "<=": return ">"; case ">": return "<="; default: return "<"; } }

  static Atom cmp(Col c, String op, Object v) { Atom a = new Atom(); a.kind = "CMP"; a.c = c; a.op = op; a.vals = new Object[] {v}; return a; }

  static P rewrite(P p, Random r) {
    boolean hit = r.nextInt(100) < 35;
    if (p instanceof And x) {
      P a = rewrite(x.a, r), b = rewrite(x.b, r);
      if (!hit) return new And(a, b);
      switch (r.nextInt(5)) {
        case 0: return new And(b, a);
        case 1: return new Not(new Or(new Not(a), new Not(b)));
        case 2: return new And(new And(a, b), new Const(true));
        case 3: if (b instanceof Or o) return new Or(new And(a, o.a), new And(a, o.b)); return new And(new And(a, b), new And(b, a));
        default: return new Not(new Not(new And(a, b)));
      }
    }
    if (p instanceof Or x) {
      P a = rewrite(x.a, r), b = rewrite(x.b, r);
      if (!hit) return new Or(a, b);
      switch (r.nextInt(4)) {
        case 0: return new Or(b, a);
        case 1: return new Not(new And(new Not(a), new Not(b)));
        case 2: return new Or(new Or(a, b), new Const(false));
        default: return new Or(new Or(a, b), new Or(b, a));
      }
    }
    if (p instanceof Not x) {
      P a = rewrite(x.a, r);
      if (!hit) return new Not(a);
      if (a instanceof And y) return new Or(new Not(y.a), new Not(y.b));
      if (a instanceof Or y) return new And(new Not(y.a), new Not(y.b));
      if (a instanceof Not y) return y.a;
      if (a instanceof Atom y && y.kind.equals("CMP") && !y.c.nullable && !y.c.type.equals("B")) return cmp(y.c, opposite(y.op), y.vals[0]);
      if (a instanceof Atom y && y.kind.equals("ISNULL")) { Atom z = new Atom(); z.kind = "ISNOTNULL"; z.c = y.c; z.vals = y.vals; return z; }
      if (a instanceof Atom y && y.kind.equals("ISNOTNULL")) { Atom z = new Atom(); z.kind = "ISNULL"; z.c = y.c; z.vals = y.vals; return z; }
      return new Not(a);
    }
    if (p instanceof Atom a) {
      if (!hit) return a;
      if (a.kind.equals("IN") && a.vals.length == 1) return cmp(a.c, "=", a.vals[0]);
      if (a.kind.equals("IN")) { P o = cmp(a.c, "=", a.vals[0]); for (int i = 1; i < a.vals.length; i++) o = new Or(o, cmp(a.c, "=", a.vals[i])); return o; }
      if (a.kind.equals("BETWEEN")) return new And(cmp(a.c, ">=", a.vals[0]), cmp(a.c, "<=", a.vals[1]));
      if (a.kind.equals("CMP") && a.op.equals("=")) { Atom z = new Atom(); z.kind = "IN"; z.c = a.c; z.vals = new Object[] {a.vals[0]}; return z; }
      if (a.kind.equals("CMP") && !a.c.nullable && !a.c.type.equals("B") && r.nextBoolean()) return new Not(cmp(a.c, opposite(a.op), a.vals[0]));
      return a;
    }
    return p;
  }

  // ---- rendering
  static final class Style {
    int kc, ws, parens, bt, comm, sq, num, param, neq, shape;
    long rw;
    Style copy() { Style s = new Style(); s.kc = kc; s.ws = ws; s.parens = parens; s.bt = bt; s.comm = comm; s.sq = sq; s.num = num; s.param = param; s.neq = neq; s.shape = shape; s.rw = rw; return s; }
    String describe() { return "kc=" + kc + " ws=" + ws + " parens=" + parens + " bt=" + bt + " comm=" + comm + " sq=" + sq + " num=" + num + " param=" + param + " neq=" + neq + " shape=" + shape + " rw=" + rw; }
    static final String[] KNOBS = {"kc", "ws", "parens", "bt", "comm", "sq", "num", "param", "neq", "rw"};
    int get(String k) { switch (k) { case "kc": return kc; case "ws": return ws; case "parens": return parens; case "bt": return bt; case "comm": return comm; case "sq": return sq; case "num": return num; case "param": return param; case "neq": return neq; default: return rw == 0 ? 0 : 1; } }
    void zero(String k) { switch (k) { case "kc": kc = 0; break; case "ws": ws = 0; break; case "parens": parens = 0; break; case "bt": bt = 0; break; case "comm": comm = 0; break; case "sq": sq = 0; break; case "num": num = 0; break; case "param": param = 0; break; case "neq": neq = 0; break; default: rw = 0; } }
  }

  static Style randomStyle(Random r, boolean sql) {
    Style s = new Style();
    s.kc = r.nextInt(3); s.ws = r.nextInt(6); s.parens = r.nextInt(3); s.bt = r.nextInt(3) == 0 ? 1 : 0; s.comm = r.nextInt(2); s.sq = r.nextInt(3) == 0 ? 1 : 0;
    s.num = r.nextInt(3) == 0 ? 1 + r.nextInt(3) : 0; s.param = r.nextInt(3) == 0 ? 1 + r.nextInt(3) : 0; s.neq = sql && r.nextInt(3) == 0 ? 1 : 0;
    s.rw = r.nextInt(2) == 0 ? 1 + r.nextInt(1_000_000) : 0;
    if (!sql && s.param == 1) s.param = 2;
    // knobs are mostly independent; keep a bias towards a single knob so that failures attribute themselves
    if (r.nextInt(3) == 0) { Style o = new Style(); String k = Style.KNOBS[r.nextInt(Style.KNOBS.length)]; Style t = s.copy(); for (String z : Style.KNOBS) if (!z.equals(k)) t.zero(z); return t; }
    return s;
  }

  static final class Ctx {
    boolean sql; Style st; Random r; List<Object> pos = new ArrayList<>(); Map<String, Object> named = new LinkedHashMap<>(); int pn;
    List<String> t = new ArrayList<>();
    void kw(String k) { t.add("\u0001" + k); }
    void tok(String k) { t.add(k); }
    String ident(String n) { return st.bt == 1 ? "`" + n + "`" : n; }
    String colRef(Col c) { return sql ? ident(c.name) : (st.bt == 1 ? "`n`." : "n.") + ident(c.name); }
  }

  static String str(String s, Ctx cx) {
    int q = cx.st.sq;
    if (q == 0 || q == 1) { char d = q == 0 ? '\'' : '"'; return d + s.replace("\\", "\\\\").replace(String.valueOf(d), "\\" + d) + d; }
    return "'" + s + "'";
  }

  static String num(Object v, Ctx cx) {
    int m = cx.st.num;
    if (v instanceof Integer i) {
      switch (m) { case 1: return i + ".0"; case 2: return i + "e0"; case 3: return i >= 0 && !cx.sql ? "0x" + Integer.toHexString(i) : String.valueOf(i); default: return String.valueOf(i); }
    }
    double d = ((Number) v).doubleValue();
    switch (m) { case 1: return String.format(Locale.ROOT, "%.3f", d); case 2: return String.format(Locale.ROOT, "%.4e", d).replace("e+0", "e").replace("e+", "e"); case 3: return d == Math.rint(d) ? String.valueOf((long) d) : String.valueOf(d); default: return String.valueOf(d); }
  }

  static void litTok(Object v, Ctx cx) {
    if (cx.st.param != 0 && cx.st.param != 3) {
      if (cx.st.param == 1 && cx.sql) { cx.pos.add(v); cx.tok("?"); }
      else { String n = "p" + cx.pn++; cx.named.put(n, v); cx.tok((cx.sql ? ":" : "$") + n); }
      return;
    }
    if (v instanceof Boolean b) { cx.kw(b ? "TRUE" : "FALSE"); return; }
    if (v instanceof String s) { cx.tok(str(s, cx)); return; }
    cx.tok(num(v, cx));
  }

  static String flip(String op) { switch (op) { case "<": return ">"; case "<=": return ">="; case ">": return "<"; case ">=": return "<="; default: return op; } }

  static void atomTok(Atom a, Ctx cx) {
    String col = cx.colRef(a.c);
    switch (a.kind) {
      case "CMP": {
        String op = a.op.equals("<>") && cx.st.neq == 1 && cx.sql ? "!=" : a.op;
        if (cx.st.comm == 1) { litTok(a.vals[0], cx); cx.tok(flip(op)); cx.tok(col); } else { cx.tok(col); cx.tok(op); litTok(a.vals[0], cx); }
        break;
      }
      case "IN": {
        cx.tok(col); cx.kw("IN");
        if (cx.st.param == 3) {
          List<Object> l = new ArrayList<>(Arrays.asList(a.vals));
          if (cx.sql) { cx.pos.add(l); cx.tok("?"); } else { String n = "p" + cx.pn++; cx.named.put(n, l); cx.tok("$" + n); }
        } else {
          cx.tok("["); for (int i = 0; i < a.vals.length; i++) { if (i > 0) cx.tok(","); litTok(a.vals[i], cx); } cx.tok("]");
        }
        break;
      }
      case "BETWEEN": {
        if (cx.sql) { cx.tok(col); cx.kw("BETWEEN"); litTok(a.vals[0], cx); cx.kw("AND"); litTok(a.vals[1], cx); }
        else { cx.tok("("); cx.tok(col); cx.tok(">="); litTok(a.vals[0], cx); cx.kw("AND"); cx.tok(col); cx.tok("<="); litTok(a.vals[1], cx); cx.tok(")"); }
        break;
      }
      case "ISNULL": cx.tok(col); cx.kw("IS"); cx.kw("NULL"); break;
      case "ISNOTNULL": cx.tok(col); cx.kw("IS"); cx.kw("NOT"); cx.kw("NULL"); break;
      default: { // PREFIX
        String p = (String) a.vals[0];
        if (cx.sql) { cx.tok(col); cx.kw("LIKE"); if (cx.st.param != 0 && cx.st.param != 3) litTok(p + "%", cx); else cx.tok(str(p + "%", cx)); }
        else { cx.tok(col); cx.kw("STARTS"); cx.kw("WITH"); litTok(p, cx); }
      }
    }
  }

  /** ctx: 0 top, 1 child of AND, 2 child of OR, 3 child of NOT */
  static void predTok(P p, int ctx, Ctx cx) {
    int pm = cx.st.parens;
    boolean compound = !(p instanceof Atom) && !(p instanceof Const);
    boolean paren;
    if (pm == 2) {
      paren = (p instanceof And && ctx == 3) || (p instanceof Or && (ctx == 1 || ctx == 3)) || (p instanceof Not && ctx == 3);
    } else {
      paren = (ctx != 0 && compound) || (pm == 1 && cx.r.nextInt(3) == 0 && !(p instanceof Const && !cx.sql)); // a parenthesised true/false in Cypher WHERE is #8994
    }
    if (paren) cx.tok("(");
    if (p instanceof Atom a) atomTok(a, cx);
    else if (p instanceof Const c) cx.kw(c.v ? "TRUE" : "FALSE");
    else if (p instanceof And a) { predTok(a.a, 1, cx); cx.kw("AND"); predTok(a.b, 1, cx); }
    else if (p instanceof Or a) { predTok(a.a, 2, cx); cx.kw("OR"); predTok(a.b, 2, cx); }
    else if (p instanceof Not a) { cx.kw("NOT"); predTok(a.a, 3, cx); }
    if (paren) cx.tok(")");
  }

  static String join(List<String> toks, Style st, Random r) {
    StringBuilder sb = new StringBuilder();
    boolean sql = true;
    for (int i = 0; i < toks.size(); i++) {
      String t = toks.get(i);
      boolean isKw = t.startsWith("\u0001");
      if (isKw) {
        t = t.substring(1);
        switch (st.kc) {
          case 1: t = t.toLowerCase(); break;
          case 2: { StringBuilder m = new StringBuilder(); for (char ch : t.toCharArray()) m.append(r.nextBoolean() ? Character.toLowerCase(ch) : ch); t = m.toString(); break; }
          default:
        }
      }
      if (i > 0) {
        String prev = toks.get(i - 1);
        int wsMode = st.ws;
        if (prev.equals("\u0001ORDER") || prev.equals("\u0001GROUP")) wsMode = 0; // lexer token ORDER_BY / GROUP_BY (separate finding)
        switch (wsMode) {
          case 1: { String[] w = {" ", "  ", "\t", "\n", "\r\n", " \n\t ", "\n\n"}; sb.append(w[r.nextInt(w.length)]); break; }
          case 2: sb.append(r.nextInt(3) == 0 ? " /* c */ " : (r.nextInt(2) == 0 ? "/**/" : " ")); break;
          case 3: sb.append(r.nextInt(3) == 0 ? " " + (sqlComment ? "-- c" : "// c") + "\n" : " "); break;
          case 4: sb.append(r.nextInt(4) == 0 ? " /* multi\nline */\n" : " "); break;
          case 5: {
            char a = prev.isEmpty() ? ' ' : prev.charAt(prev.length() - 1), b = t.isEmpty() ? ' ' : t.charAt(0);
            String pun = "()[],=<>!+-*/";
            boolean glue = (pun.indexOf(a) >= 0 || pun.indexOf(b) >= 0) && !(a == '<' && b == '-') && !(a == '-' && b == '-') && !(a == '-' && b == '>') && !(a == '>' && b == '=') && !(a == '=' && b == '-') ;
            sb.append(glue ? "" : " "); break;
          }
          default: sb.append(' ');
        }
      }
      sb.append(t);
    }
    return sb.toString();
  }

  static boolean sqlComment = true;

  // ---- queries
  static final class Q { String text; List<Object> pos = new ArrayList<>(); Map<String, Object> named = new LinkedHashMap<>(); String lang; String shape; }

  static Q build(P tree, boolean sql, int shape, Style st, int k, int skip, long seed) {
    Random r = new Random(seed);
    P t2 = st.rw != 0 ? rewrite(tree, new Random(st.rw)) : tree;
    Ctx cx = new Ctx(); cx.sql = sql; cx.st = st; cx.r = r;
    sqlComment = sql;
    List<String> head = new ArrayList<>(), tail = new ArrayList<>();
    Ctx ph = cx;
    String shapeName;
    List<String> all = new ArrayList<>();
    if (sql) {
      switch (shape) {
        case 0: shapeName = "S1 select id order by id"; all.addAll(List.of("\u0001SELECT", cx.ident("id"), "\u0001FROM", cx.ident("Person"), "\u0001WHERE")); break;
        case 1: shapeName = "S2 select * order by id"; all.addAll(List.of("\u0001SELECT", "\u0001FROM", cx.ident("Person"), "\u0001WHERE")); break;
        case 2: shapeName = "S3 count(*)"; all.addAll(List.of("\u0001SELECT", "\u0001COUNT", "(", "*", ")", "\u0001AS", "c", "\u0001FROM", cx.ident("Person"), "\u0001WHERE")); break;
        case 3: shapeName = "S4 subquery"; all.addAll(List.of("\u0001SELECT", cx.ident("id"), "\u0001FROM", "(", "\u0001SELECT", "\u0001FROM", cx.ident("Person"), "\u0001WHERE")); break;
        case 4: shapeName = "S5 limit"; all.addAll(List.of("\u0001SELECT", cx.ident("id"), "\u0001FROM", cx.ident("Person"), "\u0001WHERE")); break;
        case 5: shapeName = "S6 desc"; all.addAll(List.of("\u0001SELECT", cx.ident("id"), "\u0001FROM", cx.ident("Person"), "\u0001WHERE")); break;
        default: shapeName = "S7 distinct"; all.addAll(List.of("\u0001SELECT", "\u0001DISTINCT", cx.ident("id"), "\u0001FROM", cx.ident("Person"), "\u0001WHERE")); break;
      }
    } else {
      String n = st.bt == 1 ? "`n`" : "n";
      switch (shape) {
        case 0: shapeName = "C1 match where return"; all.addAll(List.of("\u0001MATCH", "(", n, ":", cx.ident("Person"), ")", "\u0001WHERE")); break;
        case 1: shapeName = "C2 with where"; all.addAll(List.of("\u0001MATCH", "(", n, ":", cx.ident("Person"), ")", "\u0001WITH", n, "\u0001WHERE")); break;
        case 2: shapeName = "C3 count(*)"; all.addAll(List.of("\u0001MATCH", "(", n, ":", cx.ident("Person"), ")", "\u0001WHERE")); break;
        case 3: shapeName = "C4 limit"; all.addAll(List.of("\u0001MATCH", "(", n, ":", cx.ident("Person"), ")", "\u0001WHERE")); break;
        case 4: shapeName = "C5 distinct"; all.addAll(List.of("\u0001MATCH", "(", n, ":", cx.ident("Person"), ")", "\u0001WHERE")); break;
        case 5: shapeName = "C6 desc"; all.addAll(List.of("\u0001MATCH", "(", n, ")", "\u0001WHERE", n, ":", cx.ident("Person"), "\u0001AND", "(")); break;
        default: shapeName = "C7 with id"; all.addAll(List.of("\u0001MATCH", "(", n, ":", cx.ident("Person"), ")", "\u0001WHERE")); break;
      }
    }
    cx.t = new ArrayList<>(all);
    predTok(t2, 0, cx);
    List<String> tk = cx.t;
    String idRef = sql ? cx.ident("id") : (st.bt == 1 ? "`n`." : "n.") + cx.ident("id");
    if (sql) {
      switch (shape) {
        case 0: case 1: tk.addAll(List.of("\u0001ORDER", "\u0001BY", cx.ident("id"))); break;
        case 2: break;
        case 3: tk.addAll(List.of(")", "\u0001ORDER", "\u0001BY", cx.ident("id"))); break;
        case 4: tk.addAll(List.of("\u0001ORDER", "\u0001BY", cx.ident("id"))); if (skip > 0) { tk.add("\u0001SKIP"); tk.add(String.valueOf(skip)); } tk.add("\u0001LIMIT"); tk.add(String.valueOf(k)); break;
        case 5: tk.addAll(List.of("\u0001ORDER", "\u0001BY", cx.ident("id"), "\u0001DESC")); break;
        default: tk.addAll(List.of("\u0001ORDER", "\u0001BY", cx.ident("id")));
      }
    } else {
      if (shape == 5) tk.add(")");
      switch (shape) {
        case 2: tk.addAll(List.of("\u0001RETURN", "\u0001COUNT", "(", "*", ")", "\u0001AS", "c")); break;
        case 3: tk.addAll(List.of("\u0001RETURN", idRef, "\u0001AS", "id", "\u0001ORDER", "\u0001BY", "id")); if (skip > 0) { tk.add("\u0001SKIP"); tk.add(String.valueOf(skip)); } tk.add("\u0001LIMIT"); tk.add(String.valueOf(k)); break;
        case 4: tk.addAll(List.of("\u0001RETURN", "\u0001DISTINCT", idRef, "\u0001AS", "id", "\u0001ORDER", "\u0001BY", "id")); break;
        case 5: tk.addAll(List.of("\u0001RETURN", idRef, "\u0001AS", "id", "\u0001ORDER", "\u0001BY", "id", "\u0001DESC")); break;
        case 6: tk.addAll(List.of("\u0001RETURN", idRef, "\u0001AS", "id", "\u0001ORDER", "\u0001BY", "id")); break;
        default: tk.addAll(List.of("\u0001RETURN", idRef, "\u0001AS", "id", "\u0001ORDER", "\u0001BY", "id"));
      }
    }
    Q q = new Q(); q.text = join(tk, st, r); q.pos = cx.pos; q.named = cx.named; q.lang = sql ? "sql" : "opencypher"; q.shape = shapeName;
    return q;
  }

  static String exec(Q q) {
    final String[] out = new String[1];
    Future<?> f = PFuzz.ex.submit(() -> {
      try {
        ResultSet rs;
        if (q.lang.equals("sql")) rs = !q.named.isEmpty() ? PFuzz.db.query("sql", q.text, q.named) : PFuzz.db.query("sql", q.text, q.pos.toArray());
        else rs = PFuzz.db.query("opencypher", q.text, q.named);
        List<String> rows = new ArrayList<>();
        try (rs) {
          while (rs.hasNext()) {
            Result row = rs.next();
            Object v = row.hasProperty("id") ? row.getProperty("id") : row.hasProperty("c") ? row.getProperty("c") : row.getPropertyNames().isEmpty() ? null : row.getProperty(row.getPropertyNames().iterator().next());
            rows.add(String.valueOf(v));
          }
        }
        out[0] = String.join(",", rows);
      } catch (Throwable t) { out[0] = "ERR " + t.getClass().getSimpleName() + ": " + PFuzz.abbreviate(String.valueOf(t.getMessage()), 160); }
    });
    try { f.get(10, TimeUnit.SECONDS); } catch (TimeoutException te) { System.out.println("HANG meta " + q.text); Runtime.getRuntime().halt(3); } catch (Exception e) { throw new RuntimeException(e); }
    return out[0];
  }

  /** normalise a result to an ordered list of ids as a string, applying the shape (count -> count, limit -> compare with prefix handled by caller). */
  static String norm(String res, int shape) { return res; }

  static List<String> ids(String r) { if (r.isEmpty() || r.startsWith("ERR")) return List.of(); return Arrays.asList(r.split(",")); }

  static int diffCount; static final Map<String, Integer> seenKeys = new HashMap<>();

  /** the same predicate tree in SQL and in openCypher (non-null columns only), with and without tree rewrites; the id lists must agree. */
  static void runX(String[] a) throws Exception {
    long from = Long.parseLong(a[3]), to = Long.parseLong(a[4]); long rng = Long.parseLong(a[5]); PFuzz.tag = a[6];
    PFuzz.log = new PrintStream(new FileOutputStream("/out/" + PFuzz.tag + ".log", true), true);
    int n = 0, bad = 0, errs = 0;
    for (long t = from; t < to; t++) {
      Random r = new Random(rng * 7919 + t);
      P tree = gen(r, 1 + r.nextInt(3), true);
      Style canon = new Style();
      for (int v = 0; v < 3; v++) {
        Style st = new Style(); if (v > 0) st.rw = 1 + r.nextInt(1_000_000); if (v == 2) { st.parens = 2; st.comm = 1; }
        Q qs = build(tree, true, 0, st, 0, 0, t), qc = build(tree, false, 0, st, 0, 0, t);
        String rs = exec(qs), rc = exec(qc); n++;
        if (rs.startsWith("ERR") || rc.startsWith("ERR")) { errs++; if (errs <= 5) { String l = "XERR t=" + t + "\n  sql: " + qs.text + " -> " + PFuzz.abbreviate(rs, 150) + "\n  cypher: " + qc.text + " -> " + PFuzz.abbreviate(rc, 150); System.out.println(l); PFuzz.log.println(l); } continue; }
        if (!rs.equals(rc)) { bad++; if (bad <= 8) { String l = "XDIFF t=" + t + " style=" + st.describe() + "\n  sql: " + qs.text + "\n    -> " + PFuzz.abbreviate(rs, 200) + "\n  cypher: " + qc.text + "\n    -> " + PFuzz.abbreviate(rc, 200); System.out.println(l); PFuzz.log.println(l); } }
      }
    }
    String line = "METAX pairs=" + n + " DIFF=" + bad + " ERR=" + errs; System.out.println(line); PFuzz.log.println(line);
  }

  public static void run(String[] a) throws Exception {
    if (a[2].equals("xlang")) { runX(a); return; }
    String lg = a[2]; long from = Long.parseLong(a[3]), to = Long.parseLong(a[4]); long rng = Long.parseLong(a[5]); PFuzz.tag = a[6];
    boolean nonNullOnly = a.length > 7 && a[7].equals("nonnull");
    PFuzz.log = new PrintStream(new FileOutputStream("/out/" + PFuzz.tag + ".log", true), true);
    PrintStream lg2 = PFuzz.log;
    int nTrees = 0, nVariants = 0, nErrBoth = 0, nDiff = 0, nErrDiff = 0, nCanonErr = 0;
    boolean sql = lg.equals("sql");
    for (long tcase = from; tcase < to; tcase++) {
      Random r = new Random(rng * 7919 + tcase);
      P tree = gen(r, 1 + r.nextInt(3), nonNullOnly);
      Style canon = new Style();
      // canonical result (S1 / C1)
      Q c0 = build(tree, sql, 0, canon, 0, 0, tcase);
      String base = exec(c0);
      nTrees++;
      if (base.startsWith("ERR")) { nCanonErr++; lg2.println("CANONERR t=" + tcase + " " + PFuzz.abbreviate(c0.text, 300) + " -> " + base); continue; }
      List<String> baseIds = ids(base);
      int nv = 10;
      for (int v = 0; v < nv; v++) {
        Style st = randomStyle(r, sql);
        int shape = r.nextInt(sql ? 7 : 7);
        int k = 1 + r.nextInt(8), skip = r.nextInt(3) == 0 ? 1 + r.nextInt(5) : 0;
        Q q;
        try { q = build(tree, sql, shape, st, k, skip, tcase * 100 + v); } catch (Throwable t) { lg2.println("HARNESS build failed " + t); continue; }
        String res = exec(q);
        nVariants++;
        // expected
        String exp;
        boolean desc = q.shape.contains("desc"), cnt = q.shape.contains("count"), lim = q.shape.contains("limit");
        if (cnt) exp = String.valueOf(baseIds.size());
        else if (desc) { List<String> l = new ArrayList<>(baseIds); Collections.reverse(l); exp = String.join(",", l); }
        else if (lim) { exp = String.join(",", baseIds.subList(Math.min(skip, baseIds.size()), Math.min(baseIds.size(), skip + k))); }
        else exp = base;
        if (res.startsWith("ERR")) { nErrBoth++; nErrDiff++; report("ERRDIFF", tcase, tree, sql, st, shape, k, skip, c0, q, base, res, exp, rng); continue; }
        if (!res.equals(exp)) { nDiff++; report("DIFF", tcase, tree, sql, st, shape, k, skip, c0, q, base, res, exp, rng); }
      }
    }
    String line = "META " + lg + " trees=" + nTrees + " variants=" + nVariants + " canonErr=" + nCanonErr + " DIFF=" + nDiff + " ERRDIFF=" + nErrDiff;
    System.out.println(line); lg2.println(line);
  }

  static void report(String kind, long tcase, P tree, boolean sql, Style st, int shape, int k, int skip, Q c0, Q q, String base, String res, String exp, long rng) {
    // attribute: greedily zero knobs while the failure persists
    Style m = st.copy();
    for (String kn : Style.KNOBS) {
      if (m.get(kn) == 0) continue;
      Style t = m.copy(); t.zero(kn);
      Q q2 = build(tree, sql, shape, t, k, skip, tcase * 100 + 0);
      String r2 = exec(q2);
      if (shapeFails(kind, r2, base, q2, k, skip)) m = t;
    }
    Q qm = build(tree, sql, shape, m, k, skip, tcase * 100 + 0);
    String rm = exec(qm);
    String key = kind + "|" + sql + "|" + qm.shape + "|" + m.describe().replaceAll("rw=\\d+", "rw=*");
    int n = seenKeys.merge(key, 1, Integer::sum);
    if (n > 3) return;
    StringBuilder sb = new StringBuilder();
    sb.append(kind).append(" t=").append(tcase).append(" lang=").append(q.lang).append(" shape=").append(q.shape).append('\n');
    sb.append("  canonical : ").append(PFuzz.abbreviate(c0.text, 400)).append("\n    -> ").append(PFuzz.abbreviate(base, 200)).append('\n');
    sb.append("  variant   : ").append(PFuzz.abbreviate(q.text, 600)).append(" pos=").append(q.pos).append(" named=").append(q.named).append("\n    -> ").append(PFuzz.abbreviate(res, 200)).append("\n    expected ").append(PFuzz.abbreviate(exp, 200)).append('\n');
    sb.append("  style     : ").append(st.describe()).append('\n');
    sb.append("  minimal   : ").append(m.describe()).append(" -> ").append(PFuzz.abbreviate(qm.text, 600)).append(" pos=").append(qm.pos).append(" named=").append(qm.named).append("\n    -> ").append(PFuzz.abbreviate(rm, 200)).append('\n');
    PFuzz.log.println(sb); PFuzz.log.flush();
    System.out.println(sb);
  }

  static boolean shapeFails(String kind, String res, String base, Q q, int k, int skip) {
    List<String> b = ids(base);
    String exp;
    boolean desc = q.shape.contains("desc"), cnt = q.shape.contains("count"), lim = q.shape.contains("limit");
    if (cnt) exp = String.valueOf(b.size());
    else if (desc) { List<String> l = new ArrayList<>(b); Collections.reverse(l); exp = String.join(",", l); }
    else if (lim) exp = String.join(",", b.subList(Math.min(skip, b.size()), Math.min(b.size(), skip + k)));
    else exp = base;
    if (kind.equals("ERRDIFF")) return res.startsWith("ERR");
    return !res.startsWith("ERR") && !res.equals(exp) || res.startsWith("ERR");
  }
}

/** Parameter binding: ?, :name and $name bound to a value against the same value inlined as a literal, and round trips. */
class Params {
  static String repeat(String s, int n) { return PFuzz.repeat(s, n); }

  static Object[] strings() {
    return new Object[] {"", " ", "a", "it's", "\"", "a\\b", "\\", "\\'", "\\n", "line1\nline2", "tab\there", "cr\rlf", "%", "_", "日本語", "😀", "é", "é", "\u0000", "a\u0000b", "​", " ", " lead", "trail ",
        repeat("x", 20_000), "SELECT 1", "'; DROP TYPE Strs; --", "${x}", ":p", "?", "$1", "{p}", "/* c */", "-- c", "//", "*", ".", "[0]", "@rid", "#1:1", "NaN", "null", "true", "123", "0x1F", "1e3", "\uD83D", "￿", " ", "'''", "\"\"", "`", "a'b'c", "\\\\", "\\u0041", "%s", "{}", "[]", "{\"a\":1}"};
  }

  static String sqlLit(String s) { return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"; }
  static String cyLit(String s) { return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"; }

  static String show(Object o) {
    if (o == null) return "null";
    String s = o instanceof String x ? (x.length() > 40 ? x.substring(0, 20) + "...[" + x.length() + "]" : x) : String.valueOf(o);
    StringBuilder sb = new StringBuilder();
    for (char c : s.toCharArray()) { if (c < 32 || c > 126) sb.append(String.format("\\u%04x", (int) c)); else sb.append(c); }
    return o.getClass().getSimpleName() + ":" + sb;
  }

  static List<Object> rows(Database db, String lang, String q, Object posOrMap) {
    final Object[] res = new Object[1];
    Future<?> f = PFuzz.ex.submit(() -> {
      try {
        ResultSet rs;
        if (posOrMap instanceof Map<?, ?> m) rs = db.query(lang, q, (Map<String, Object>) m);
        else rs = db.query(lang, q, (Object[]) posOrMap);
        List<Object> out = new ArrayList<>();
        try (rs) { while (rs.hasNext()) { Result r = rs.next(); out.add(r.hasProperty("v") ? r.getProperty("v") : r.getProperty("id")); } }
        res[0] = out;
      } catch (Throwable t) { res[0] = "ERR " + t.getClass().getSimpleName() + ": " + PFuzz.abbreviate(String.valueOf(t.getMessage()), 120); }
    });
    try { f.get(10, TimeUnit.SECONDS); } catch (TimeoutException te) { System.out.println("HANG params " + PFuzz.abbreviate(q, 200)); Runtime.getRuntime().halt(3); } catch (Exception e) { throw new RuntimeException(e); }
    return res[0] instanceof String s ? List.of(s) : (List<Object>) res[0];
  }

  static int bad = 0, total = 0;
  static void check(String ctx, Object val, String lang, String q, Object args, Object expect, Database db) {
    List<Object> got = rows(db, lang, q, args);
    total++;
    boolean ok = got.size() == 1 && !(got.get(0) instanceof String s && s.startsWith("ERR") && !(expect instanceof String e && e.startsWith("ERR"))) && deepEq(got.get(0), expect);
    if (!ok) { bad++; String line = "MISMATCH " + ctx + " value=" + show(val) + "\n    query: " + PFuzz.abbreviate(q, 200) + "\n    got " + PFuzz.abbreviate(got.toString(), 200) + " expected " + PFuzz.abbreviate(String.valueOf(expect), 120); System.out.println(line); PFuzz.log.println(line); }
  }

  static boolean deepEq(Object a, Object b) {
    if (a == null || b == null) return a == b;
    if (a instanceof Number x && b instanceof Number y) return x.getClass() == y.getClass() ? x.equals(y) : new java.math.BigDecimal(x.toString()).compareTo(new java.math.BigDecimal(y.toString())) == 0;
    return Objects.equals(a, b);
  }

  static void run(String[] a) throws Exception {
    String lg = a[2]; PFuzz.tag = a[3];
    PFuzz.log = new PrintStream(new FileOutputStream("/out/" + PFuzz.tag + ".log", true), true);
    Database db = PFuzz.db; boolean sql = lg.equals("sql"); String lang = sql ? "sql" : "opencypher";
    Object[] ss = strings();
    // data: vertex types without and with an index on s
    db.command("sql", "CREATE VERTEX TYPE Strs").close(); db.command("sql", "CREATE PROPERTY Strs.s STRING").close(); db.command("sql", "CREATE PROPERTY Strs.id INTEGER").close();
    db.command("sql", "CREATE VERTEX TYPE StrsIx").close(); db.command("sql", "CREATE PROPERTY StrsIx.s STRING").close(); db.command("sql", "CREATE PROPERTY StrsIx.id INTEGER").close();
    db.command("sql", "CREATE INDEX ON StrsIx (s) NOTUNIQUE").close();
    db.command("sql", "CREATE VERTEX TYPE StrsHx").close(); db.command("sql", "CREATE PROPERTY StrsHx.s STRING").close(); db.command("sql", "CREATE PROPERTY StrsHx.id INTEGER").close();
    db.command("sql", "CREATE INDEX ON StrsHx (s) NOTUNIQUE_HASH").close();
    db.transaction(() -> {
      for (int i = 0; i < ss.length; i++)
        for (String t : new String[] {"Strs", "StrsIx", "StrsHx"}) { MutableVertex v = db.newVertex(t); v.set("id", i); v.set("s", (String) ss[i]); v.save(); }
    });
    PFuzz.log.println("== params " + lg + " strings=" + ss.length);
    for (int i = 0; i < ss.length; i++) {
      String s = (String) ss[i];
      List<Object> exp = List.of(i);
      for (String t : new String[] {"Strs", "StrsIx", "StrsHx"}) {
        if (sql) {
          check(t + " ?", s, lang, "SELECT id FROM " + t + " WHERE s = ?", new Object[] {s}, i, db);
          check(t + " :p", s, lang, "SELECT id FROM " + t + " WHERE s = :p", Map.of("p", s), i, db);
          check(t + " $p", s, lang, "SELECT id FROM " + t + " WHERE s = $p", Map.of("p", s), i, db);
          check(t + " IN [?]", s, lang, "SELECT id FROM " + t + " WHERE s IN [?]", new Object[] {s}, i, db);
          check(t + " IN ?", s, lang, "SELECT id FROM " + t + " WHERE s IN ?", new Object[] {List.of(s)}, i, db);
          check(t + " IN :p", s, lang, "SELECT id FROM " + t + " WHERE s IN :p", Map.of("p", List.of(s)), i, db);
          check(t + " literal", s, lang, "SELECT id FROM " + t + " WHERE s = " + sqlLit(s), new Object[0], i, db);
          check(t + " ? = s", s, lang, "SELECT id FROM " + t + " WHERE ? = s", new Object[] {s}, i, db);
          check(t + " ?.length", s, lang, "SELECT id FROM " + t + " WHERE s.length() = ? AND s = ?", new Object[] {s.length(), s}, i, db);
        } else {
          check(t + " $p", s, lang, "MATCH (n:" + t + ") WHERE n.s = $p RETURN n.id AS id", Map.of("p", s), i, db);
          check(t + " {s: $p}", s, lang, "MATCH (n:" + t + " {s: $p}) RETURN n.id AS id", Map.of("p", s), i, db);
          check(t + " IN [$p]", s, lang, "MATCH (n:" + t + ") WHERE n.s IN [$p] RETURN n.id AS id", Map.of("p", s), i, db);
          check(t + " IN $p", s, lang, "MATCH (n:" + t + ") WHERE n.s IN $p RETURN n.id AS id", Map.of("p", List.of(s)), i, db);
          check(t + " literal", s, lang, "MATCH (n:" + t + ") WHERE n.s = " + cyLit(s) + " RETURN n.id AS id", Map.of(), i, db);
          check(t + " literal map", s, lang, "MATCH (n:" + t + " {s: " + cyLit(s) + "}) RETURN n.id AS id", Map.of(), i, db);
          check(t + " $p = n.s", s, lang, "MATCH (n:" + t + ") WHERE $p = n.s RETURN n.id AS id", Map.of("p", s), i, db);
        }
      }
      // round trip
      if (sql) { check("rt ?", s, lang, "SELECT ? AS v", new Object[] {s}, s, db); check("rt :p", s, lang, "SELECT :p AS v", Map.of("p", s), s, db); check("rt literal", s, lang, "SELECT " + sqlLit(s) + " AS v", new Object[0], s, db); check("rt [?]", s, lang, "SELECT [?] AS v", new Object[] {s}, List.of(s), db); }
      else { check("rt $p", s, lang, "RETURN $p AS v", Map.of("p", s), s, db); check("rt literal", s, lang, "RETURN " + cyLit(s) + " AS v", Map.of(), s, db); check("rt [$p]", s, lang, "RETURN [$p] AS v", Map.of("p", s), List.of(s), db); check("rt {a: $p}", s, lang, "RETURN {a: $p} AS v", Map.of("p", s), Map.of("a", s), db); }
    }
    // non-string values: round trip through the parameter
    Object[] vals = {0, 1, -1, Integer.MAX_VALUE, Integer.MIN_VALUE, 0L, Long.MAX_VALUE, Long.MIN_VALUE, (short) 5, (byte) 5, 1.5f, 1.5, 0.0, -0.0, Double.MAX_VALUE, Double.MIN_VALUE, Float.MAX_VALUE, new java.math.BigDecimal("1.10"), new java.math.BigDecimal("123456789012345678901234567890.123"),
        new java.math.BigInteger("12345678901234567890"), true, false, "x", new ArrayList<>(), List.of(1, 2, 3), Arrays.asList(1, null, "a"), List.of(List.of(1), List.of()), new HashMap<>(), Map.of("a", 1), Map.of("a", Map.of("b", List.of(1, 2))), new HashMap<>(Collections.singletonMap("k", null)),
        java.time.LocalDate.of(2020, 2, 29), java.time.LocalDateTime.of(2020, 2, 29, 12, 34, 56, 123456789), new java.util.Date(0L), new byte[] {1, 2, 3}, new int[] {1, 2}, new String[] {"a", "b"}, UUID.fromString("123e4567-e89b-12d3-a456-426614174000"), new Object[] {1, "a"}, Double.NaN, Double.POSITIVE_INFINITY, new LinkedHashSet<>(List.of(1, 2))};
    for (Object v : vals) {
      Object expect = v;
      if (v instanceof int[] ia) { List<Object> l = new ArrayList<>(); for (int x : ia) l.add(x); expect = l; }
      else if (v instanceof String[] sa) expect = Arrays.asList(sa);
      else if (v instanceof Object[] oa) expect = Arrays.asList(oa);
      else if (v instanceof Set<?> st) expect = new ArrayList<>(st);
      if (v instanceof byte[] ba) { // compare with Arrays.equals
        List<Object> got = rows(db, lang, sql ? "SELECT ? AS v" : "RETURN $p AS v", sql ? new Object[] {v} : Map.of("p", v));
        total++; if (!(got.size() == 1 && got.get(0) instanceof byte[] gb && Arrays.equals(gb, ba))) { bad++; System.out.println("MISMATCH rt value=byte[] got " + got); }
        continue;
      }
      if (sql) { check("rt ?", v, lang, "SELECT ? AS v", new Object[] {v}, expect, db); check("rt :p", v, lang, "SELECT :p AS v", Map.of("p", v), expect, db); }
      else check("rt $p", v, lang, "RETURN $p AS v", Map.of("p", v), expect, db);
    }
    // null parameter
    if (sql) { check("null ?", null, lang, "SELECT ? AS v", new Object[] {null}, null, db); Map<String, Object> m = new HashMap<>(); m.put("p", null); check("null :p", null, lang, "SELECT :p AS v", m, null, db); }
    else { Map<String, Object> m = new HashMap<>(); m.put("p", null); check("null $p", null, lang, "RETURN $p AS v", m, null, db); }
    String line = "PARAMS " + lg + " checks=" + total + " mismatches=" + bad;
    System.out.println(line); PFuzz.log.println(line);
  }
}

/** Parameter positions: the same statement with ?, :pN (SQL) or $pN (Cypher) in place of each literal, against the literal inlined. */
class Pos {
  static final String[][] SQLT = {
      // template with ? placeholders, types of the placeholders (I int, D double, S string, B bool, L list-of-int, LS list-of-string)
      {"SELECT id FROM Person WHERE age > ? ORDER BY id", "I"},
      {"SELECT id FROM Person WHERE age >= ? AND age <= ? ORDER BY id", "II"},
      {"SELECT id FROM Person WHERE age BETWEEN ? AND ? ORDER BY id", "II"},
      {"SELECT id FROM Person WHERE name LIKE ? ORDER BY id", "S"},
      {"SELECT id FROM Person WHERE name = ? ORDER BY id", "S"},
      {"SELECT id FROM Person WHERE city = ? AND age < ? ORDER BY id", "SI"},
      {"SELECT id FROM Person WHERE id IN [?, ?] ORDER BY id", "II"},
      {"SELECT id FROM Person WHERE id IN ? ORDER BY id", "L"},
      {"SELECT id FROM Person WHERE name IN ? ORDER BY id", "LS"},
      {"SELECT id FROM Person WHERE tags CONTAINS ? ORDER BY id", "S"},
      {"SELECT id FROM Person WHERE age = ? OR age = ? ORDER BY id", "II"},
      {"SELECT id FROM Person ORDER BY id LIMIT ?", "I"},
      {"SELECT id FROM Person ORDER BY id SKIP ? LIMIT ?", "II"},
      {"SELECT id FROM Person ORDER BY id LIMIT ? SKIP ?", "II"},
      {"SELECT id FROM Person WHERE (age + ?) > 40 ORDER BY id", "I"},
      {"SELECT id FROM Person WHERE name.length() = ? ORDER BY id", "I"},
      {"SELECT id FROM Person WHERE score >= ? ORDER BY id", "D"},
      {"SELECT id FROM Person WHERE active = ? ORDER BY id", "B"},
      {"SELECT id FROM Person WHERE id = ? OR name = ? ORDER BY id", "IS"},
      {"SELECT ? + id AS id FROM Person WHERE id < 5 ORDER BY id", "I"},
      {"SELECT id FROM Person WHERE age > ? AND city IN ? ORDER BY id", "ILS"},
      {"SELECT id FROM Person WHERE NOT (age < ?) ORDER BY id", "I"},
      {"SELECT count(*) AS id FROM Person WHERE age > ?", "I"},
      {"SELECT id FROM Person WHERE id > ? ORDER BY id LIMIT ?", "II"},
      {"SELECT id FROM Person WHERE city = ? ORDER BY age DESC, id LIMIT ?", "SI"},
      {"SELECT id FROM Person WHERE age IN [?, ?, ?] ORDER BY id", "III"},
  };
  static final String[][] CYT = {
      {"MATCH (n:Person) WHERE n.age > ? RETURN n.id AS id ORDER BY id", "I"},
      {"MATCH (n:Person) WHERE n.age >= ? AND n.age <= ? RETURN n.id AS id ORDER BY id", "II"},
      {"MATCH (n:Person) WHERE n.name STARTS WITH ? RETURN n.id AS id ORDER BY id", "S"},
      {"MATCH (n:Person) WHERE n.name CONTAINS ? RETURN n.id AS id ORDER BY id", "S"},
      {"MATCH (n:Person {name: ?}) RETURN n.id AS id ORDER BY id", "S"},
      {"MATCH (n:Person) WHERE n.city = ? AND n.age < ? RETURN n.id AS id ORDER BY id", "SI"},
      {"MATCH (n:Person) WHERE n.id IN [?, ?] RETURN n.id AS id ORDER BY id", "II"},
      {"MATCH (n:Person) WHERE n.id IN ? RETURN n.id AS id ORDER BY id", "L"},
      {"MATCH (n:Person) WHERE n.name IN ? RETURN n.id AS id ORDER BY id", "LS"},
      {"MATCH (n:Person) WHERE ? IN n.tags RETURN n.id AS id ORDER BY id", "S"},
      {"MATCH (n:Person) RETURN n.id AS id ORDER BY id LIMIT ?", "I"},
      {"MATCH (n:Person) RETURN n.id AS id ORDER BY id SKIP ? LIMIT ?", "II"},
      {"MATCH (n:Person) WHERE n.age + ? > 40 RETURN n.id AS id ORDER BY id", "I"},
      {"MATCH (n:Person) WHERE size(n.name) = ? RETURN n.id AS id ORDER BY id", "I"},
      {"MATCH (n:Person) WHERE n.score >= ? RETURN n.id AS id ORDER BY id", "D"},
      {"MATCH (n:Person) WHERE n.active = ? RETURN n.id AS id ORDER BY id", "B"},
      {"MATCH (n:Person) WHERE n.id = ? OR n.name = ? RETURN n.id AS id ORDER BY id", "IS"},
      {"MATCH (n:Person) WHERE n.id < 5 RETURN n.id + ? AS id ORDER BY id", "I"},
      {"MATCH (n:Person) WHERE n.age > ? RETURN count(*) AS id", "I"},
      {"MATCH (n:Person) WHERE n.age IN [?, ?, ?] RETURN n.id AS id ORDER BY id", "III"},
      {"MATCH (n:Person) WHERE n.id > ? RETURN n.id AS id ORDER BY id LIMIT ?", "II"},
      {"UNWIND ? AS x MATCH (n:Person {id: x}) RETURN n.id AS id ORDER BY id", "L"},
      {"MATCH (n:Person) WHERE n.id = ? RETURN n.name AS id", "I"},
      {"MATCH (n:Person)-[:Knows]->(m) WHERE n.id = ? RETURN m.id AS id ORDER BY id", "I"},
      {"MATCH (n:Person)-[r:Knows]->(m) WHERE r.since > ? RETURN count(*) AS id", "I"},
  };

  static Object val(char t, Random r) {
    switch (t) {
      case 'I': return new Object[] {-1, 0, 3, 17, 39, 40, 99, 100, 5}[r.nextInt(9)];
      case 'D': return new Object[] {0.5, 3.0, 17.5, 150.0, -1.5}[r.nextInt(5)];
      case 'S': return new Object[] {"n1", "n1%", "%1", "", "x", "Rome", "a", "n17", "c"}[r.nextInt(9)];
      case 'B': return r.nextBoolean();
      default: return null;
    }
  }

  static String lit(Object v) {
    if (v == null) return "null";
    if (v instanceof String s) return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'";
    if (v instanceof List<?> l) { StringBuilder sb = new StringBuilder("["); for (int i = 0; i < l.size(); i++) { if (i > 0) sb.append(", "); sb.append(lit(l.get(i))); } return sb.append("]").toString(); }
    return String.valueOf(v);
  }

  static void run(String[] a) throws Exception {
    String lg = a[2]; long n = Long.parseLong(a[3]); long rng = Long.parseLong(a[4]); PFuzz.tag = a[5];
    boolean sql = lg.equals("sql");
    PFuzz.log = new PrintStream(new FileOutputStream("/out/" + PFuzz.tag + ".log", true), true);
    String[][] T = sql ? SQLT : CYT;
    int total = 0, bad = 0; Map<String, Integer> seen = new HashMap<>();
    for (long i = 0; i < n; i++) {
      Random r = new Random(rng * 31 + i);
      String[] t = T[(int) (i % T.length)];
      List<Object> vals = new ArrayList<>();
      for (char c : t[1].toCharArray()) {
        if (c == 'L') { List<Object> l = new ArrayList<>(); int k = r.nextInt(4); for (int j = 0; j < k; j++) l.add(val('I', r)); vals.add(l); }
        else if (c == 'T') { List<Object> l = new ArrayList<>(); int k = r.nextInt(4); for (int j = 0; j < k; j++) l.add(val('S', r)); vals.add(l); }
        else vals.add(val(c, r));
      }
      // "LS" means a list of strings: re-type
      if (t[1].equals("LS") || t[1].equals("ILS")) { int idx = t[1].length() - 1 - (t[1].equals("ILS") ? 0 : 0); List<Object> l = new ArrayList<>(); int k = r.nextInt(4); for (int j = 0; j < k; j++) l.add(val('S', r)); vals.set(vals.size() - 1, l); if (t[1].equals("LS")) { } }
      // the template characters for list types: 'L' was already filled with ints for plain L; "LS" handled above
      String text = t[0];
      StringBuilder inl = new StringBuilder(), pos = new StringBuilder(), named = new StringBuilder();
      Map<String, Object> nm = new LinkedHashMap<>();
      int pi = 0;
      for (int k = 0; k < text.length(); k++) {
        char c = text.charAt(k);
        if (c == '?') {
          Object v = vals.get(pi);
          inl.append(lit(v));
          pos.append('?');
          named.append(sql ? ":p" : "$p").append(pi); nm.put("p" + pi, v);
          pi++;
        } else { inl.append(c); pos.append(c); named.append(c); }
      }
      Meta.Q q0 = new Meta.Q(); q0.lang = sql ? "sql" : "opencypher"; q0.text = inl.toString();
      String r0 = Meta.exec(q0);
      List<Meta.Q> others = new ArrayList<>();
      Meta.Q q1 = new Meta.Q(); q1.lang = q0.lang; q1.text = named.toString(); q1.named = nm; others.add(q1);
      if (sql) { Meta.Q q2 = new Meta.Q(); q2.lang = "sql"; q2.text = pos.toString(); q2.pos = new ArrayList<>(vals); others.add(q2); }
      for (Meta.Q q : others) {
        String rr = Meta.exec(q); total++;
        if (!rr.equals(r0)) {
          bad++;
          String key = t[0] + "|" + (q.named.isEmpty() ? "pos" : "named");
          if (seen.merge(key, 1, Integer::sum) <= 3) {
            String l = "POSDIFF " + key + " values=" + vals + "\n  literal: " + q0.text + "\n    -> " + PFuzz.abbreviate(r0, 160) + "\n  param  : " + q.text + "\n    -> " + PFuzz.abbreviate(rr, 160);
            System.out.println(l); PFuzz.log.println(l);
          }
        }
      }
    }
    String line = "POS " + lg + " checks=" + total + " diffs=" + bad; System.out.println(line); PFuzz.log.println(line);
  }
}

/** Keywords as names: every lexer keyword used as a property name (quoted with backticks, and unquoted), as a type name and as a map key; the value read back must be the value stored. */
class Kw {
  static void run(String[] a) throws Exception {
    String lg = a[2]; PFuzz.tag = a[3];
    boolean sql = lg.equals("sql");
    PFuzz.log = new PrintStream(new FileOutputStream("/out/" + PFuzz.tag + ".log", true), true);
    List<String> kws = new ArrayList<>();
    try (BufferedReader br = new BufferedReader(new FileReader("/seeds/kw-" + lg + ".txt"))) { String l; while ((l = br.readLine()) != null) if (!l.isBlank()) kws.add(l.trim()); }
    Database db = PFuzz.db;
    PFuzz.cmd("CREATE VERTEX TYPE KW");
    int n = kws.size();
    // one record per keyword: property <kw> = 1000 + index; plus id
    db.transaction(() -> { for (int i = 0; i < n; i++) { MutableVertex v = db.newVertex("KW"); v.set("id", i); v.set(kws.get(i), 1000 + i); v.set("pad", 1); v.save(); } });
    int checks = 0, bad = 0, unq = 0, unqErr = 0;
    Map<String, Integer> seen = new HashMap<>();
    for (int i = 0; i < n; i++) {
      String k = kws.get(i); int want = 1000 + i;
      List<String[]> qs = new ArrayList<>(); // {label, query, expected single value}
      if (sql) {
        qs.add(new String[] {"quoted select", "SELECT `" + k + "` AS v FROM KW WHERE id = " + i, String.valueOf(want)});
        qs.add(new String[] {"quoted where", "SELECT id AS v FROM KW WHERE `" + k + "` = " + want, String.valueOf(i)});
        qs.add(new String[] {"quoted order", "SELECT id AS v FROM KW WHERE `" + k + "` IS NOT NULL ORDER BY `" + k + "`", String.valueOf(i)});
        qs.add(new String[] {"unquoted select", "SELECT " + k + " AS v FROM KW WHERE id = " + i, String.valueOf(want)});
        qs.add(new String[] {"unquoted where", "SELECT id AS v FROM KW WHERE " + k + " = " + want, String.valueOf(i)});
        qs.add(new String[] {"unquoted alias", "SELECT pad AS " + k + " FROM KW WHERE id = " + i, "1"});
        qs.add(new String[] {"quoted alias", "SELECT pad AS `" + k + "` FROM KW WHERE id = " + i, "1"});
        qs.add(new String[] {"map key", "SELECT {\"" + k + "\": 7}.`" + k + "` AS v", "7"});
        qs.add(new String[] {"unquoted map key", "SELECT {" + k + ": 7}.`" + k + "` AS v", "7"});
      } else {
        qs.add(new String[] {"quoted prop", "MATCH (n:KW {id: " + i + "}) RETURN n.`" + k + "` AS v", String.valueOf(want)});
        qs.add(new String[] {"unquoted prop", "MATCH (n:KW {id: " + i + "}) RETURN n." + k + " AS v", String.valueOf(want)});
        qs.add(new String[] {"quoted where", "MATCH (n:KW) WHERE n.`" + k + "` = " + want + " RETURN n.id AS v", String.valueOf(i)});
        qs.add(new String[] {"unquoted where", "MATCH (n:KW) WHERE n." + k + " = " + want + " RETURN n.id AS v", String.valueOf(i)});
        qs.add(new String[] {"map key", "RETURN {" + k + ": 7}." + k + " AS v", "7"});
        qs.add(new String[] {"quoted map key", "RETURN {`" + k + "`: 7}.`" + k + "` AS v", "7"});
        qs.add(new String[] {"variable", "MATCH (`" + k + "`:KW {id: " + i + "}) RETURN `" + k + "`.id AS v", String.valueOf(i)});
        qs.add(new String[] {"alias", "MATCH (n:KW {id: " + i + "}) RETURN n.pad AS `" + k + "`", "1"});
        qs.add(new String[] {"unquoted alias", "MATCH (n:KW {id: " + i + "}) RETURN n.pad AS " + k, "1"});
        qs.add(new String[] {"param name", "RETURN $" + k + " AS v", "5"});
      }
      for (String[] q : qs) {
        Meta.Q mq = new Meta.Q(); mq.lang = sql ? "sql" : "opencypher"; mq.text = q[1];
        if (q[0].equals("param name")) mq.named = new LinkedHashMap<>(Map.of(k, 5));
        String res = exec(mq, q[0].contains("alias") ? q[2] : null);
        checks++;
        boolean unquoted = q[0].startsWith("unquoted") || q[0].equals("param name");
        if (res.startsWith("ERR")) { if (unquoted) unqErr++; else { bad++; log(seen, q[0] + " ERR", k, q[1], res, q[2]); } continue; }
        if (unquoted) unq++;
        if (!res.equals(q[2])) { bad++; log(seen, q[0] + " WRONG", k, q[1], res, q[2]); }
      }
    }
    String line = "KW " + lg + " keywords=" + n + " checks=" + checks + " problems=" + bad + " (unquoted forms that parsed=" + unq + ", refused=" + unqErr + ")"; System.out.println(line); PFuzz.log.println(line);
  }

  static void log(Map<String, Integer> seen, String kind, String k, String q, String res, String exp) {
    if (seen.merge(kind, 1, Integer::sum) > 6) return;
    String l = "KWDIFF " + kind + " keyword=" + k + "\n  query: " + q + "\n  got: " + PFuzz.abbreviate(res, 200) + "  expected: " + exp;
    System.out.println(l); PFuzz.log.println(l);
  }

  /** run and return the first column of the first row (or the alias column) as a string; ERR on exception. */
  static String exec(Meta.Q q, String aliasExpected) {
    final String[] out = new String[1];
    Future<?> f = PFuzz.ex.submit(() -> {
      try (ResultSet rs = PFuzz.db.query(q.lang, q.text, q.named)) {
        List<String> rows = new ArrayList<>();
        while (rs.hasNext()) { Result r = rs.next(); Set<String> names = r.getPropertyNames(); Object v = r.hasProperty("v") ? r.getProperty("v") : (names.isEmpty() ? null : r.getProperty(names.iterator().next())); rows.add(String.valueOf(v)); }
        out[0] = rows.size() == 1 ? rows.get(0) : "ROWS" + rows.size() + rows;
      } catch (Throwable t) { out[0] = "ERR " + t.getClass().getSimpleName() + ": " + PFuzz.abbreviate(String.valueOf(t.getMessage()), 100); }
    });
    try { f.get(10, TimeUnit.SECONDS); } catch (TimeoutException te) { System.out.println("HANG kw " + q.text); Runtime.getRuntime().halt(3); } catch (Exception e) { throw new RuntimeException(e); }
    return out[0];
  }
}

/** Statement forms that must store the same record: INSERT ... SET / (cols) VALUES / CONTENT / params / named params, UPDATE ... SET / MERGE / CONTENT. */
class Forms {
  static Object rv(Random r, int depth) {
    int k = r.nextInt(depth > 1 ? 9 : 12);
    switch (k) {
      case 0: return r.nextInt(2000) - 1000;
      case 1: return new Object[] {"a", "", "it's", "back\\slash", "q\"uote", "tab\t", "日本語", "line\nbreak", "\\u0041", "x y", "%"}[r.nextInt(11)];
      case 2: return r.nextBoolean();
      case 3: return r.nextInt(1000) / 8.0;
      case 4: return null;
      case 5: return r.nextInt(100000) * 1000L + 1;
      case 6: { List<Object> l = new ArrayList<>(); int n = r.nextInt(4); for (int i = 0; i < n; i++) l.add(rv(r, depth + 1)); return l; }
      case 7: { Map<String, Object> m = new LinkedHashMap<>(); int n = r.nextInt(3); for (int i = 0; i < n; i++) m.put("k" + i, rv(r, depth + 1)); return m; }
      case 8: return -r.nextInt(50);
      case 9: return new ArrayList<>();
      case 10: return new LinkedHashMap<>();
      default: return new Object[] {1.0, -0.5, 1e10, 123456.789}[r.nextInt(4)];
    }
  }

  static String sq(String s) { return "'" + s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\t", "\\t") + "'"; }

  static String lit(Object v) {
    if (v == null) return "null";
    if (v instanceof String s) return sq(s);
    if (v instanceof Long l) return l + "L";
    if (v instanceof Double d) return String.valueOf(d);
    if (v instanceof List<?> l) { StringBuilder sb = new StringBuilder("["); for (int i = 0; i < l.size(); i++) { if (i > 0) sb.append(", "); sb.append(lit(l.get(i))); } return sb.append("]").toString(); }
    if (v instanceof Map<?, ?> m) { StringBuilder sb = new StringBuilder("{"); int i = 0; for (Map.Entry<?, ?> e : m.entrySet()) { if (i++ > 0) sb.append(", "); sb.append('"').append(e.getKey()).append("\": ").append(lit(e.getValue())); } return sb.append("}").toString(); }
    return String.valueOf(v);
  }

  static String json(Object v) {
    if (v == null) return "null";
    if (v instanceof String s) { StringBuilder sb = new StringBuilder("\""); for (char c : s.toCharArray()) { if (c == '"' || c == '\\') sb.append('\\').append(c); else if (c == '\n') sb.append("\\n"); else if (c == '\t') sb.append("\\t"); else sb.append(c); } return sb.append('"').toString(); }
    if (v instanceof List<?> l) { StringBuilder sb = new StringBuilder("["); for (int i = 0; i < l.size(); i++) { if (i > 0) sb.append(", "); sb.append(json(l.get(i))); } return sb.append("]").toString(); }
    if (v instanceof Map<?, ?> m) { StringBuilder sb = new StringBuilder("{"); int i = 0; for (Map.Entry<?, ?> e : m.entrySet()) { if (i++ > 0) sb.append(", "); sb.append('"').append(e.getKey()).append("\": ").append(json(e.getValue())); } return sb.append("}").toString(); }
    return String.valueOf(v);
  }

  static String norm(Object v) {
    if (v == null) return "null";
    if (v instanceof Map<?, ?> m) { TreeMap<String, String> t = new TreeMap<>(); for (Map.Entry<?, ?> e : m.entrySet()) { String k = String.valueOf(e.getKey()); if (k.startsWith("@")) continue; t.put(k, norm(e.getValue())); } return t.toString(); }
    if (v instanceof Collection<?> l) { StringBuilder sb = new StringBuilder("["); for (Object o : l) sb.append(norm(o)).append(','); return sb.append("]").toString(); }
    if (v instanceof Integer || v instanceof Long || v instanceof Short || v instanceof Byte) return "I:" + v;
    return v.getClass().getSimpleName() + ":" + v;
  }

  static String stored(String type, int id) {
    try (ResultSet rs = PFuzz.db.query("sql", "SELECT FROM " + type + " WHERE id = " + id)) {
      if (!rs.hasNext()) return "(no record)";
      Map<String, Object> m = new LinkedHashMap<>(rs.next().toMap());
      m.remove("id");
      String s = norm(m);
      return s;
    } catch (Throwable t) { return "ERR " + t.getClass().getSimpleName() + ": " + PFuzz.abbreviate(String.valueOf(t.getMessage()), 100); }
  }

  static String run1(String sql, Object... args) {
    try { PFuzz.db.begin(); try (ResultSet rs = PFuzz.db.command("sql", sql, args)) { while (rs.hasNext()) rs.next(); } PFuzz.db.commit(); return null; }
    catch (Throwable t) { if (PFuzz.db.isTransactionActive()) PFuzz.db.rollback(); return "ERR " + t.getClass().getSimpleName() + ": " + PFuzz.abbreviate(String.valueOf(t.getMessage()), 120); }
  }

  static String runNamed(String sql, Map<String, Object> m) {
    try { PFuzz.db.begin(); try (ResultSet rs = PFuzz.db.command("sql", sql, m)) { while (rs.hasNext()) rs.next(); } PFuzz.db.commit(); return null; }
    catch (Throwable t) { if (PFuzz.db.isTransactionActive()) PFuzz.db.rollback(); return "ERR " + t.getClass().getSimpleName() + ": " + PFuzz.abbreviate(String.valueOf(t.getMessage()), 120); }
  }

  static void run(String[] a) throws Exception {
    long n = Long.parseLong(a[2]); long rng = Long.parseLong(a[3]); PFuzz.tag = a[4];
    PFuzz.log = new PrintStream(new FileOutputStream("/out/" + PFuzz.tag + ".log", true), true);
    String[] types = {"F1", "F2", "F3", "F4", "F5", "U1", "U2", "U3"};
    for (String t : types) PFuzz.cmd("CREATE DOCUMENT TYPE " + t);
    int bad = 0; Map<String, Integer> seen = new HashMap<>();
    for (int i = 0; i < n; i++) {
      Random r = new Random(rng * 17 + i);
      int np = 1 + r.nextInt(3);
      List<String> names = new ArrayList<>(); List<Object> vals = new ArrayList<>();
      for (int j = 0; j < np; j++) { names.add("p" + j); vals.add(rv(r, 0)); }
      StringBuilder set = new StringBuilder(), cols = new StringBuilder(), vls = new StringBuilder(), js = new StringBuilder(), ps = new StringBuilder(), ns = new StringBuilder();
      List<Object> pos = new ArrayList<>(); Map<String, Object> named = new LinkedHashMap<>();
      for (int j = 0; j < np; j++) {
        String sep = j > 0 ? ", " : "";
        set.append(sep).append(names.get(j)).append(" = ").append(lit(vals.get(j)));
        cols.append(sep).append(names.get(j)); vls.append(sep).append(lit(vals.get(j)));
        js.append(sep).append('"').append(names.get(j)).append("\": ").append(json(vals.get(j)));
        ps.append(sep).append(names.get(j)).append(" = ?"); pos.add(vals.get(j));
        ns.append(sep).append(names.get(j)).append(" = :v").append(j); named.put("v" + j, vals.get(j));
      }
      String[] errs = new String[8];
      errs[0] = run1("INSERT INTO F1 SET id = " + i + ", " + set);
      errs[1] = run1("INSERT INTO F2 (id, " + cols + ") VALUES (" + i + ", " + vls + ")");
      errs[2] = run1("INSERT INTO F3 CONTENT {\"id\": " + i + ", " + js + "}");
      List<Object> pos2 = new ArrayList<>(); pos2.add(i); pos2.addAll(pos);
      errs[3] = run1("INSERT INTO F4 SET id = ?, " + ps, pos2.toArray());
      Map<String, Object> nm = new LinkedHashMap<>(named); nm.put("id", i);
      errs[4] = runNamed("INSERT INTO F5 SET id = :id, " + ns, nm);
      // updates of an existing record
      run1("INSERT INTO U1 SET id = " + i + ", x = 1"); run1("INSERT INTO U2 SET id = " + i + ", x = 1"); run1("INSERT INTO U3 SET id = " + i + ", x = 1");
      errs[5] = run1("UPDATE U1 SET " + set + " WHERE id = " + i);
      errs[6] = run1("UPDATE U2 MERGE {" + js + "} WHERE id = " + i);
      errs[7] = run1("UPDATE U3 SET " + ps + " WHERE id = " + i, pos.toArray());
      String[] st = new String[8];
      for (int k = 0; k < 5; k++) st[k] = errs[k] != null ? errs[k] : stored(types[k], i);
      for (int k = 5; k < 8; k++) { st[k] = errs[k] != null ? errs[k] : stored(types[k], i).replace("x=Integer:1", "").replace(", }", "}").replace("{, ", "{").replace("{x=Integer:1, ", "{"); }
      // group forms: inserts F1..F5 must agree; updates U1..U3 must agree (x stays)
      for (int g = 0; g < 2; g++) {
        int from = g == 0 ? 0 : 5, to = g == 0 ? 5 : 8;
        Set<String> distinct = new LinkedHashSet<>(); for (int k = from; k < to; k++) distinct.add(st[k]);
        if (distinct.size() > 1) {
          bad++;
          String key = (g == 0 ? "insert" : "update") + "|" + distinctKey(st, from, to);
          if (seen.merge(key, 1, Integer::sum) <= 2) {
            StringBuilder sb = new StringBuilder("FORMDIFF case=" + i + " group=" + (g == 0 ? "INSERT forms" : "UPDATE forms") + " values=" + vals + "\n");
            for (int k = from; k < to; k++) sb.append("  ").append(types[k]).append(": ").append(PFuzz.abbreviate(st[k], 200)).append('\n');
            sb.append("  statements: SET ").append(PFuzz.abbreviate(set.toString(), 200)).append("   JSON {").append(PFuzz.abbreviate(js.toString(), 200)).append("}");
            System.out.println(sb); PFuzz.log.println(sb);
          }
        }
      }
    }
    String line = "FORMS cases=" + n + " groupsWithDifference=" + bad; System.out.println(line); PFuzz.log.println(line);
  }

  static String distinctKey(String[] st, int from, int to) { StringBuilder sb = new StringBuilder(); for (int k = from; k < to; k++) { int idx = 0; for (int j = from; j < k; j++) if (st[j].equals(st[k])) { idx = j - from + 1; break; } sb.append(idx == 0 ? "-" : String.valueOf(idx)); } return sb.toString(); }
}
