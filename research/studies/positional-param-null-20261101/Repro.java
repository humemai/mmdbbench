import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;

/**
 * REMOVE WHEN: the engine issue for a positional "?" that gets no value through the Map overload is closed, or the README here is read and dropped.
 * Engine API only (no Python). Question: does db.command("sql", "... ?", Map) bind null for the "?" when the map has no key "0"?
 * Every case: DELETE FROM T, run one statement, print what T holds (or the rows returned), or the exception.
 * Usage: java Repro <empty database directory>
 */
public class Repro {
  static Database db;
  static final List<String> verdicts = new ArrayList<>();

  static Map<String, Object> map(final Object... kv) {
    final Map<String, Object> m = new HashMap<>();
    for (int i = 0; i < kv.length; i += 2)
      m.put((String) kv[i], kv[i + 1]);
    return m;
  }

  static String oneLine(final Throwable t) {
    Throwable root = t;
    while (root.getCause() != null && root.getCause() != root)
      root = root.getCause();
    final String m = String.valueOf(root.getMessage()).replace('\n', ' ');
    return root.getClass().getSimpleName() + ": " + (m.length() > 200 ? m.substring(0, 200) + "..." : m);
  }

  /** A write: one transaction, the result drained, rolled back on any exception. Returns "ok" or "EXC ...". */
  static String write(final Callable<ResultSet> call) {
    try {
      db.begin();
      final ResultSet rs = call.call();
      if (rs != null) {
        while (rs.hasNext())
          rs.next();
        rs.close();
      }
      db.commit();
      return "ok";
    } catch (final Throwable t) {
      try {
        if (db.isTransactionActive())
          db.rollback();
      } catch (final Throwable ignore) {
      }
      return "EXC " + oneLine(t);
    }
  }

  /** What T holds: "k=1 v=<value|absent>" per row. */
  static String dump() {
    final StringBuilder sb = new StringBuilder();
    try (final ResultSet rs = db.query("sql", "SELECT FROM T ORDER BY k")) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        final Object v = r.getProperty("v");
        sb.append("[k=").append((Object) r.getProperty("k")).append(" v=")
            .append(r.hasProperty("v") ? (v == null ? "null(present)" : v + ":" + v.getClass().getSimpleName()) : "absent").append("] ");
      }
    }
    return sb.length() == 0 ? "(no rows)" : sb.toString().trim();
  }

  /** A read: the k values of the rows returned, or "EXC ...". */
  static String read(final Callable<ResultSet> call) {
    try (final ResultSet rs = call.call()) {
      final List<Object> ks = new ArrayList<>();
      while (rs.hasNext())
        ks.add(rs.next().getProperty("k"));
      return "rows k=" + ks;
    } catch (final Throwable t) {
      return "EXC " + oneLine(t);
    }
  }

  static void writeCase(final String label, final Callable<ResultSet> call) {
    write(() -> db.command("sql", "DELETE FROM T"));
    final String r = write(call);
    final String d = dump();
    System.out.println("WRITE " + label + " | call: " + r + " | T: " + d);
    verdicts.add(label + "=" + (r.startsWith("EXC") ? "refused" : d.contains("absent") || d.contains("null(present)") ? "NULL-STORED" : "bound"));
  }

  static void readCase(final String label, final Callable<ResultSet> call) {
    final String r = read(call);
    System.out.println("READ  " + label + " | " + r);
    verdicts.add(label + "=" + (r.startsWith("EXC") ? "refused" : r));
  }

  public static void main(final String[] args) throws Exception {
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    db = factory.create();
    System.out.println("INFO java=" + System.getProperty("java.version") + " engine=" + Database.class.getPackage().getImplementationVersion());
    db.begin();
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.commit();

    final String ins = "INSERT INTO T SET k = 1, v = ?";
    // A. the Map overload, no key "0" (the calls the Python bindings make for a lone dict)
    writeCase("A1 insert Map{a:1}", () -> db.command("sql", ins, map("a", 1)));
    writeCase("A2 insert Map{}", () -> db.command("sql", ins, map()));
    writeCase("A3 insert :v with Map{w:1} (named key missing)", () -> db.command("sql", "INSERT INTO T SET k = 1, v = :v", map("w", 1)));
    writeCase("A4 insert CONTENT ? with Map{a:1}", () -> db.command("sql", "INSERT INTO T CONTENT ?", map("a", 1)));
    // B. controls: how a "?" does get a value
    writeCase("B1 insert Map{\"0\":7} (key 0 is the positional slot)", () -> db.command("sql", ins, map("0", 7)));
    writeCase("B2 insert positional 1 (Object...)", () -> db.command("sql", ins, 1));
    writeCase("B3 insert positional Object[]{Map{a:1}} (a map as the value)", () -> db.command("sql", ins, new Object[] { map("a", 1) }));
    writeCase("B4 insert Object[0] (zero values, one ?)", () -> db.command("sql", ins, new Object[0]));
    writeCase("B5 insert with no parameter argument at all", () -> db.command("sql", ins));
    writeCase("B6 insert positional null", () -> db.command("sql", ins, new Object[] { null }));

    // C. reads: rows k=1 v=1, k=2 (v absent), k=3 v=2
    write(() -> db.command("sql", "DELETE FROM T"));
    write(() -> db.command("sql", "INSERT INTO T SET k = 1, v = 1"));
    write(() -> db.command("sql", "INSERT INTO T SET k = 2"));
    write(() -> db.command("sql", "INSERT INTO T SET k = 3, v = 2"));
    System.out.println("SEED T: " + dump());
    final String sel = "SELECT FROM T WHERE v = ? ORDER BY k";
    readCase("C1 query Map{x:1}", () -> db.query("sql", sel, map("x", 1)));
    readCase("C2 query Map{}", () -> db.query("sql", sel, map()));
    readCase("C3 query Map{\"0\":1}", () -> db.query("sql", sel, map("0", 1)));
    readCase("C4 query positional 1 (control, expect k=[1])", () -> db.query("sql", sel, 1));
    readCase("C5 query Object[0]", () -> db.query("sql", sel, new Object[0]));
    readCase("C6 query positional null (what a NULL bind matches)", () -> db.query("sql", sel, new Object[] { null }));
    readCase("C7 command Map{x:1} (same SELECT through command)", () -> db.command("sql", sel, map("x", 1)));
    readCase("C8 query :x with Map{y:1} (named key missing)", () -> db.query("sql", "SELECT FROM T WHERE v = :x ORDER BY k", map("y", 1)));

    // D. openCypher has no "?"; a missing $x with the Map overload
    readCase("D1 cypher RETURN $x with Map{}", () -> db.query("opencypher", "RETURN $x AS k", map()));
    readCase("D2 cypher RETURN $x with Map{y:1}", () -> db.query("opencypher", "RETURN $x AS k", map("y", 1)));

    db.close();
    factory.close();
    final String a1 = verdicts.get(0).substring(verdicts.get(0).indexOf('=') + 1);
    final String b2 = verdicts.get(5).substring(verdicts.get(5).indexOf('=') + 1);
    final String verdict = a1.equals("NULL-STORED") && b2.equals("bound") ? "REPRODUCED" : a1.equals("refused") ? "NOT-REPRODUCED" : "INCONCLUSIVE";
    System.out.println("RESULT posparam " + verdict + " | A1=" + a1 + " B2(control)=" + b2 + " | " + String.join("; ", verdicts));
  }
}
