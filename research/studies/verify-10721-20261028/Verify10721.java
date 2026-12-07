// Verification of ArcadeData/arcadedb#10721 (fixed by #10798, merge f8ae3a8e7f): SQL checks positional values against the `?` placeholders before running.
// Runs the cases of the issue table through the Java API (Database.query/command with an explicit Object[]); prints one CHECK line per expectation, exits 1 on any FAIL.
// NEW expected behaviour: a count mismatch raises an error naming both counts; ONE List or array for `IN ?` matches its elements; an exact count gives the right rows; named parameters are unaffected.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

public class Verify10721 {
  static int fails = 0;
  static Database db;

  static void out(boolean ok, String what, Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok) fails++;
  }

  static long rows(String q, Object... args) {
    try (ResultSet rs = db.query("sql", q, args)) {
      return rs.stream().count();
    }
  }

  /** Expect an error whose message names both counts (values given, placeholders in the statement). */
  static void expectError(String what, String q, int values, int placeholders, Object... args) {
    try {
      final long n = rows(q, args);
      out(false, what + ": error naming counts " + values + " and " + placeholders, "no error, " + n + " rows");
    } catch (Throwable t) {
      final String m = String.valueOf(t.getMessage());
      final boolean names = Pattern.compile("\\b" + values + "\\b").matcher(m).find() && Pattern.compile("\\b" + placeholders + "\\b").matcher(m).find();
      out(names, what + ": error naming counts " + values + " and " + placeholders, t.getClass().getSimpleName() + ": " + m.replace('\n', ' '));
    }
  }

  static void expectRows(String what, long want, String q, Object... args) {
    try {
      final long n = rows(q, args);
      out(n == want, what + ": " + want + " rows", n + " rows");
    } catch (Throwable t) {
      out(false, what + ": " + want + " rows", t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' '));
    }
  }

  interface Call { ResultSet run() throws Throwable; }

  static void info(String what, Call c) {
    try (ResultSet rs = c.run()) {
      System.out.println("INFO " + what + " -> " + rs.stream().count() + " rows");
    } catch (Throwable t) {
      System.out.println("INFO " + what + " -> " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' '));
    }
  }

  static long hits() {
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM V WHERE hit = true")) {
      return ((Number) rs.next().getProperty("c")).longValue();
    }
  }

  public static void main(String[] a) {
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists()) f.open().drop();
      db = f.create();
      db.command("sql", "CREATE VERTEX TYPE V");
      db.transaction(() -> {
        for (int k = 0; k < 3; k++) db.command("sql", "CREATE VERTEX V SET k = ?", k);
      });
      final List<RID> rids = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT @rid AS r FROM V ORDER BY k")) {
        while (rs.hasNext()) rids.add(rs.next().getProperty("r"));
      }
      final RID r0 = rids.get(0), r1 = rids.get(1);
      System.out.println("INFO rids " + rids + " java=" + System.getProperty("java.version"));

      // surplus values
      expectError("k = ? with [0, 1]", "SELECT FROM V WHERE k = ?", 2, 1, new Object[] { 0, 1 });
      expectError("k = ? with [1, 0]", "SELECT FROM V WHERE k = ?", 2, 1, new Object[] { 1, 0 });
      expectError("@rid IN ? with the spread [a, b]", "SELECT FROM V WHERE @rid IN ?", 2, 1, new Object[] { r0, r1 });
      expectError("no placeholder with one value", "SELECT FROM V", 1, 0, new Object[] { 1 });
      // missing values
      expectError("k = ? AND k < ? with [1]", "SELECT FROM V WHERE k = ? AND k < ?", 1, 2, new Object[] { 1 });
      expectError("k = ? OR k = ? with [1]", "SELECT FROM V WHERE k = ? OR k = ?", 1, 2, new Object[] { 1 });
      // UPDATE with a surplus value: error, and nothing is written
      try {
        db.transaction(() -> db.command("sql", "UPDATE V SET hit = true WHERE k = ?", new Object[] { 0, 1 }).close());
        out(false, "UPDATE ... WHERE k = ? with [0, 1]: error naming counts 2 and 1", "no error, hits=" + hits());
      } catch (Throwable t) {
        final String m = String.valueOf(t.getMessage());
        final boolean names = Pattern.compile("\\b2\\b").matcher(m).find() && Pattern.compile("\\b1\\b").matcher(m).find();
        out(names, "UPDATE ... WHERE k = ? with [0, 1]: error naming counts 2 and 1", t.getClass().getSimpleName() + ": " + m.replace('\n', ' '));
      }
      out(hits() == 0, "UPDATE with a surplus value wrote nothing (still 0 hits)", hits() + " hits");

      // one list or array for IN ?
      expectRows("@rid IN ? with ONE List", 2, "SELECT FROM V WHERE @rid IN ?", new Object[] { List.of(r0, r1) });
      expectRows("@rid IN ? with ONE RID[]", 2, "SELECT FROM V WHERE @rid IN ?", new Object[] { new RID[] { r0, r1 } });
      expectRows("@rid IN ? with ONE Object[]", 2, "SELECT FROM V WHERE @rid IN ?", new Object[] { new Object[] { r0, r1 } });
      expectRows("k IN ? with ONE List<Integer>", 2, "SELECT FROM V WHERE k IN ?", new Object[] { List.of(0, 1) });
      expectRows("k IN ? with ONE Integer[]", 2, "SELECT FROM V WHERE k IN ?", new Object[] { new Integer[] { 0, 1 } });
      try {
        System.out.println("INFO k IN ? with ONE int[] -> " + rows("SELECT FROM V WHERE k IN ?", new Object[] { new int[] { 0, 1 } }) + " rows (not a CHECK, primitive arrays are not in the issue)");
      } catch (Throwable t) {
        System.out.println("INFO k IN ? with ONE int[] -> " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' '));
      }

      // exact counts
      expectRows("no placeholder, no value", 3, "SELECT FROM V");
      expectRows("k = ? with [1]", 1, "SELECT FROM V WHERE k = ?", new Object[] { 1 });
      expectRows("k = ? AND k < ? with [1, 2]", 1, "SELECT FROM V WHERE k = ? AND k < ?", new Object[] { 1, 2 });
      expectRows("k = ? OR k = ? with [0, 2]", 2, "SELECT FROM V WHERE k = ? OR k = ?", new Object[] { 0, 2 });
      expectRows("k = ? with one explicit null", 0, "SELECT FROM V WHERE k = ?", new Object[] { null });
      try {
        final long[] c = new long[1];
        db.transaction(() -> {
          try (ResultSet rs = db.command("sql", "UPDATE V SET hit = true WHERE k = ?", new Object[] { 0 })) {
            c[0] = ((Number) rs.next().getProperty("count")).longValue();
          }
        });
        out(c[0] == 1 && hits() == 1, "UPDATE ... WHERE k = ? with [0]: count 1", "count " + c[0] + ", hits " + hits());
      } catch (Throwable t) {
        out(false, "UPDATE ... WHERE k = ? with [0]: count 1", t.getClass().getSimpleName() + ": " + t.getMessage());
      }

      // a "?" inside a string literal is not a placeholder
      expectRows("k = ? AND '?' = '?' with [1]", 1, "SELECT FROM V WHERE k = ? AND '?' = '?'", new Object[] { 1 });
      // INFO probes (not CHECKs): forms the bindings' own tests use; they show what the engine does with them
      info("sqlscript, two ? with [0, 2]", () -> db.command("sqlscript", "SELECT FROM V WHERE k = ? OR k = ?;", new Object[] { 0, 2 }));
      info("sqlscript, two ? with [0]", () -> db.command("sqlscript", "SELECT FROM V WHERE k = ? OR k = ?;", new Object[] { 0 }));
      info(":sku named in text with ONE positional value [1]", () -> db.query("sql", "SELECT FROM V WHERE k = :sku", new Object[] { 1 }));
      info(":a and :b named in text with TWO positional values [0, 2]", () -> db.query("sql", "SELECT FROM V WHERE k = :a OR k = :b", new Object[] { 0, 2 }));
      info("$1 and $2 in text with TWO positional values [0, 1]", () -> db.query("sql", "SELECT FROM V WHERE k = $1 OR k = $2", new Object[] { 0, 1 }));
      info("one ? with ZERO values (empty varargs)", () -> db.query("sql", "SELECT FROM V WHERE k = ?", new Object[0]));
      info("one ? with NO varargs at all", () -> db.query("sql", "SELECT FROM V WHERE k = ?"));
      info("one ? with a Map as the only value (named form)", () -> db.query("sql", "SELECT FROM V WHERE k = ?", Map.of("k", 1)));

      // named parameters are not affected
      try (ResultSet rs = db.query("sql", "SELECT FROM V WHERE k = :k", Map.of("k", 1))) {
        final long n = rs.stream().count();
        out(n == 1, "named parameter :k with a map: 1 row", n + " rows");
      } catch (Throwable t) {
        out(false, "named parameter :k with a map: 1 row", t.getClass().getSimpleName() + ": " + t.getMessage());
      }
      db.close();
    }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version"));
    System.exit(fails == 0 ? 0 : 1);
  }
}
