import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.Type;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

/**
 * Minimal forms of the index-vs-scan splits from IndexScanMatrix, one per case:
 *   decimal   a DECIMAL looked up by a BigDecimal of another scale
 *   datetime  a DATETIME looked up by an Instant and a ZonedDateTime
 *   boolean   an indexed BOOLEAN looked up by "true" and 1
 *   cypher    Cypher: a LONG above 2^53, and an indexed INTEGER looked up by the string "7.0"
 * a is indexed, b is the same property without an index; every record holds the same value in a and b.
 *
 *   java IssueCases <dbDir> <case>
 */
public class IssueCases {
  static Database db;

  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    switch (args[1]) {
    case "decimal" -> {
      schema("DECIMAL");
      db.transaction(() -> {
        db.newVertex("T").set("k", "19.90", "a", new BigDecimal("19.90"), "b", new BigDecimal("19.90")).save();
        db.newVertex("T").set("k", "7", "a", new BigDecimal("7"), "b", new BigDecimal("7")).save();
      });
      for (Object v : new Object[] { new BigDecimal("19.9"), new BigDecimal("19.900"), new BigDecimal("7.00"), "19.9", 19.9, 7 }) {
        show("sql", "WHERE a = ?", "WHERE b = ?", v);
        show("sql", "WHERE a IN [?]", "WHERE b IN [?]", v);
        show("sql", "WHERE a >= ? AND a <= ?", "WHERE b >= ? AND b <= ?", v);
      }
      show("sql", "WHERE a = 19.9", "WHERE b = 19.9", null);
      show("sql", "WHERE a = 7.00", "WHERE b = 7.00", null);
      show("opencypher", "WHERE n.a = $v", "WHERE n.b = $v", new BigDecimal("19.9"));
      System.out.println("RESULT new BigDecimal(\"19.9\").equals(new BigDecimal(\"19.90\")) = " + new BigDecimal("19.9").equals(new BigDecimal("19.90"))
          + ", compareTo = " + new BigDecimal("19.9").compareTo(new BigDecimal("19.90")));
    }
    case "datetime" -> {
      schema("DATETIME");
      final LocalDateTime t = LocalDateTime.of(2026, 10, 1, 12, 34, 56, 789_000_000);
      db.transaction(() -> db.newVertex("T").set("k", "t", "a", t, "b", t).save());
      final Instant i = t.toInstant(ZoneOffset.UTC);
      for (Object v : new Object[] { t, i, t.atZone(ZoneOffset.UTC), Date.from(i), i.toEpochMilli() }) {
        show("sql", "WHERE a = ?", "WHERE b = ?", v);
        show("sql", "WHERE a >= ? AND a <= ?", "WHERE b >= ? AND b <= ?", v);
      }
      System.out.println("RESULT Type.convertOrNull(null, instant, LocalDateTime.class) = " + Type.convertOrNull(null, i, LocalDateTime.class)
          + "; default zone " + ZoneId.systemDefault());
    }
    case "boolean" -> {
      schema("BOOLEAN");
      db.transaction(() -> {
        db.newVertex("T").set("k", "t", "a", true, "b", true).save();
        db.newVertex("T").set("k", "f", "a", false, "b", false).save();
      });
      for (Object v : new Object[] { true, "true", 1 }) {
        show("sql", "WHERE a = ?", "WHERE b = ?", v);
        show("opencypher", "WHERE n.a = $v", "WHERE n.b = $v", v);
      }
      show("sql", "WHERE a = 'true'", "WHERE b = 'true'", null);
    }
    case "cypher" -> {
      schema("LONG");
      db.transaction(() -> {
        db.newVertex("T").set("k", "2^53+1", "a", 9007199254740993L, "b", 9007199254740993L).save();
        db.newVertex("T").set("k", "2^53", "a", 9007199254740992L, "b", 9007199254740992L).save();
      });
      for (Object v : new Object[] { 9007199254740993L, new BigDecimal("9007199254740993"), 9007199254740992.0 }) {
        show("opencypher", "WHERE n.a = $v", "WHERE n.b = $v", v);
        show("sql", "WHERE a = ?", "WHERE b = ?", v);
      }
      show("opencypher", "WHERE n.a = 9007199254740993", "WHERE n.b = 9007199254740993", null);
      db.command("sql", "CREATE VERTEX TYPE I");
      db.command("sql", "CREATE PROPERTY I.a INTEGER");
      db.command("sql", "CREATE PROPERTY I.b INTEGER");
      db.command("sql", "CREATE INDEX ON I (a) NOTUNIQUE");
      db.transaction(() -> db.newVertex("I").set("k", "7", "a", 7, "b", 7).save());
      for (Object v : new Object[] { "7", "7.0" })
        System.out.printf("RESULT   %-12s %-28s %-14s indexed %s | not %s%n", "opencypher", "I: n.a / n.b = $v", show(v),
            run("opencypher", "MATCH (n:I) WHERE n.a = $v RETURN n.k AS k", v), run("opencypher", "MATCH (n:I) WHERE n.b = $v RETURN n.k AS k", v));
    }
    }
    db.close();
  }

  static void schema(String type) {
    db.command("sql", "CREATE VERTEX TYPE T");
    db.command("sql", "CREATE PROPERTY T.a " + type);
    db.command("sql", "CREATE PROPERTY T.b " + type);
    // -Dkind=NOTUNIQUE_HASH: the same cases against a hash index
    db.command("sql", "CREATE INDEX ON T (a) " + System.getProperty("kind", "NOTUNIQUE"));
  }

  static String show(Object v) {
    return v == null ? "" : v.getClass().getSimpleName() + " " + v;
  }

  static void show(String lang, String wa, String wb, Object v) {
    final String qa = lang.equals("sql") ? "SELECT k FROM T " + wa : "MATCH (n:T) " + wa + " RETURN n.k AS k";
    final String qb = lang.equals("sql") ? "SELECT k FROM T " + wb : "MATCH (n:T) " + wb + " RETURN n.k AS k";
    final String ra = run(lang, qa, v), rb = run(lang, qb, v);
    System.out.printf("RESULT   %-10s %-28s %-36s indexed %-16s | not %-16s%s%n", lang, wb.replace("b", "x"), show(v), ra, rb, ra.equals(rb) ? "" : "  <-- differ");
  }

  static String run(String lang, String q, Object v) {
    final List<String> out = new ArrayList<>();
    final int params = q.split("\\?", -1).length - 1;
    try (ResultSet rs = v == null ? db.query(lang, q)
        : lang.equals("sql") ? db.query(lang, q, params == 2 ? new Object[] { v, v } : new Object[] { v }) : db.query(lang, q, Map.of("v", v))) {
      while (rs.hasNext())
        out.add(String.valueOf(rs.next().<Object>getProperty("k")));
    } catch (Exception e) {
      Throwable t = e;
      while (t.getCause() != null)
        t = t.getCause();
      if (Boolean.getBoolean("trace")) {
        System.out.println("RESULT TRACE " + lang + " " + q + " with " + show(v) + ": " + t);
        for (StackTraceElement s : Arrays.copyOf(t.getStackTrace(), Math.min(8, t.getStackTrace().length)))
          System.out.println("RESULT TRACE     at " + s);
      }
      return t.getClass().getSimpleName();
    }
    return out.toString();
  }
}
