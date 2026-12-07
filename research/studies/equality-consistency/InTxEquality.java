import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

/**
 * Index vs scan equality INSIDE the writing transaction, where an index lookup merges the committed index with the
 * transaction's own index changes. For DECIMAL, DATETIME and BOOLEAN (#8885, #8886, #8887), on each index kind: an
 * indexed property a and an unindexed twin b hold the same value; every spelling of the value is looked up through a
 * and through b, SQL and Cypher, in four states:
 *   insert : the record inserted in this transaction, not committed
 *   update : committed, then updated to another value in this transaction (old spellings must find 0, new must find 1)
 *   delete : committed, then deleted in this transaction (every spelling must find 0)
 *   commit : committed, outside any transaction
 * A line is printed for each lookup where the index and the twin disagree. Then, for UNIQUE and UNIQUE_HASH, two
 * spellings of one value inserted in ONE transaction: accepted or refused (across two transactions both refuse).
 *
 *   java InTxEquality <dbDir>
 */
public class InTxEquality {
  record Case(String name, String type, Object stored, Object updated, Object[] oldSpellings, Object[] newSpellings) {}

  static int lookups = 0, differ = 0;

  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final LocalDateTime ldt = LocalDateTime.of(2026, 10, 1, 12, 34, 56, 789_000_000);
    final Instant inst = ldt.toInstant(ZoneOffset.UTC);
    final LocalDateTime ldt2 = LocalDateTime.of(2026, 10, 2, 0, 0, 0);
    final Case[] cases = {
        new Case("decimal", "DECIMAL", new BigDecimal("19.9"), new BigDecimal("25.5"),
            new Object[] { new BigDecimal("19.9"), new BigDecimal("19.90"), new BigDecimal("19.900") },
            new Object[] { new BigDecimal("25.5"), new BigDecimal("25.50") }),
        new Case("datetime", "DATETIME", ldt, ldt2,
            new Object[] { ldt, inst, inst.atZone(ZoneId.of("Asia/Seoul")), new Date(inst.toEpochMilli()), inst.toEpochMilli() },
            new Object[] { ldt2, ldt2.toInstant(ZoneOffset.UTC), ldt2.toInstant(ZoneOffset.UTC).atZone(ZoneId.of("America/New_York")) }),
        new Case("boolean", "BOOLEAN", true, false, new Object[] { Boolean.TRUE, "true", 1 }, new Object[] { Boolean.FALSE, "false", 0 }) };
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    try (Database db = f.create()) {
      for (String kind : new String[] { "NOTUNIQUE", "NOTUNIQUE_HASH", "UNIQUE", "UNIQUE_HASH" }) {
        for (Case c : cases) {
          final String t = "T_" + kind + "_" + c.name;
          db.command("sql", "CREATE VERTEX TYPE " + t);
          db.command("sql", "CREATE PROPERTY " + t + ".a " + c.type);
          db.command("sql", "CREATE PROPERTY " + t + ".b " + c.type);
          db.command("sql", "CREATE INDEX ON " + t + " (a) " + kind);

          db.begin();
          db.newVertex(t).set("a", c.stored, "b", c.stored).save();
          check(db, kind, c, t, "insert", c.oldSpellings, 1);
          db.commit();

          db.begin();
          db.command("sql", "UPDATE " + t + " SET a = ?, b = ?", c.updated, c.updated);
          check(db, kind, c, t, "update", c.oldSpellings, 0);
          check(db, kind, c, t, "update", c.newSpellings, 1);
          db.rollback();

          db.begin();
          db.command("sql", "DELETE FROM " + t);
          check(db, kind, c, t, "delete", c.oldSpellings, 0);
          db.rollback();

          check(db, kind, c, t, "commit", c.oldSpellings, 1);
        }
      }
      System.out.printf("RESULT %d lookups: index and twin differ on %d%n", lookups, differ);

      for (String kind : new String[] { "UNIQUE", "UNIQUE_HASH" }) {
        for (Case c : cases) {
          if (c.name.equals("boolean"))
            continue;
          final String t = "U1_" + kind + "_" + c.name;
          db.command("sql", "CREATE DOCUMENT TYPE " + t);
          db.command("sql", "CREATE PROPERTY " + t + ".p " + c.type);
          db.command("sql", "CREATE INDEX ON " + t + " (p) " + kind);
          final Object second = c.name.equals("decimal") ? new BigDecimal("19.90") : inst;
          String outcome;
          try {
            db.transaction(() -> {
              db.newDocument(t).set("p", c.stored).save();
              db.newDocument(t).set("p", second).save();
            });
            outcome = "accepted";
          } catch (Exception e) {
            outcome = "refused (" + e.getClass().getSimpleName() + ")";
          }
          System.out.printf("RESULT ONE TX %-11s %-8s %s then %s (%s): %s; records %s%n", kind, c.name, c.stored, second, second.getClass().getSimpleName(),
              outcome, count(db, "sql", "SELECT count(*) AS n FROM " + t));
        }
      }
    }
  }

  static void check(Database db, String kind, Case c, String t, String state, Object[] spellings, long expected) {
    for (Object v : spellings) {
      final String sp = v.getClass().getSimpleName() + " " + v;
      final String sa = count(db, "sql", "SELECT count(*) AS n FROM " + t + " WHERE a = ?", v);
      final String sb = count(db, "sql", "SELECT count(*) AS n FROM " + t + " WHERE b = ?", v);
      final String ca = count(db, "opencypher", "MATCH (n:" + t + ") WHERE n.a = $v RETURN count(n) AS n", Map.of("v", v));
      final String cb = count(db, "opencypher", "MATCH (n:" + t + ") WHERE n.b = $v RETURN count(n) AS n", Map.of("v", v));
      lookups += 2;
      if (!sa.equals(sb)) {
        differ++;
        System.out.printf("RESULT   %-14s %-8s %-6s sql    %-48s index %s, twin %s (expected %d)%n", kind, c.name, state, sp, sa, sb, expected);
      }
      if (!ca.equals(cb)) {
        differ++;
        System.out.printf("RESULT   %-14s %-8s %-6s cypher %-48s index %s, twin %s (expected %d)%n", kind, c.name, state, sp, ca, cb, expected);
      }
      if (System.getProperty("all") != null)
        System.out.printf("RESULT   . %-14s %-8s %-6s %-48s sql %s/%s cypher %s/%s (expected %d)%n", kind, c.name, state, sp, sa, sb, ca, cb, expected);
    }
  }

  static String count(Database db, String lang, String q, Object... args) {
    try (ResultSet rs = args.length == 1 && args[0] instanceof Map<?, ?> m ? db.query(lang, q, (Map<String, Object>) m) : db.query(lang, q, args)) {
      return String.valueOf(rs.next().<Number>getProperty("n").longValue());
    } catch (Exception e) {
      Throwable x = e;
      while (x.getCause() != null)
        x = x.getCause();
      return x.getClass().getSimpleName();
    }
  }
}
