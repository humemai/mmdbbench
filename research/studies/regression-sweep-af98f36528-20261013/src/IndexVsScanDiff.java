// Targeted check 2 of the af98f36528 sweep: index candidate selection, IN probes, declared-text forms and guarded key lookups between f06711687a and
// af98f36528: #9613/#9614/#9648/#9705 (PR 9742), #9695, #9794/#9806/#9808 (PR 9820), #9811 (PR 9822, Database.lookupByKey under DDL).
// REMOVE WHEN: the 2026-10-13 regression sweep (af98f36528 against f06711687a) is handed back.
//
// Usage: java IndexVsScanDiff <dbDir> [seconds for the DDL churn part, default 20]
// Three vertex types with identical data: A (LSM_TREE indexes), H (HASH indexes), B (no index = the scan, the reference). Every query runs on all three;
// a row set that differs between an indexed type and B is MISMATCH (LIMIT queries: only the row count is compared, it must be min(limit, |B's full set|)).
// RESULT lines carry, per query, the row count and a digest of B's row set, so two builds can be diffed line by line. Then Database.lookupByKey
// is asked for existing keys while another thread drops and re-creates the unique index: an empty answer without an exception is a wrong answer.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.security.MessageDigest;
import java.time.*;
import java.util.*;
import java.util.concurrent.atomic.*;

public class IndexVsScanDiff {
  static Database db;
  static int mismatches, queries, errors;
  static final Map<String, int[]> perClass = new TreeMap<>();

  static void ddl(String s) {
    try {
      db.command("sql", s).close();
    } catch (Exception e) {
      System.out.println("RESULT ddl-error [" + s + "] " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
    }
  }

  static String digest(List<String> l) {
    try {
      final MessageDigest md = MessageDigest.getInstance("SHA-1");
      for (String s : l)
        md.update((s + "\n").getBytes());
      final byte[] d = md.digest();
      return String.format("%02x%02x%02x%02x", d[0], d[1], d[2], d[3]);
    } catch (Exception e) {
      return "?";
    }
  }

  static List<String> run(String lang, String q, Map<String, Object> p) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query(lang, q, p)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        out.add(String.valueOf((Object) r.getProperty("id")));
      }
    } catch (Exception e) {
      out.clear();
      if (System.getProperty("dbg") != null)
        e.printStackTrace(System.out);
      out.add("ERR " + e.getClass().getSimpleName());
    }
    Collections.sort(out);
    return out;
  }

  /** q uses %T for the type; limit = 0 compares sets, otherwise compares the count only. */
  static void check(String cls, String name, String lang, String q, Map<String, Object> p, int limit) {
    final List<String> b = run(lang, q.replace("%T", "B"), p);
    String line = "RESULT " + cls + "/" + name + " rows " + b.size() + " digest " + digest(b);
    boolean bad = false;
    for (String t : new String[] { "A", "H" }) {
      final List<String> x = run(lang, q.replace("%T", t), p);
      final boolean same = limit == 0 ? x.equals(b) : (x.size() == b.size() || (x.size() == limit && b.size() >= limit)) && !x.toString().contains("ERR") == !b.toString().contains("ERR");
      if (!same) {
        bad = true;
        line += " | " + t + " rows " + x.size() + (x.size() <= 2 ? " " + x : "");
      }
    }
    queries++;
    final int[] c = perClass.computeIfAbsent(cls, k -> new int[2]);
    c[0]++;
    if (bad) {
      mismatches++;
      c[1]++;
    }
    System.out.println(line + (bad ? " MISMATCH" : ""));
  }

  static Map<String, Object> m(Object... kv) {
    final Map<String, Object> r = new LinkedHashMap<>();
    for (int i = 0; i < kv.length; i += 2)
      r.put((String) kv[i], kv[i + 1]);
    return r;
  }

  public static void main(String[] args) throws Exception {
    final int secs = args.length > 1 ? Integer.parseInt(args[1]) : 20;
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    for (String t : new String[] { "A", "H", "B" }) {
      ddl("CREATE VERTEX TYPE " + t + " BUCKETS 2");
      ddl("CREATE PROPERTY " + t + ".id INTEGER");
      ddl("CREATE PROPERTY " + t + ".i INTEGER");
      ddl("CREATE PROPERTY " + t + ".l LONG");
      ddl("CREATE PROPERTY " + t + ".s STRING");
      ddl("CREATE PROPERTY " + t + ".t STRING");
      ddl("CREATE PROPERTY " + t + ".ts STRING");
      ddl("CREATE PROPERTY " + t + ".d DECIMAL");
      ddl("CREATE PROPERTY " + t + ".b BOOLEAN");
      ddl("CREATE PROPERTY " + t + ".dt DATETIME");
      ddl("CREATE PROPERTY " + t + ".z ZONED_DATETIME");
      ddl("CREATE PROPERTY " + t + ".n INTEGER");
    }
    final String[] props = { "i", "l", "s", "t", "ts", "d", "b", "dt", "z" };
    for (String p : props)
      ddl("CREATE INDEX ON A (" + p + (p.equals("s") ? " COLLATE ci" : "") + ") NOTUNIQUE");
    ddl("CREATE INDEX ON A (i, s COLLATE ci) NOTUNIQUE");
    for (String p : new String[] { "i", "l", "s", "t", "ts", "d", "b" })
      ddl("CREATE INDEX ON H (" + p + ") NOTUNIQUE_HASH");

    final Random r = new Random(5);
    final String[] sPool = { "a", "A", "b", "B", "abc", "ABC", "5", "05", "x y" };
    final String[] tPool = { "5", "05", "5.0", "true", "1", "a", "9223372036854775807", "-0" };
    final BigDecimal[] dPool = { new BigDecimal("1.5"), new BigDecimal("1.50"), new BigDecimal("2"), new BigDecimal("3.25"), new BigDecimal("-0.0") };
    final long base = 1_700_000_000_000L;
    final ZoneOffset[] zones = { ZoneOffset.UTC, ZoneOffset.ofHours(2), ZoneOffset.ofHours(-5) };
    final int N = 3000;
    for (int i = 0; i < N; i++) {
      final Map<String, Object> row = new LinkedHashMap<>();
      final int iv = r.nextInt(40);
      row.put("id", i);
      row.put("i", iv);
      row.put("l", iv * 10_000_000_000L);
      row.put("s", sPool[r.nextInt(sPool.length)]);
      row.put("t", tPool[r.nextInt(tPool.length)]);
      final int k = r.nextInt(5);
      row.put("ts", k == 0 ? (Object) 5 : k == 1 ? (Object) 5L : k == 2 ? (Object) "5" : k == 3 ? (Object) 6 : (Object) "05");
      row.put("d", dPool[r.nextInt(dPool.length)]);
      row.put("b", r.nextBoolean());
      row.put("dt", new Date(base + 1000L * r.nextInt(20)));
      row.put("z", ZonedDateTime.ofInstant(Instant.ofEpochMilli(base + 1000L * r.nextInt(5)), zones[r.nextInt(3)]));
      if (r.nextInt(10) > 0)
        row.put("n", iv);
      final int fi = i;
      db.transaction(() -> {
        for (String t : new String[] { "A", "H", "B" }) {
          final MutableVertex v = db.newVertex(t);
          for (Map.Entry<String, Object> e : row.entrySet())
            try {
              v.set(e.getKey(), e.getValue());
            } catch (Exception ex) {
              if (fi == 0)
                System.out.println("RESULT set-error " + t + "." + e.getKey() + " " + ex.getClass().getSimpleName());
            }
          v.save();
        }
      });
    }
    System.out.println("RESULT loaded " + N + " rows per type, indexes A " + db.getSchema().getType("A").getAllIndexes(false).size() + " H "
        + db.getSchema().getType("H").getAllIndexes(false).size());

    for (String t : new String[] { "A", "H", "B" })
      System.out.println("RESULT count " + t + " " + run("sql", "SELECT count(*) AS id FROM " + t, m()) + " sample " + run("sql", "SELECT id FROM " + t + " LIMIT 3", m()));
    // ---- SQL
    for (Object v : new Object[] { 5, 5L, "5", 5.0, 5.5, "x" })
      check("sql-eq-int", "i = " + v.getClass().getSimpleName() + " " + v, "sql", "SELECT id FROM %T WHERE i = :v", m("v", v), 0);
    check("sql-in-int", "i IN [1,1L,'1']", "sql", "SELECT id FROM %T WHERE i IN [:a, :b, :c]", m("a", 1, "b", 1L, "c", "1"), 0);
    check("sql-in-int", "i IN [3,3,3]", "sql", "SELECT id FROM %T WHERE i IN [3,3,3]", m(), 0);
    check("sql-in-int", "i IN [1,'a',2]", "sql", "SELECT id FROM %T WHERE i IN [1,'a',2]", m(), 0);
    check("sql-in-int", "i IN [4,5,5.0,'5']", "sql", "SELECT id FROM %T WHERE i IN [4,5,5.0,'5']", m(), 0);
    check("sql-in-int", "i IN [] ", "sql", "SELECT id FROM %T WHERE i IN []", m(), 0);
    check("sql-in-int", "l IN [50000000000, 5, 50000000000]", "sql", "SELECT id FROM %T WHERE l IN [50000000000, 5, 50000000000]", m(), 0);
    check("sql-ci", "s = a", "sql", "SELECT id FROM %T WHERE s = 'a'", m(), 0);
    check("sql-ci", "s = A", "sql", "SELECT id FROM %T WHERE s = 'A'", m(), 0);
    check("sql-ci", "s IN [a,A,a]", "sql", "SELECT id FROM %T WHERE s IN ['a','A','a']", m(), 0);
    check("sql-ci", "s IN [a,b] ORDER BY id LIMIT 7", "sql", "SELECT id FROM %T WHERE s IN ['a','b'] ORDER BY id LIMIT 7", m(), 0);
    check("sql-ci-limit", "s = a LIMIT 3", "sql", "SELECT id FROM %T WHERE s = 'a' LIMIT 3", m(), 3);
    check("sql-ci-limit", "s = ABC LIMIT 50", "sql", "SELECT id FROM %T WHERE s = 'ABC' LIMIT 50", m(), 50);
    check("sql-ci-limit", "s IN [a,b] LIMIT 5", "sql", "SELECT id FROM %T WHERE s IN ['a','b'] LIMIT 5", m(), 5);
    check("sql-ci-limit", "s IN [a,b,a,b] LIMIT 9 SKIP 3", "sql", "SELECT id FROM %T WHERE s IN ['a','b','a','b'] SKIP 3 LIMIT 9", m(), 9);
    check("sql-ci-limit", "s = a ORDER BY i LIMIT 4", "sql", "SELECT id FROM %T WHERE s = 'a' ORDER BY i LIMIT 4", m(), 4);
    check("sql-range", "i > 10 AND i < 20", "sql", "SELECT id FROM %T WHERE i > 10 AND i < 20", m(), 0);
    check("sql-range", "i BETWEEN 5 AND 9", "sql", "SELECT id FROM %T WHERE i BETWEEN 5 AND 9", m(), 0);
    check("sql-range", "s >= b", "sql", "SELECT id FROM %T WHERE s >= 'b'", m(), 0);
    check("sql-range", "i >= 38 LIMIT 5", "sql", "SELECT id FROM %T WHERE i >= 38 LIMIT 5", m(), 5);
    check("sql-composite", "i = 5 AND s = a", "sql", "SELECT id FROM %T WHERE i = 5 AND s = 'a'", m(), 0);
    check("sql-composite", "i IN [5,6] AND s IN [a,A]", "sql", "SELECT id FROM %T WHERE i IN [5,6] AND s IN ['a','A']", m(), 0);
    check("sql-composite", "i = 5 AND s IN [a,b,a]", "sql", "SELECT id FROM %T WHERE i = 5 AND s IN ['a','b','a']", m(), 0);
    check("sql-decimal", "d = 1.5", "sql", "SELECT id FROM %T WHERE d = 1.5", m(), 0);
    check("sql-decimal", "d = BigDecimal 1.50", "sql", "SELECT id FROM %T WHERE d = :v", m("v", new BigDecimal("1.50")), 0);
    check("sql-decimal", "d IN [1.5,2,1.50]", "sql", "SELECT id FROM %T WHERE d IN [1.5, 2, 1.50]", m(), 0);
    check("sql-decimal", "d = 0", "sql", "SELECT id FROM %T WHERE d = 0", m(), 0);
    check("sql-bool", "b = true", "sql", "SELECT id FROM %T WHERE b = true", m(), 0);
    check("sql-bool", "b = 'true'", "sql", "SELECT id FROM %T WHERE b = 'true'", m(), 0);
    check("sql-temporal", "dt = Date", "sql", "SELECT id FROM %T WHERE dt = :v", m("v", new Date(base + 3000)), 0);
    check("sql-temporal", "dt IN 2 dates", "sql", "SELECT id FROM %T WHERE dt IN [:a, :b, :a]", m("a", new Date(base + 3000), "b", new Date(base + 4000)), 0);
    check("sql-zoned", "z = UTC", "sql", "SELECT id FROM %T WHERE z = :v", m("v", ZonedDateTime.ofInstant(Instant.ofEpochMilli(base + 2000), ZoneOffset.UTC)), 0);
    check("sql-zoned", "z = +02", "sql", "SELECT id FROM %T WHERE z = :v", m("v", ZonedDateTime.ofInstant(Instant.ofEpochMilli(base + 2000), ZoneOffset.ofHours(2))), 0);
    check("sql-zoned", "z = OffsetDateTime -05", "sql", "SELECT id FROM %T WHERE z = :v", m("v", OffsetDateTime.ofInstant(Instant.ofEpochMilli(base + 2000), ZoneOffset.ofHours(-5))), 0);
    check("sql-zoned", "z IN [UTC, +02]", "sql", "SELECT id FROM %T WHERE z IN [:a, :b]", m("a", ZonedDateTime.ofInstant(Instant.ofEpochMilli(base + 1000), ZoneOffset.UTC), "b", ZonedDateTime.ofInstant(Instant.ofEpochMilli(base + 1000), ZoneOffset.ofHours(2))), 0);
    check("sql-zoned", "z > UTC", "sql", "SELECT id FROM %T WHERE z > :v", m("v", ZonedDateTime.ofInstant(Instant.ofEpochMilli(base + 2000), ZoneOffset.UTC)), 0);
    check("sql-text-form", "ts = '5'", "sql", "SELECT id FROM %T WHERE ts = '5'", m(), 0);
    check("sql-text-form", "ts = 5", "sql", "SELECT id FROM %T WHERE ts = 5", m(), 0);
    check("sql-text-form", "ts IN ['5',5,5L]", "sql", "SELECT id FROM %T WHERE ts IN ['5', 5, 5]", m(), 0);
    check("sql-text-form", "t = '5'", "sql", "SELECT id FROM %T WHERE t = '5'", m(), 0);
    check("sql-text-form", "t = 5", "sql", "SELECT id FROM %T WHERE t = 5", m(), 0);
    check("sql-text-form", "t = true", "sql", "SELECT id FROM %T WHERE t = true", m(), 0);
    check("sql-text-form", "t = 5.0", "sql", "SELECT id FROM %T WHERE t = 5.0", m(), 0);
    check("sql-count", "count i IN [1,1,2]", "sql", "SELECT count(*) AS id FROM %T WHERE i IN [1,1,2]", m(), 0);
    check("sql-count", "count s IN [a,A]", "sql", "SELECT count(*) AS id FROM %T WHERE s IN ['a','A']", m(), 0);
    check("sql-null", "n IS NULL", "sql", "SELECT id FROM %T WHERE n IS NULL", m(), 0);
    check("sql-null", "n = null", "sql", "SELECT id FROM %T WHERE n = null", m(), 0);
    check("sql-null", "n IN [1,null]", "sql", "SELECT id FROM %T WHERE n IN [1, null]", m(), 0);

    // ---- Cypher
    for (Object v : new Object[] { 5, "5", 5.0, 5.5 })
      check("cy-inline", "{i: " + v.getClass().getSimpleName() + " " + v + "}", "opencypher", "MATCH (n:%T {i: $v}) RETURN n.id AS id", m("v", v), 0);
    for (Object v : new Object[] { 5, "5", 5L, "05", 6.0 })
      check("cy-inline", "{ts: " + v.getClass().getSimpleName() + " " + v + "}", "opencypher", "MATCH (n:%T {ts: $v}) RETURN n.id AS id", m("v", v), 0);
    for (Object v : new Object[] { 5, "5", true, "true", 5.0 })
      check("cy-inline", "{t: " + v.getClass().getSimpleName() + " " + v + "}", "opencypher", "MATCH (n:%T {t: $v}) RETURN n.id AS id", m("v", v), 0);
    check("cy-inline", "{d: 1.5}", "opencypher", "MATCH (n:%T {d: 1.5}) RETURN n.id AS id", m(), 0);
    check("cy-inline", "{s: 'A'}", "opencypher", "MATCH (n:%T {s: 'A'}) RETURN n.id AS id", m(), 0);
    check("cy-inline", "{i: 5, s: 'a'}", "opencypher", "MATCH (n:%T {i: 5, s: 'a'}) RETURN n.id AS id", m(), 0);
    check("cy-where", "ts = 5", "opencypher", "MATCH (n:%T) WHERE n.ts = 5 RETURN n.id AS id", m(), 0);
    check("cy-where", "ts = '5'", "opencypher", "MATCH (n:%T) WHERE n.ts = '5' RETURN n.id AS id", m(), 0);
    check("cy-where", "ts <> 5", "opencypher", "MATCH (n:%T) WHERE n.ts <> 5 RETURN n.id AS id", m(), 0);
    check("cy-where", "ts IN [5,'5']", "opencypher", "MATCH (n:%T) WHERE n.ts IN [5, '5'] RETURN n.id AS id", m(), 0);
    check("cy-where", "i IN [1,1,'1']", "opencypher", "MATCH (n:%T) WHERE n.i IN [1, 1, '1'] RETURN n.id AS id", m(), 0);
    check("cy-where", "i = '5'", "opencypher", "MATCH (n:%T) WHERE n.i = '5' RETURN n.id AS id", m(), 0);
    check("cy-where", "i = 5.5", "opencypher", "MATCH (n:%T) WHERE n.i = 5.5 RETURN n.id AS id", m(), 0);
    check("cy-where", "t = 5", "opencypher", "MATCH (n:%T) WHERE n.t = 5 RETURN n.id AS id", m(), 0);
    check("cy-where", "CASE ts", "opencypher", "MATCH (n:%T) WHERE (CASE n.ts WHEN 5 THEN true ELSE false END) RETURN n.id AS id", m(), 0);
    check("cy-where", "z = datetime", "opencypher", "MATCH (n:%T) WHERE n.z = $v RETURN n.id AS id", m("v", ZonedDateTime.ofInstant(Instant.ofEpochMilli(base + 2000), ZoneOffset.UTC)), 0);
    check("cy-where", "s = 'a' LIMIT 4", "opencypher", "MATCH (n:%T) WHERE n.s = 'a' RETURN n.id AS id LIMIT 4", m(), 4);
    // chained OPTIONAL MATCH (ScanPropertyHashIndex) and joins (IndexNestedLoopJoin)
    check("cy-chain", "UNWIND x OPTIONAL MATCH {ts: x}", "opencypher", "UNWIND [5, '5', 6, '05', 7] AS x OPTIONAL MATCH (n:%T {ts: x}) RETURN x + ':' + toString(count(n)) AS id", m(), 0);
    check("cy-chain", "UNWIND x OPTIONAL MATCH {i: x}", "opencypher", "UNWIND [5, '5', 6, 5.0, 7] AS x OPTIONAL MATCH (n:%T {i: x}) RETURN toString(x) + ':' + toString(count(n)) AS id", m(), 0);
    check("cy-chain", "UNWIND x OPTIONAL MATCH {t: x}", "opencypher", "UNWIND [5, '5', true, 'true', 1] AS x OPTIONAL MATCH (n:%T {t: x}) RETURN toString(x) + ':' + toString(count(n)) AS id", m(), 0);
    check("cy-join", "MATCH (a:%T {id: 1}), (b:%T) WHERE b.ts = a.ts", "opencypher", "MATCH (a:%T {id: 1}) MATCH (b:%T) WHERE b.ts = a.ts RETURN b.id AS id", m(), 0);
    check("cy-join", "MATCH (a:%T {id: 2}), (b:%T {i: a.ts})", "opencypher", "MATCH (a:%T {id: 2}) MATCH (b:%T {i: a.i}) RETURN b.id AS id", m(), 0);

    // ---- MERGE idempotence on a declared STRING / INTEGER property, indexed unique (M) against not indexed (M2)
    ddl("CREATE VERTEX TYPE M");
    ddl("CREATE VERTEX TYPE M2");
    for (String t : new String[] { "M", "M2" }) {
      ddl("CREATE PROPERTY " + t + ".ts STRING");
      ddl("CREATE PROPERTY " + t + ".n INTEGER");
    }
    ddl("CREATE INDEX ON M (ts) UNIQUE");
    ddl("CREATE INDEX ON M (n) UNIQUE");
    for (String t : new String[] { "M", "M2" }) {
      String res = "";
      for (Object v : new Object[] { 5, "5", 5L, 5, "5" }) {
        try (ResultSet rs = db.command("opencypher", "MERGE (x:" + t + " {ts: $v}) RETURN x.ts AS id", m("v", v))) {
          rs.stream().count();
        } catch (Exception e) {
          res += " ts-" + v.getClass().getSimpleName() + ":" + e.getClass().getSimpleName();
        }
      }
      for (Object v : new Object[] { 7, "7", 7L, 7.0, "7" }) {
        try (ResultSet rs = db.command("opencypher", "MERGE (x:" + t + " {n: $v}) RETURN x.n AS id", m("v", v))) {
          rs.stream().count();
        } catch (Exception e) {
          res += " n-" + v.getClass().getSimpleName() + ":" + e.getClass().getSimpleName();
        }
      }
      final List<String> a = run("sql", "SELECT count(*) AS id FROM " + t + " WHERE ts IS NOT NULL", m());
      final List<String> b = run("sql", "SELECT count(*) AS id FROM " + t + " WHERE n IS NOT NULL", m());
      System.out.println("RESULT merge " + t + " nodes with ts " + a + " nodes with n " + b + (res.isEmpty() ? "" : " errors:" + res));
    }

    System.out.println("RESULT SUMMARY queries " + queries + " mismatches " + mismatches + " per-class " + classes());

    // ---- #9811: Database.lookupByKey while the unique index is dropped and created again
    ddl("CREATE DOCUMENT TYPE K");
    ddl("CREATE PROPERTY K.k INTEGER");
    ddl("CREATE PROPERTY K.v INTEGER");
    db.transaction(() -> {
      for (int i = 0; i < 2000; i++)
        db.newDocument("K").set("k", i, "v", i % 7).save();
    });
    ddl("CREATE INDEX ON K (k) UNIQUE");
    final AtomicBoolean stop = new AtomicBoolean();
    final AtomicLong found = new AtomicLong(), missing = new AtomicLong(), threw = new AtomicLong(), ddlCycles = new AtomicLong();
    final Thread ddlThread = new Thread(() -> {
      while (!stop.get()) {
        try {
          db.command("sql", "DROP INDEX `K[k]`").close();
          db.command("sql", "CREATE INDEX ON K (k) UNIQUE").close();
          db.command("sql", "CREATE INDEX ON K (v) NOTUNIQUE").close();
          db.command("sql", "DROP INDEX `K[v]`").close();
          ddlCycles.incrementAndGet();
        } catch (Exception e) {
          // a DDL refused while a reader holds the index is fine
        }
      }
    });
    final List<Thread> readers = new ArrayList<>();
    for (int t = 0; t < 3; t++) {
      final int tt = t;
      readers.add(new Thread(() -> {
        final Random rr = new Random(300 + tt);
        while (!stop.get()) {
          final int key = rr.nextInt(2000);
          try {
            final IndexCursor c = db.lookupByKey("K", "k", key);
            if (c.hasNext())
              found.incrementAndGet();
            else
              missing.incrementAndGet();
          } catch (Exception e) {
            threw.incrementAndGet();
          }
        }
      }));
    }
    ddlThread.start();
    readers.forEach(Thread::start);
    Thread.sleep(secs * 1000L);
    stop.set(true);
    ddlThread.join();
    for (Thread t : readers)
      t.join();
    System.out.println("RESULT lookupByKey-under-ddl lookups " + (found.get() + missing.get() + threw.get()) + " found-ratio-ppm "
        + (found.get() * 1_000_000L / Math.max(1, found.get() + missing.get() + threw.get())) + " MISSING-without-exception " + missing.get() + " threw " + threw.get()
        + " ddl-cycles>0 " + (ddlCycles.get() > 0));
    db.close();
    System.exit(0);
  }

  static String classes() {
    final StringBuilder sb = new StringBuilder();
    for (Map.Entry<String, int[]> e : perClass.entrySet())
      sb.append(e.getKey()).append('=').append(e.getValue()[1]).append('/').append(e.getValue()[0]).append(' ');
    return sb.toString().trim();
  }
}
