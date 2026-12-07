// REMOVE WHEN: the SQL write candidates of 2026-10-17 are filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.util.*;
import java.util.concurrent.*;

/**
 * SqlWriteCandidates DIR: each case on a fresh database: DDL, starting rows, then ONE statement inside db.transaction(...);
 * prints the outcome and every row of T afterwards (ordered by id). Case "caught" catches the statement's error inside the
 * transaction and commits.
 */
public class SqlWriteCandidates {
  static String rows(Database db) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "SELECT FROM T ORDER BY id")) {
      while (rs.hasNext()) { final var r = rs.next(); final Map<String, Object> m = new TreeMap<>(); for (String p : r.getPropertyNames()) if (!p.startsWith("@")) m.put(p, r.getProperty(p)); out.add(m.toString()); }
    }
    return out.toString();
  }

  static void run(String dir, String name, String ddl, String setup, String q, boolean catchInside) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(new File(dir, name).getPath());
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    for (String s : ddl.split("; ")) db.command("sql", s).close();
    if (!setup.isEmpty()) db.transaction(() -> { for (String s : setup.split("; ")) db.command("sql", s).close(); });
    final ExecutorService ex = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    final Future<String> fut = ex.submit(() -> {
      final String[] caught = { null };
      try {
        db.transaction(() -> {
          try { db.command("sql", q).close(); }
          catch (RuntimeException e) { if (!catchInside) throw e; caught[0] = e.getClass().getSimpleName(); }
        });
        return caught[0] == null ? "ok" : "error " + caught[0] + " caught inside the transaction, which then committed";
      } catch (Exception e) { return "error " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0].replaceAll("#\\d+:\\d+", "#R").replaceAll("'[A-Z]_\\d+_\\d+'", "'<index>'"); }
    });
    String outcome;
    try { outcome = fut.get(15, TimeUnit.SECONDS); } catch (TimeoutException e) { outcome = "NO ANSWER AFTER 15 s"; }
    if (outcome.startsWith("NO ANSWER")) { System.out.println("RESULT " + name + " | " + q + " | " + outcome + " | (rows not read: the statement is still running)"); System.exit(0); }
    System.out.println("RESULT " + name + " | " + q + " | " + outcome + " | rows " + rows(db));
    db.drop();
  }

  public static void main(String[] a) throws Exception {
    final String T = "CREATE DOCUMENT TYPE T; CREATE PROPERTY T.id LONG; CREATE PROPERTY T.a INTEGER; CREATE PROPERTY T.b INTEGER; CREATE PROPERTY T.c INTEGER; CREATE PROPERTY T.s STRING";
    run(a[0], "set-swap", T, "INSERT INTO T SET id = 1, a = 1, b = 2", "UPDATE T SET a = b, b = a", false);
    run(a[0], "set-order", T, "INSERT INTO T SET id = 1, a = 1, b = 2", "UPDATE T SET b = 7, a = b", false);
    run(a[0], "default-explicit-null", "CREATE DOCUMENT TYPE T; CREATE PROPERTY T.id LONG; CREATE PROPERTY T.df INTEGER (default 7)", "", "INSERT INTO T SET id = 1, df = null", false);
    run(a[0], "default-omitted", "CREATE DOCUMENT TYPE T; CREATE PROPERTY T.id LONG; CREATE PROPERTY T.df INTEGER (default 7)", "", "INSERT INTO T SET id = 1", false);
    run(a[0], "replace-on-null", T, "INSERT INTO T SET id = 1", "UPDATE T SET s = s.replace('a', 'b')", false);
    run(a[0], "length-on-null", T, "INSERT INTO T SET id = 1", "UPDATE T SET c = s.length()", false);
    run(a[0], "upper-on-null", T, "INSERT INTO T SET id = 1", "UPDATE T SET s = s.toUpperCase()", false);
    run(a[0], "insert-select-or", T, "INSERT INTO T SET id = 1, a = 3, b = 4", "INSERT INTO T FROM SELECT id + 100 AS id, a, b FROM T WHERE a = 3 OR b = 4", false);
    run(a[0], "insert-select-plain", T, "INSERT INTO T SET id = 1, a = 3, b = 4", "INSERT INTO T FROM SELECT id + 100 AS id, a, b FROM T WHERE a = 3", false);
    run(a[0], "unique-caught", "CREATE DOCUMENT TYPE T; CREATE PROPERTY T.id LONG; CREATE PROPERTY T.k INTEGER; CREATE INDEX ON T (k) UNIQUE", "", "INSERT INTO T (id, k) VALUES (30, 23), (31, 23)", true);
    run(a[0], "insert-select-range-no-index", T, "INSERT INTO T SET id = 4, a = 1; INSERT INTO T SET id = 5, a = 1; INSERT INTO T SET id = 6, a = 1", "INSERT INTO T FROM SELECT id + 100 AS id, a FROM T WHERE id >= 4", false);
    run(a[0], "insert-select-index-scan", T + "; CREATE INDEX ON T (id) NOTUNIQUE", "INSERT INTO T SET id = 4, a = 1; INSERT INTO T SET id = 5, a = 1; INSERT INTO T SET id = 6, a = 1", "INSERT INTO T FROM SELECT id + 100 AS id, a FROM T WHERE id >= 4", false);
    System.exit(0);
  }
}
