// REMOVE WHEN: candidates filed or dropped. PR 10250: INSERT INTO T FROM SELECT reads the starting state. Shapes the issue did not try: index eq/range/IN/OR, LIMIT/SKIP/ORDER, subqueries (FROM, WHERE IN, LET, aggregate), subtype/supertype, bucket target, explicit tx with earlier writes, repeated statements. Oracle: the pre-statement rows computed in Java; each case runs on a fresh database with a timeout.
import com.arcadedb.database.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.function.*;

public class P10250_InsertFromSelect {
  static int bad = 0, total = 0, timeouts = 0; static String base; static int caseNo = 0; static final int N = 200;
  record Row(int id, int k, int n) {}
  static void res(String name, Object exp, Object got) {
    total++; boolean ok = Objects.equals(String.valueOf(exp), String.valueOf(got)); if (!ok) bad++;
    System.out.println("RESULT " + name + " | " + exp + " | " + got + " | " + (ok ? "ok" : "BAD"));
  }
  static List<Row> data() { List<Row> r = new ArrayList<>(); for (int i = 0; i < N; i++) r.add(new Row(i, i % 10, i * 7 % 101)); return r; }
  interface Setup { void run(Database db); }
  static Database fresh(boolean index, boolean hier) {
    DatabaseFactory f = new DatabaseFactory(base + "-c" + (caseNo++)); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE T").close(); db.command("sql", "CREATE PROPERTY T.id INTEGER").close(); db.command("sql", "CREATE PROPERTY T.k INTEGER").close(); db.command("sql", "CREATE PROPERTY T.n INTEGER").close();
    if (hier) { db.command("sql", "CREATE DOCUMENT TYPE T2 EXTENDS T").close(); }
    if (index) { db.command("sql", "CREATE INDEX ON T (k) NOTUNIQUE").close(); db.command("sql", "CREATE INDEX ON T (id) NOTUNIQUE").close(); db.command("sql", "CREATE INDEX ON T (n) NOTUNIQUE").close(); }
    db.transaction(() -> { for (Row r : data()) db.command("sql", "INSERT INTO " + (hier && r.id % 4 == 0 ? "T2" : "T") + " SET id = ?, k = ?, n = ?, src = 'old'", r.id, r.k, r.n).close(); });
    return db;
  }
  static List<String> newRows(Database db) {
    List<String> out = new ArrayList<>();
    try (var rs = db.query("sql", "SELECT id, k, n FROM T WHERE src = 'new' ORDER BY id, k, n")) { while (rs.hasNext()) { var r = rs.next(); out.add(r.getProperty("id") + "/" + r.getProperty("k") + "/" + r.getProperty("n")); } }
    Collections.sort(out); return out;
  }
  static long count(Database db) { try (var rs = db.query("sql", "SELECT count(*) AS c FROM T")) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  static List<String> mk(List<Row> rows, int idOffset) { List<String> o = new ArrayList<>(); for (Row r : rows) o.add((r.id + idOffset) + "/" + r.k + "/" + r.n); Collections.sort(o); return o; }
  static List<Row> where(Predicate<Row> p) { List<Row> o = new ArrayList<>(); for (Row r : data()) if (p.test(r)) o.add(r); return o; }

  static String runCase(String stmt, boolean index, boolean hier) throws Exception {
    Database db = fresh(index, hier); final String[] outcome = new String[1];
    ExecutorService ex = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    Future<?> fu = ex.submit(() -> { try { db.transaction(() -> db.command("sql", stmt).close()); outcome[0] = "ok"; } catch (Throwable e) { outcome[0] = "EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ").substring(0, Math.min(120, String.valueOf(e.getMessage()).length())); } });
    try { fu.get(25, TimeUnit.SECONDS); } catch (TimeoutException te) { timeouts++; outcome[0] = "TIMEOUT"; System.out.println("INFO timeout on `" + stmt + "` index=" + index); if (timeouts >= 2) { System.out.println("SUMMARY total=" + total + " bad=" + bad + " (halted after 2 timeouts)"); Runtime.getRuntime().halt(0); } cur = null; return outcome[0]; }
    cur = db; return outcome[0];
  }
  static Database cur;

  static void exact(String name, String stmt, List<Row> srcRows, int idOffset) throws Exception {
    for (boolean index : new boolean[]{false, true}) {
      String o = runCase(stmt, index, false); String tag = name + (index ? " [indexed]" : " [no index]");
      if (cur == null) { res(tag, "completes", "TIMEOUT"); continue; }
      if (!o.equals("ok")) { res(tag, "ok", o); cur.close(); continue; }
      res(tag + " inserted rows", mk(srcRows, idOffset), newRows(cur)); res(tag + " total count", N + srcRows.size(), count(cur)); cur.close();
    }
  }
  static void sized(String name, String stmt, int expectedInserted, Predicate<Integer> srcIdOk) throws Exception {
    for (boolean index : new boolean[]{false, true}) {
      String o = runCase(stmt, index, false); String tag = name + (index ? " [indexed]" : " [no index]");
      if (cur == null) { res(tag, "completes", "TIMEOUT"); continue; }
      if (!o.equals("ok")) { res(tag, "ok", o); cur.close(); continue; }
      res(tag + " total count", N + expectedInserted, count(cur));
      int notOld = 0; try (var rs = cur.query("sql", "SELECT id FROM T WHERE src = 'new'")) { while (rs.hasNext()) { int id = ((Number) rs.next().getProperty("id")).intValue(); if (!srcIdOk.test(id)) notOld++; } }
      res(tag + " inserted rows copied from starting state only", 0, notOld); cur.close();
    }
  }

  public static void main(String[] args) throws Exception {
    base = args[0];
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    String sel = "SELECT id + 1000 AS id, k, n, 'new' AS src FROM T ";
    String[][] filters = {
      {"k < 5", "r.k < 5"}, {"k = 3", "r.k == 3"}, {"k IN [1,2]", "r.k == 1 || r.k == 2"}, {"k BETWEEN 2 AND 4", "r.k >= 2 && r.k <= 4"}, {"k > 7", "r.k > 7"},
      {"id < 50", "r.id < 50"}, {"k = 3 OR k = 4", "r.k == 3 || r.k == 4"}, {"n % 2 = 0", "r.n % 2 == 0"}, {"k >= 0", "true"}, {"k = 3 AND n > 50", "r.k == 3 && r.n > 50"}, {"k < 5 AND id > 20 AND id < 120", "r.k < 5 && r.id > 20 && r.id < 120"}, {"n < 30", "r.n < 30"}, {"id >= 150", "r.id >= 150"}, {"k <> 3", "r.k != 3"}, {"k IN [1,2] OR n > 90", "r.k == 1 || r.k == 2 || r.n > 90"}, {"k IS NOT NULL", "true"}
    };
    for (String[] f : filters) {
      Predicate<Row> p = rowPred(f[1]);
      exact("filter `" + f[0] + "`", "INSERT INTO T FROM " + sel + "WHERE " + f[0], where(p), 1000);
    }
    exact("no WHERE", "INSERT INTO T FROM " + sel, where(r -> true), 1000);
    // whole record copy: count only
    for (boolean index : new boolean[]{false, true}) { String o = runCase("INSERT INTO T FROM SELECT FROM T WHERE k = 3", index, false); String tag = "whole-record copy WHERE k = 3" + (index ? " [indexed]" : " [no index]"); if (cur == null) { res(tag, "completes", "TIMEOUT"); continue; } res(tag + " total count", N + 20, count(cur)); cur.close(); }
    // LIMIT / SKIP / ORDER
    sized("LIMIT 10", "INSERT INTO T FROM " + sel + "LIMIT 10", 10, id -> id >= 1000 && id < 1200);
    sized("WHERE k < 5 LIMIT 7", "INSERT INTO T FROM " + sel + "WHERE k < 5 LIMIT 7", 7, id -> id >= 1000 && id < 1200);
    sized("WHERE k = 3 LIMIT 50 (only 20 match)", "INSERT INTO T FROM " + sel + "WHERE k = 3 LIMIT 50", 20, id -> id >= 1000 && id < 1200);
    sized("WHERE k >= 0 LIMIT 500 (more than all rows)", "INSERT INTO T FROM " + sel + "WHERE k >= 0 LIMIT 500", N, id -> id >= 1000 && id < 1200);
    sized("SKIP 3 LIMIT 4", "INSERT INTO T FROM " + sel + "SKIP 3 LIMIT 4", 4, id -> id >= 1000 && id < 1200);
    sized("SKIP 195 (5 left)", "INSERT INTO T FROM " + sel + "SKIP 195", 5, id -> id >= 1000 && id < 1200);
    sized("ORDER BY k DESC LIMIT 6", "INSERT INTO T FROM " + sel + "ORDER BY k DESC LIMIT 6", 6, id -> id >= 1000 && id < 1200);
    exact("ORDER BY id LIMIT 5", "INSERT INTO T FROM " + sel + "ORDER BY id LIMIT 5", where(r -> r.id < 5), 1000);
    exact("WHERE k > 7 ORDER BY id DESC LIMIT 4", "INSERT INTO T FROM " + sel + "WHERE k > 7 ORDER BY id DESC LIMIT 4", top(where(r -> r.k > 7), 4), 1000);
    exact("ORDER BY n, id LIMIT 8", "INSERT INTO T FROM " + sel + "ORDER BY n, id LIMIT 8", sortedBy(where(r -> true), Comparator.<Row>comparingInt(r -> r.n).thenComparingInt(r -> r.id), 8), 1000);
    // subqueries
    exact("FROM (subquery) WHERE k<3", "INSERT INTO T FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM (SELECT FROM T WHERE k < 3)", where(r -> r.k < 3), 1000);
    exact("WHERE k IN (SELECT k FROM T WHERE n > 98)", "INSERT INTO T FROM " + sel + "WHERE k IN (SELECT k FROM T WHERE n > 98)", where(r -> { Set<Integer> ks = new HashSet<>(); for (Row x : data()) if (x.n > 98) ks.add(x.k); return ks.contains(r.k); }), 1000);
    exact("WHERE id IN (SELECT id FROM T WHERE k = 1)", "INSERT INTO T FROM " + sel + "WHERE id IN (SELECT id FROM T WHERE k = 1)", where(r -> r.k == 1), 1000);
    exact("LET avg: WHERE n > $a[0].a", "INSERT INTO T FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T LET $a = (SELECT avg(n) AS a FROM T) WHERE n > $a[0].a", where(r -> { double a = data().stream().mapToInt(x -> x.n).average().getAsDouble(); return r.n > a; }), 1000);
    exact("LET $c = (SELECT count(*) FROM T) WHERE n < $c", "INSERT INTO T FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T LET $c = (SELECT count(*) FROM T) WHERE n < $c - 150", where(r -> r.n < 50), 1000);
    exact("subquery of subquery", "INSERT INTO T FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM (SELECT FROM (SELECT FROM T WHERE k = 2) WHERE n > 10)", where(r -> r.k == 2 && r.n > 10), 1000);
    exact("NOT IN subquery", "INSERT INTO T FROM " + sel + "WHERE k NOT IN (SELECT k FROM T WHERE n > 98)", where(r -> { Set<Integer> ks = new HashSet<>(); for (Row x : data()) if (x.n > 98) ks.add(x.k); return !ks.contains(r.k); }), 1000);
    for (boolean index : new boolean[]{false, true}) {
      String tag = (index ? " [indexed]" : " [no index]");
      String o = runCase("INSERT INTO T FROM SELECT count(*) AS id, 0 AS k, 0 AS n, 'new' AS src FROM T", index, false);
      if (cur == null) res("aggregate count(*)" + tag, "completes", "TIMEOUT"); else { res("aggregate count(*) inserts one row with the starting count" + tag, "[200/0/0]", newRows(cur)); cur.close(); }
      o = runCase("INSERT INTO T FROM SELECT k AS id, count(*) AS k, 0 AS n, 'new' AS src FROM T GROUP BY k", index, false);
      if (cur == null) res("GROUP BY k" + tag, "completes", "TIMEOUT"); else { List<String> e = new ArrayList<>(); for (int k = 0; k < 10; k++) e.add(k + "/20/0"); Collections.sort(e); res("GROUP BY k count per group = 20" + tag, e, newRows(cur)); cur.close(); }
      o = runCase("INSERT INTO T FROM SELECT DISTINCT k AS id, 0 AS k, 0 AS n, 'new' AS src FROM T", index, false);
      if (cur == null) res("DISTINCT k" + tag, "completes", "TIMEOUT"); else { res("DISTINCT k gives 10 rows" + tag, 10L, count(cur) - N); cur.close(); }
      o = runCase("INSERT INTO T FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T WHERE k = 1 UNION SELECT id + 1000 AS id, k, n, 'new' AS src FROM T WHERE k = 2", index, false);
      if (cur == null) res("UNION" + tag, "completes", "TIMEOUT"); else if (!o.equals("ok")) { System.out.println("INFO UNION form" + tag + ": " + o); cur.close(); } else { res("UNION of two index reads inserts 40 rows" + tag, 40L, count(cur) - N); cur.close(); }
    }
    // hierarchy
    for (boolean index : new boolean[]{false, true}) {
      String tag = (index ? " [indexed]" : " [no index]");
      runCase("INSERT INTO T2 FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T WHERE k < 3", index, true);
      if (cur == null) res("subtype target, supertype source WHERE k<3" + tag, "completes", "TIMEOUT"); else { res("subtype target, supertype source WHERE k<3: inserted" + tag, mk(where(r -> r.k < 3), 1000), newRows(cur)); cur.close(); }
      runCase("INSERT INTO T FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T2 WHERE k < 3", index, true);
      if (cur == null) res("supertype target, subtype source" + tag, "completes", "TIMEOUT"); else { res("supertype target, subtype source (ids%4==0 only): inserted" + tag, mk(where(r -> r.k < 3 && r.id % 4 == 0), 1000), newRows(cur)); cur.close(); }
      runCase("INSERT INTO T2 FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T2", index, true);
      if (cur == null) res("subtype from itself" + tag, "completes", "TIMEOUT"); else { res("subtype from itself: inserted" + tag, mk(where(r -> r.id % 4 == 0), 1000), newRows(cur)); cur.close(); }
      runCase("INSERT INTO T FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T WHERE k = 5", index, true);
      if (cur == null) res("supertype from supertype (T2 rows included)" + tag, "completes", "TIMEOUT"); else { res("supertype from supertype: inserted" + tag, mk(where(r -> r.k == 5), 1000), newRows(cur)); cur.close(); }
      runCase("INSERT INTO bucket:T_0 FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T WHERE k = 5", index, false);
      if (cur == null) res("bucket target" + tag, "completes", "TIMEOUT"); else { res("bucket:T_0 target: inserted" + tag, mk(where(r -> r.k == 5), 1000), newRows(cur)); cur.close(); }
    }
    // explicit transaction with earlier writes in the same transaction, and two statements in one transaction
    for (boolean index : new boolean[]{false, true}) {
      String tag = (index ? " [indexed]" : " [no index]");
      final Database d1 = fresh(index, false);
      d1.transaction(() -> {
        d1.command("sql", "INSERT INTO T SET id = 500, k = 3, n = 1, src = 'old'").close();
        d1.command("sql", "DELETE FROM T WHERE id = 3").close();
        d1.command("sql", "INSERT INTO T FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T WHERE k = 3").close();
      });
      List<Row> st = where(r -> r.k == 3 && r.id != 3); st.add(new Row(500, 3, 1));
      res("same-tx insert+delete before statement: inserted" + tag, mk(st, 1000), newRows(d1)); d1.close();
      final Database d2 = fresh(index, false);
      d2.transaction(() -> {
        d2.command("sql", "INSERT INTO T FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T WHERE k = 3").close();
        d2.command("sql", "INSERT INTO T FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T WHERE k = 3 AND src = 'new'").close();
      });
      List<String> e2 = new ArrayList<>(mk(where(r -> r.k == 3), 1000)); e2.addAll(mk(where(r -> r.k == 3), 2000)); Collections.sort(e2);
      res("two statements: second reads the first's rows once" + tag, e2, newRows(d2)); d2.close();
      // update-then-insert in one tx: starting state includes the update
      final Database d3 = fresh(index, false);
      d3.transaction(() -> { d3.command("sql", "UPDATE T SET k = 99 WHERE id < 10").close(); d3.command("sql", "INSERT INTO T FROM SELECT id + 1000 AS id, k, n, 'new' AS src FROM T WHERE k = 99").close(); });
      res("update in same tx moves rows into the range before the statement" + tag, mk(where(r -> r.id < 10).stream().map(r -> new Row(r.id, 99, r.n)).toList(), 1000), newRows(d3)); d3.close();
    }
    // vertex type with edge-bearing source
    for (boolean index : new boolean[]{false, true}) {
      String tag = (index ? " [indexed]" : " [no index]");
      DatabaseFactory f = new DatabaseFactory(base + "-v" + (caseNo++)); if (f.exists()) f.open().drop(); Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE V").close(); db.command("sql", "CREATE PROPERTY V.k INTEGER").close(); if (index) db.command("sql", "CREATE INDEX ON V (k) NOTUNIQUE").close();
      db.transaction(() -> { for (int i = 0; i < 100; i++) db.command("sql", "CREATE VERTEX V SET k = ?, src = 'old'", i % 10).close(); });
      final Database d4 = db;
      String o; try { d4.transaction(() -> d4.command("sql", "INSERT INTO V FROM SELECT k + 100 AS k, 'new' AS src FROM V WHERE k < 5").close()); o = "ok"; } catch (Throwable e) { o = "EXC " + e.getMessage(); }
      long c = ((Number) d4.query("sql", "SELECT count(*) AS c FROM V").next().getProperty("c")).longValue();
      res("vertex type self-insert WHERE k < 5" + tag + " (" + o + ")", 150L, c); d4.close();
    }
    System.out.println("SUMMARY total=" + total + " bad=" + bad);
  }
  static List<Row> top(List<Row> rows, int n) { List<Row> s = new ArrayList<>(rows); s.sort(Comparator.comparingInt((Row r) -> r.id).reversed()); return s.subList(0, Math.min(n, s.size())); }
  static List<Row> sortedBy(List<Row> rows, Comparator<Row> c, int n) { List<Row> s = new ArrayList<>(rows); s.sort(c); return s.subList(0, n); }
  // tiny predicate table for the filter list above
  static Predicate<Row> rowPred(String e) {
    return switch (e) {
      case "r.k < 5" -> r -> r.k < 5; case "r.k == 3" -> r -> r.k == 3; case "r.k == 1 || r.k == 2" -> r -> r.k == 1 || r.k == 2; case "r.k >= 2 && r.k <= 4" -> r -> r.k >= 2 && r.k <= 4; case "r.k > 7" -> r -> r.k > 7;
      case "r.id < 50" -> r -> r.id < 50; case "r.k == 3 || r.k == 4" -> r -> r.k == 3 || r.k == 4; case "r.n % 2 == 0" -> r -> r.n % 2 == 0; case "true" -> r -> true; case "r.k == 3 && r.n > 50" -> r -> r.k == 3 && r.n > 50;
      case "r.k < 5 && r.id > 20 && r.id < 120" -> r -> r.k < 5 && r.id > 20 && r.id < 120; case "r.n < 30" -> r -> r.n < 30; case "r.id >= 150" -> r -> r.id >= 150; case "r.k != 3" -> r -> r.k != 3;
      case "r.k == 1 || r.k == 2 || r.n > 90" -> r -> r.k == 1 || r.k == 2 || r.n > 90;
      default -> throw new IllegalArgumentException(e);
    };
  }
}
