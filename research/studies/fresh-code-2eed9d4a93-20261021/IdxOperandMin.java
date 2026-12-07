import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

// Each property type gets an indexed vertex type and an identical type without the index; the same query runs on both.
public class IdxOperandMin {
  static Database db;
  static String run(String lang, String q, Object x) {
    try (ResultSet rs = lang.equals("sql") ? db.query("sql", q, x) : db.query("opencypher", q, Map.of("x", x))) {
      List<String> o = new ArrayList<>(); while (rs.hasNext()) o.add(String.valueOf(rs.next().<Object>getProperty("id"))); Collections.sort(o); return "rows " + o;
    } catch (Throwable e) { Throwable r = e; while (r.getCause() != null) r = r.getCause(); return r.getClass().getSimpleName(); }
  }
  static void make(String type, Object value) {
    for (String t : new String[] { "I_" + type, "N_" + type }) { db.command("sql", "CREATE VERTEX TYPE " + t).close(); db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER").close(); db.command("sql", "CREATE PROPERTY " + t + ".p " + type).close(); }
    db.command("sql", "CREATE INDEX ON I_" + type + " (p) NOTUNIQUE").close();
    db.transaction(() -> { for (String t : new String[] { "I_" + type, "N_" + type }) { MutableVertex v = db.newVertex(t); v.set("id", 1); v.set("p", value); v.save(); } });
  }
  static void row(String section, String lang, String type, String where, Object x) {
    String shape = lang.equals("sql") ? "SELECT id FROM %s WHERE " + where : "MATCH (n:%s) WHERE " + where.replace("p", "n.p").replace("?", "$x") + " RETURN n.id AS id";
    System.out.println("RESULT " + section + " | " + lang + " | " + type + " | " + where + " | " + x.getClass().getSimpleName() + " | " + run(lang, String.format(shape, "I_" + type), x) + " | " + run(lang, String.format(shape, "N_" + type), x));
  }
  public static void main(String[] a) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    db = new DatabaseFactory(a[0]).create();
    make("BOOLEAN", true); make("DECIMAL", new BigDecimal("1.5")); make("DATE", LocalDate.of(2020, 1, 1)); make("INTEGER", 7); make("DOUBLE", 1.5);
    Object[] other = { LocalDate.of(2020, 1, 1), true, List.of(1), Map.of("a", 1) };
    for (String lang : new String[] { "sql", "opencypher" }) {
      row("A", lang, "BOOLEAN", "p = ?", LocalDate.of(2020, 1, 1)); row("A", lang, "BOOLEAN", "p = ?", List.of(1)); row("A", lang, "BOOLEAN", "p = ?", Map.of("a", 1));
      row("A", lang, "DECIMAL", "p = ?", true); row("A", lang, "DECIMAL", "p = ?", LocalDate.of(2020, 1, 1)); row("A", lang, "DECIMAL", "p = ?", List.of(1));
      row("A", lang, "DATE", "p = ?", true); row("A", lang, "DATE", "p = ?", List.of(1)); row("A", lang, "DATE", "p = ?", Map.of("a", 1));
    }
    for (Object x : other) { row("B", "sql", "INTEGER", "p > ?", x); row("B", "sql", "DOUBLE", "p > ?", x); }
    db.command("sql", "CREATE VERTEX TYPE I_C").close(); db.command("sql", "CREATE PROPERTY I_C.p INTEGER").close(); db.command("sql", "CREATE PROPERTY I_C.id INTEGER").close(); db.command("sql", "CREATE INDEX ON I_C (p) NOTUNIQUE").close();
    db.command("sql", "CREATE VERTEX TYPE N_C").close(); db.command("sql", "CREATE PROPERTY N_C.p INTEGER").close(); db.command("sql", "CREATE PROPERTY N_C.id INTEGER").close();
    db.transaction(() -> { for (String t : new String[] { "I_C", "N_C" }) for (int i = 1; i <= 3; i++) { MutableVertex v = db.newVertex(t); v.set("id", i); v.set("p", i); v.save(); } });
    for (Object x : new Object[] { "abc", true, Map.of("a", 1), 1 }) {
      String q = "MATCH (n:%s) WHERE n.p IN $x RETURN n.id AS id";
      System.out.println("RESULT C | opencypher | INTEGER | p IN $x | " + x.getClass().getSimpleName() + " | " + run("opencypher", String.format(q, "I_C"), x) + " | " + run("opencypher", String.format(q, "N_C"), x));
    }
    System.exit(0);
  }
}
