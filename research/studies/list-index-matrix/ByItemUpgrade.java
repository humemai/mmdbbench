import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

/**
 * A BY ITEM list index across an engine upgrade (PR #8894 keys a new BY ITEM index by the list's OF type; an existing
 * one "keeps its STRING keys until REBUILD INDEX"). One database directory, run in steps with different engine jars:
 *
 *   java ByItemUpgrade <dbDir> create    types, BY ITEM indexes on a, unindexed twins b, one record each
 *   java ByItemUpgrade <dbDir> query     lookups, index vs twin
 *   java ByItemUpgrade <dbDir> insert    one more record with the same lists, then lookups
 *   java ByItemUpgrade <dbDir> rebuild   REBUILD INDEX on each, then lookups
 *
 * Every step prints each index's key type. A lookup line is printed only when the indexed property and its twin
 * disagree; the summary counts lookups and disagreements.
 */
public class ByItemUpgrade {
  record Case(String name, String of, List<Object> list, Object[] operands) {}

  static final Case[] CASES = {
      new Case("int", "INTEGER", List.of(7, 8), new Object[] { 7, 7L, 7.0, "7", new BigDecimal("7") }),
      new Case("long", "LONG", List.of(7L, 9007199254740993L), new Object[] { 7, 7L, "7", 9007199254740993L }),
      new Case("double", "DOUBLE", List.of(7.0, 8.5), new Object[] { 7, 7L, 7.0, 8.5, "8.5", new BigDecimal("8.50") }),
      new Case("decimal", "DECIMAL", List.of(new BigDecimal("19.9")), new Object[] { new BigDecimal("19.9"), new BigDecimal("19.90"), 19.9, "19.9" }),
      new Case("string", "STRING", List.of("7", "x"), new Object[] { "7", 7, "x" }) };

  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", step " + args[1]);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (args[1].equals("create") && f.exists())
      f.open().drop();
    try (Database db = args[1].equals("create") ? f.create() : f.open()) {
      if (args[1].equals("create")) {
        for (Case c : CASES) {
          final String t = "L_" + c.name;
          db.command("sql", "CREATE DOCUMENT TYPE " + t);
          db.command("sql", "CREATE PROPERTY " + t + ".a LIST OF " + c.of);
          db.command("sql", "CREATE PROPERTY " + t + ".b LIST OF " + c.of);
          db.command("sql", "CREATE INDEX ON " + t + " (a BY ITEM) NOTUNIQUE");
        }
      }
      if (args[1].equals("create") || args[1].equals("insert"))
        db.transaction(() -> {
          for (Case c : CASES)
            db.newDocument("L_" + c.name).set("a", new ArrayList<>(c.list), "b", new ArrayList<>(c.list)).save();
        });
      if (args[1].equals("rebuild"))
        for (Case c : CASES)
          for (Index idx : db.getSchema().getType("L_" + c.name).getAllIndexes(false))
            db.command("sql", "REBUILD INDEX `" + idx.getName() + "`");
      int lookups = 0, differ = 0;
      for (Case c : CASES) {
        final String t = "L_" + c.name;
        final StringBuilder kt = new StringBuilder();
        for (Index idx : db.getSchema().getType(t).getAllIndexes(false))
          kt.append(Arrays.toString(((IndexInternal) idx).getKeyTypes()));
        final String total = count(db, "SELECT count(*) AS n FROM " + t);
        System.out.printf("RESULT %-8s LIST OF %-8s index keys %-10s records %s%n", c.name, c.of, kt, total);
        for (Object v : c.operands) {
          final String sp = v.getClass().getSimpleName() + " " + v;
          final String ia = count(db, "SELECT count(*) AS n FROM " + t + " WHERE a CONTAINS ?", v);
          final String ib = count(db, "SELECT count(*) AS n FROM " + t + " WHERE b CONTAINS ?", v);
          final String ea = count(db, "SELECT count(*) AS n FROM " + t + " WHERE ? IN a", v);
          final String eb = count(db, "SELECT count(*) AS n FROM " + t + " WHERE ? IN b", v);
          lookups += 2;
          if (!ia.equals(ib)) {
            differ++;
            System.out.printf("RESULT   %-8s a CONTAINS ? %-28s index %s, twin %s%n", c.name, sp, ia, ib);
          }
          if (!ea.equals(eb)) {
            differ++;
            System.out.printf("RESULT   %-8s ? IN a       %-28s index %s, twin %s%n", c.name, sp, ea, eb);
          }
          if (System.getProperty("all") != null)
            System.out.printf("RESULT   . %-8s %-28s CONTAINS %s/%s  IN %s/%s%n", c.name, sp, ia, ib, ea, eb);
        }
      }
      System.out.printf("RESULT step %s: %d lookups, index and twin differ on %d%n", args[1], lookups, differ);
    }
  }

  static String count(Database db, String q, Object... args) {
    try (ResultSet rs = db.query("sql", q, args)) {
      return String.valueOf(rs.next().<Number>getProperty("n").longValue());
    } catch (Exception e) {
      Throwable x = e;
      while (x.getCause() != null)
        x = x.getCause();
      return x.getClass().getSimpleName();
    }
  }
}
