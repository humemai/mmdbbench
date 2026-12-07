import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.*;
import java.time.*;
import java.util.*;

/**
 * Index vs scan differential across property types and operand types. Each case gets its own vertex type with an indexed
 * property a and an unindexed twin b, one record holding the stored value in both and one decoy holding another value.
 * Every operand is looked up with =, with the closed range >= AND <=, and with IN [..], through SQL on a and on b, and
 * through Cypher on a and on b. A row where the index and the scan count differently is printed; so is one where SQL
 * and Cypher differ on the scan.
 *
 *   java IndexScanMatrix <dbDir>
 */
public class IndexScanMatrix {
  record Case(String type, Object stored, Object decoy, Object[] operands) {
  }

  static final boolean COMPOSITE = Boolean.getBoolean("composite");

  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", tz " + TimeZone.getDefault().getID() + ", index " + System.getProperty("kind", "NOTUNIQUE") + (COMPOSITE ? " on (g, a)" : ""));
    final LocalDate day = LocalDate.of(2026, 10, 1);
    final LocalDateTime ms = LocalDateTime.of(2026, 10, 1, 12, 34, 56, 789_000_000);
    final LocalDateTime us = LocalDateTime.of(2026, 10, 1, 12, 34, 56, 789_123_000);
    final long msEpoch = ms.toInstant(ZoneOffset.UTC).toEpochMilli();
    final Object[] seven = { (byte) 7, (short) 7, 7, 7L, 7f, 7.0, new BigDecimal("7"), new BigDecimal("7.0"), "7", "7.0" };
    final List<Case> cases = List.of(
        new Case("SHORT", (short) 7, (short) 8, seven),
        new Case("INTEGER", 7, 8, seven),
        new Case("LONG", 7L, 8L, seven),
        new Case("LONG", 9007199254740993L, 9007199254740992L,
            new Object[] { 9007199254740993L, new BigDecimal("9007199254740993"), "9007199254740993", 9007199254740992.0, 9.007199254740993E15 }),
        new Case("FLOAT", 7f, 8f, seven),
        new Case("DOUBLE", 7.0, 8.0, seven),
        new Case("DECIMAL", new BigDecimal("7"), new BigDecimal("8"), seven),
        new Case("FLOAT", 0.1f, 0.2f, new Object[] { 0.1f, 0.1, (double) 0.1f, new BigDecimal("0.1"), new BigDecimal(0.1f), "0.1" }),
        new Case("DOUBLE", 0.1, 0.2, new Object[] { 0.1f, 0.1, (double) 0.1f, new BigDecimal("0.1"), new BigDecimal(0.1), "0.1" }),
        new Case("DECIMAL", new BigDecimal("0.1"), new BigDecimal("0.2"), new Object[] { 0.1f, 0.1, new BigDecimal("0.1"), new BigDecimal("0.10"), "0.1" }),
        new Case("STRING", "7", "8", new Object[] { 7, 7L, 7.0, new BigDecimal("7"), "7" }),
        new Case("BOOLEAN", true, false, new Object[] { true, "true", 1 }),
        new Case("DATE", day, day.plusDays(1),
            new Object[] { day, day.atStartOfDay(), java.sql.Date.valueOf(day), Date.from(day.atStartOfDay(ZoneOffset.UTC).toInstant()),
                day.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli(), "2026-10-01" }),
        new Case("DATETIME", ms, ms.plusSeconds(1),
            new Object[] { ms, Date.from(ms.toInstant(ZoneOffset.UTC)), ms.toInstant(ZoneOffset.UTC), msEpoch, ms.atZone(ZoneOffset.UTC), "2026-10-01 12:34:56.789" }),
        new Case("DATETIME_MICROS", us, us.plusSeconds(1),
            new Object[] { us, us.toInstant(ZoneOffset.UTC), us.atZone(ZoneOffset.UTC), Date.from(ms.toInstant(ZoneOffset.UTC)), "2026-10-01 12:34:56.789123" }));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    int lookups = 0, idxScan = 0, sqlCypher = 0;
    try (Database db = factory.create()) {
      for (int c = 0; c < cases.size(); c++) {
        final Case k = cases.get(c);
        final String t = "C" + c;
        db.command("sql", "CREATE VERTEX TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".a " + k.type);
        db.command("sql", "CREATE PROPERTY " + t + ".b " + k.type);
        db.command("sql", "CREATE PROPERTY " + t + ".g STRING");
        // -Dkind=NOTUNIQUE_HASH: the same lookups against a hash index; -Dcomposite=true: the index is on (g, a), every
        // lookup adds g = 'g'
        db.command("sql", "CREATE INDEX ON " + t + (COMPOSITE ? " (g, a) " : " (a) ") + System.getProperty("kind", "NOTUNIQUE"));
        db.transaction(() -> {
          db.newVertex(t).set("g", "g", "a", k.stored, "b", k.stored).save();
          db.newVertex(t).set("g", "g", "a", k.decoy, "b", k.decoy).save();
        });
        for (Object op : k.operands) {
          for (String form : new String[] { "=", "range", "in" }) {
            final int sa = sql(db, t, "a", form, op), sb = sql(db, t, "b", form, op);
            final int ca = cypher(db, t, "a", form, op), cb = cypher(db, t, "b", form, op);
            lookups++;
            final boolean d1 = sa != sb, d2 = sb != cb;
            if (d1)
              idxScan++;
            if (d2)
              sqlCypher++;
            // -Dinline=true: Cypher's inline property map {a: $v} against WHERE n.a = $v, with and without the index
            if (form.equals("=") && Boolean.getBoolean("inline")) {
              final int ia = cypherInline(db, t, "a", op), ib = cypherInline(db, t, "b", op);
              if (ia != ca || ib != cb)
                System.out.printf("RESULT INLINE %-15s stored %-28s operand %-14s %-28s inline index %2d scan %2d | WHERE index %2d scan %2d%n", k.type, show(k.stored),
                    op.getClass().getSimpleName(), show(op), ia, ib, ca, cb);
            }
            if (d1 || d2 || Boolean.getBoolean("all"))
              System.out.printf("RESULT %-15s stored %-28s operand %-14s %-28s %-5s SQL index %2d scan %2d | Cypher index %2d scan %2d %s%n", k.type,
                  show(k.stored), op.getClass().getSimpleName(), show(op), form, sa, sb, ca, cb, (d1 ? "INDEX!=SCAN " : "") + (d2 ? "SQL!=CYPHER" : ""));
          }
        }
      }
    }
    System.out.printf("RESULT %d lookups: index and scan differ on %d, SQL and Cypher scans differ on %d%n", lookups, idxScan, sqlCypher);
  }

  static String show(Object o) {
    return String.valueOf(o).length() > 28 ? String.valueOf(o).substring(0, 28) : String.valueOf(o);
  }

  static int sql(Database db, String t, String p, String form, Object op) {
    final String w = switch (form) {
      case "=" -> p + " = ?";
      case "range" -> p + " >= ? AND " + p + " <= ?";
      default -> p + " IN [?]";
    };
    final Object[] args = form.equals("range") ? new Object[] { op, op } : new Object[] { op };
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM " + t + " WHERE " + (COMPOSITE ? "g = 'g' AND " : "") + w, args)) {
      return rs.next().<Number>getProperty("n").intValue();
    } catch (Exception e) {
      if (Boolean.getBoolean("why"))
        System.out.println("RESULT   sql " + t + "." + p + " " + form + " " + op.getClass().getSimpleName() + ": " + e.getClass().getSimpleName() + ": "
            + String.valueOf(e.getMessage()).split("\n")[0]);
      return -1;
    }
  }

  static int cypherInline(Database db, String t, String p, Object op) {
    try (ResultSet rs = db.query("opencypher", "MATCH (n:" + t + " {" + (COMPOSITE ? "g: 'g', " : "") + p + ": $v}) RETURN count(n) AS n", Map.of("v", op))) {
      return rs.next().<Number>getProperty("n").intValue();
    } catch (Exception e) {
      return -1;
    }
  }

  static int cypher(Database db, String t, String p, String form, Object op) {
    final String w = switch (form) {
      case "=" -> "n." + p + " = $v";
      case "range" -> "n." + p + " >= $v AND n." + p + " <= $v";
      default -> "n." + p + " IN [$v]";
    };
    try (ResultSet rs = db.query("opencypher", "MATCH (n:" + t + ") WHERE " + (COMPOSITE ? "n.g = 'g' AND " : "") + w + " RETURN count(n) AS n", Map.of("v", op))) {
      return rs.next().<Number>getProperty("n").intValue();
    } catch (Exception e) {
      if (Boolean.getBoolean("why"))
        System.out.println("RESULT   cypher " + t + "." + p + " " + form + " " + op.getClass().getSimpleName() + ": " + e.getClass().getSimpleName() + ": "
            + String.valueOf(e.getMessage()).split("\n")[0]);
      return -1;
    }
  }
}
