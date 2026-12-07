// REMOVE WHEN: see run.sh. IdxOperand: an equality / IN / range on an indexed property with an operand the property type cannot hold, next to the same data in an unindexed twin; SQL and Cypher.
// Prints, for every case whose indexed answer is an exception, the unindexed answer, the exception message and its first engine frame. args: dbdir
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

public class IdxOperand {
  static Database db;
  static String run(String lang, String q, Object x, boolean trace) {
    try (ResultSet rs = db.query(lang, q, x == NONE ? new Object[0] : new Object[]{x})) { List<String> o = new ArrayList<>(); while (rs.hasNext()) o.add(String.valueOf(rs.next().<Object>getProperty("id"))); Collections.sort(o); return "rows " + o; }
    catch (Throwable e) { Throwable r = e; while (r.getCause() != null) r = r.getCause(); String fr = ""; for (StackTraceElement s : r.getStackTrace()) if (s.getClassName().startsWith("com.arcadedb")) { fr = s.getClassName().replace("com.arcadedb.", "") + "." + s.getMethodName() + ":" + s.getLineNumber(); break; }
      return "ERROR " + r.getClass().getSimpleName() + ": " + String.valueOf(r.getMessage()).split("\n")[0].replaceAll("#\\d+:\\d+", "#R") + " @ " + fr; }
  }
  static final Object NONE = new Object();
  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    DatabaseFactory f = new DatabaseFactory(a[0]); db = f.create();
    Object[][] types = {
      {"BOOLEAN", true}, {"DECIMAL", new BigDecimal("1.5")}, {"DATE", LocalDate.of(2020, 1, 1)}, {"DATETIME", LocalDateTime.of(2020, 1, 1, 12, 0)}, {"INTEGER", 7}, {"LONG", 7L}, {"DOUBLE", 1.5}, {"STRING", "abc"}};
    Object[] ops = {true, "abc", "true", 1, 1.5, new BigDecimal("1.5"), LocalDate.of(2020, 1, 1), LocalDateTime.of(2020, 1, 1, 12, 0), List.of(1), Map.of("a", 1), new byte[]{1}};
    int total = 0, errs = 0;
    Set<String> seen = new TreeSet<>();
    for (Object[] t : types) {
      String T = (String) t[0], ti = "I_" + T, tn = "N_" + T;
      for (String ty : new String[]{ti, tn}) { db.command("sql", "CREATE VERTEX TYPE " + ty).close(); db.command("sql", "CREATE PROPERTY " + ty + ".id INTEGER").close(); db.command("sql", "CREATE PROPERTY " + ty + ".p " + T).close(); }
      db.command("sql", "CREATE INDEX ON " + ti + " (p) NOTUNIQUE").close();
      db.transaction(() -> { for (String ty : new String[]{ti, tn}) { MutableVertex v = db.newVertex(ty); v.set("id", 1); v.set("p", t[1]); v.save(); } });
      for (Object op : ops) {
        String[][] qs = {{"opencypher", "MATCH (n:%s) WHERE n.p = $x RETURN n.id AS id", "x"}, {"opencypher", "MATCH (n:%s) WHERE n.p IN [$x] RETURN n.id AS id", "x"}, {"opencypher", "MATCH (n:%s) WHERE n.p > $x RETURN n.id AS id", "x"}, {"sql", "SELECT id FROM %s WHERE p = ?", ""}, {"sql", "SELECT id FROM %s WHERE p IN [?]", ""}, {"sql", "SELECT id FROM %s WHERE p > ?", ""}};
        for (String[] q : qs) {
          Object[] args = q[2].isEmpty() ? new Object[]{op} : null;
          String r1, r2;
          if (q[2].isEmpty()) { r1 = run(q[0], String.format(q[1], ti), op, false); r2 = run(q[0], String.format(q[1], tn), op, false); }
          else { r1 = runNamed(q[1].formatted(ti), op); r2 = runNamed(q[1].formatted(tn), op); }
          total++;
          if (!r1.equals(r2)) { errs++; String key = T + " | " + q[0] + " | " + q[1].replace("%s", "T").substring(q[1].indexOf("WHERE")) + " | operand " + op.getClass().getSimpleName() + "\n    indexed: " + r1 + "\n    plain  : " + r2; System.out.println("RESULT DIFF " + key); }
        }
      }
    }
    System.out.println("RESULT TOTAL cases=" + total + " diff=" + errs);
    db.close(); System.exit(0);
  }
  static String runNamed(String q, Object x) {
    try (ResultSet rs = db.query("opencypher", q, Map.of("x", x))) { List<String> o = new ArrayList<>(); while (rs.hasNext()) o.add(String.valueOf(rs.next().<Object>getProperty("id"))); Collections.sort(o); return "rows " + o; }
    catch (Throwable e) { Throwable r = e; while (r.getCause() != null) r = r.getCause(); String fr = ""; for (StackTraceElement s : r.getStackTrace()) if (s.getClassName().startsWith("com.arcadedb")) { fr = s.getClassName().replace("com.arcadedb.", "") + "." + s.getMethodName() + ":" + s.getLineNumber(); break; }
      return "ERROR " + r.getClass().getSimpleName() + ": " + String.valueOf(r.getMessage()).split("\n")[0].replaceAll("#\\d+:\\d+", "#R") + " @ " + fr; }
  }
}
