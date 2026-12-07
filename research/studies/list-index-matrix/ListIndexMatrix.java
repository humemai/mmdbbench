import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

/**
 * List lookups with and without a BY ITEM index. Per case a vertex type with list property a (indexed BY ITEM) and its
 * unindexed twin b, one record holding a list with the stored item and one decoy. Each operand is looked up with
 * CONTAINS, CONTAINSANY [?], ? IN a, and Cypher $v IN n.a; the indexed and unindexed answers are compared.
 *
 *   java ListIndexMatrix <dbDir>
 */
public class ListIndexMatrix {
  record Case(String ofType, Object stored, Object decoy, Object[] operands) {
  }

  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final Object[] seven = { 7, 7L, 7.0, new BigDecimal("7"), new BigDecimal("7.0"), "7" };
    final LocalDateTime ms = LocalDateTime.of(2026, 10, 1, 12, 34, 56, 789_000_000);
    final List<Case> cases = List.of(
        new Case("INTEGER", 7, 8, seven), new Case("LONG", 7L, 8L, seven), new Case("DOUBLE", 7.0, 8.0, seven),
        new Case("FLOAT", 0.1f, 0.2f, new Object[] { 0.1f, 0.1, (double) 0.1f, "0.1" }),
        new Case("DECIMAL", new BigDecimal("19.90"), new BigDecimal("8"), new Object[] { new BigDecimal("19.9"), new BigDecimal("19.90"), 19.9, "19.9" }),
        new Case("STRING", "x", "y", new Object[] { "x", "X" }),
        new Case("DATETIME", ms, ms.plusSeconds(1), new Object[] { ms, ms.toInstant(ZoneOffset.UTC), Date.from(ms.toInstant(ZoneOffset.UTC)) }),
        new Case("BOOLEAN", true, false, new Object[] { true, "true" }));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    int lookups = 0, differ = 0;
    try (Database db = f.create()) {
      for (int c = 0; c < cases.size(); c++) {
        final Case k = cases.get(c);
        final String t = "L" + c;
        db.command("sql", "CREATE VERTEX TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".a LIST OF " + k.ofType);
        db.command("sql", "CREATE PROPERTY " + t + ".b LIST OF " + k.ofType);
        db.command("sql", "CREATE INDEX ON " + t + " (a BY ITEM) NOTUNIQUE");
        db.transaction(() -> {
          db.newVertex(t).set("a", new ArrayList<>(List.of(k.stored)), "b", new ArrayList<>(List.of(k.stored))).save();
          db.newVertex(t).set("a", new ArrayList<>(List.of(k.decoy)), "b", new ArrayList<>(List.of(k.decoy))).save();
        });
        for (Object op : k.operands) {
          for (String form : new String[] { "CONTAINS", "CONTAINSANY", "IN", "cypher IN" }) {
            final int ra = run(db, t, "a", form, op), rb = run(db, t, "b", form, op);
            lookups++;
            if (ra != rb)
              differ++;
            if (ra != rb || Boolean.getBoolean("all"))
              System.out.printf("RESULT LIST OF %-9s stored [%s] operand %-14s %-24s %-12s indexed %2d, not %2d%s%n", k.ofType, k.stored,
                  op.getClass().getSimpleName(), op, form, ra, rb, ra != rb ? "   <-- differ" : "");
          }
        }
      }
    }
    System.out.printf("RESULT %d lookups, %d differ with and without the BY ITEM index%n", lookups, differ);
  }

  static int run(Database db, String t, String p, String form, Object op) {
    final String q = switch (form) {
      case "CONTAINS" -> "SELECT count(*) AS n FROM " + t + " WHERE " + p + " CONTAINS ?";
      case "CONTAINSANY" -> "SELECT count(*) AS n FROM " + t + " WHERE " + p + " CONTAINSANY [?]";
      case "IN" -> "SELECT count(*) AS n FROM " + t + " WHERE ? IN " + p;
      default -> "MATCH (n:" + t + ") WHERE $v IN n." + p + " RETURN count(n) AS n";
    };
    try (ResultSet rs = form.startsWith("cypher") ? db.query("opencypher", q, Map.of("v", op)) : db.query("sql", q, op)) {
      return rs.next().<Number>getProperty("n").intValue();
    } catch (Exception e) {
      if (Boolean.getBoolean("why"))
        System.out.println("RESULT   " + t + "." + p + " " + form + " " + op.getClass().getSimpleName() + ": " + e.getClass().getSimpleName() + ": "
            + String.valueOf(e.getMessage()).split("\n")[0]);
      return -1;
    }
  }
}
