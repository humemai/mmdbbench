import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

/**
 * Schema changes over existing data: CREATE PROPERTY / ALTER PROPERTY / Cypher CREATE CONSTRAINT over records that
 * violate the new declaration, and what reads, index lookups, and later writes do afterwards.
 */
public class AlterMatrix {
  static Database db;

  public static void main(String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    System.out.println("# ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));

    // ---- A. existence constraints added over records that lack the property ----
    final String[] ddl = { "SQL ALTER PROPERTY MANDATORY+NOTNULL", "SQL CREATE PROPERTY (mandatory true, notnull true)",
        "SQL CREATE PROPERTY (mandatory true)", "SQL CREATE PROPERTY (notnull true) over a null", "Cypher CREATE CONSTRAINT IS NOT NULL",
        "Cypher CREATE CONSTRAINT IS NODE KEY" };
    int i = 0;
    for (String d : ddl) {
      final String t = "A" + (i++);
      db.command("sql", "CREATE VERTEX TYPE " + t);
      if (d.startsWith("SQL ALTER"))
        db.command("sql", "CREATE PROPERTY " + t + ".v INTEGER");
      db.transaction(() -> {
        for (int k = 1; k <= 4; k++)
          db.newVertex(t).set("id", k).set("v", k * 10).save();
        final MutableVertex odd = db.newVertex(t).set("id", 5);
        if (d.contains("over a null"))
          odd.set("v", null);
        odd.save();
      });
      String outcome;
      try {
        switch (d) {
        case "SQL ALTER PROPERTY MANDATORY+NOTNULL" -> {
          db.command("sql", "ALTER PROPERTY " + t + ".v NOTNULL true");
          db.command("sql", "ALTER PROPERTY " + t + ".v MANDATORY true");
        }
        case "SQL CREATE PROPERTY (mandatory true, notnull true)" -> db.command("sql",
            "CREATE PROPERTY " + t + ".v INTEGER (mandatory true, notnull true)");
        case "SQL CREATE PROPERTY (mandatory true)" -> db.command("sql", "CREATE PROPERTY " + t + ".v INTEGER (mandatory true)");
        case "SQL CREATE PROPERTY (notnull true) over a null" -> db.command("sql", "CREATE PROPERTY " + t + ".v INTEGER (notnull true)");
        case "Cypher CREATE CONSTRAINT IS NOT NULL" -> db.command("opencypher",
            "CREATE CONSTRAINT c_" + t + " FOR (n:" + t + ") REQUIRE n.v IS NOT NULL");
        case "Cypher CREATE CONSTRAINT IS NODE KEY" -> db.command("opencypher",
            "CREATE CONSTRAINT c_" + t + " FOR (n:" + t + ") REQUIRE n.v IS NODE KEY");
        }
        outcome = "ACCEPTED";
      } catch (Throwable e) {
        outcome = "REFUSED (" + e.getClass().getSimpleName() + ": " + first(e.getMessage()) + ")";
      }
      final var p = db.getSchema().getType(t).getPropertyIfExists("v");
      System.out.println("A " + d + " -> " + outcome + "; property now " + (p == null ? "absent" :
          p.getType() + " mandatory=" + p.isMandatory() + " notnull=" + p.isNotNull()));
      if (outcome.equals("ACCEPTED")) {
        try {
          if (db.getSchema().getType(t).getIndexesByProperties("v").isEmpty())
            db.command("sql", "CREATE INDEX ON " + t + " (v) NOTUNIQUE");
        } catch (Throwable e) {
          System.out.println("A   CREATE INDEX -> " + e.getMessage());
        }
        System.out.println("A   SELECT count(*) -> " + one("sql", "SELECT count(*) AS c FROM " + t));
        System.out.println("A   SQL SELECT id FROM " + t + " ORDER BY v -> " + ids("sql", "SELECT id FROM " + t + " ORDER BY v"));
        System.out.println("A   SQL SELECT id FROM " + t + " ORDER BY v DESC -> " + ids("sql", "SELECT id FROM " + t + " ORDER BY v DESC"));
        System.out.println(
            "A   Cypher MATCH (n:" + t + ") RETURN n.id ORDER BY n.v -> " + ids("opencypher", "MATCH (n:" + t + ") RETURN n.id AS id ORDER BY n.v"));
        System.out.println("A   Cypher ... ORDER BY n.v DESC -> " + ids("opencypher", "MATCH (n:" + t + ") RETURN n.id AS id ORDER BY n.v DESC"));
        try {
          db.transaction(() -> db.command("sql", "UPDATE " + t + " SET note = 'x' WHERE id = 5").close());
          System.out.println("A   UPDATE of the non-conforming record (other property) -> accepted");
        } catch (Throwable e) {
          System.out.println("A   UPDATE of the non-conforming record (other property) -> " + e.getClass().getSimpleName() + ": " + first(e.getMessage()));
        }
        try (ResultSet rs = db.command("sql", "CHECK DATABASE TYPE " + t)) {
          final Result r = rs.next();
          System.out.println("A   CHECK DATABASE -> " + first(String.valueOf(r.toMap())));
        } catch (Throwable e) {
          System.out.println("A   CHECK DATABASE -> " + e.getClass().getSimpleName() + ": " + first(e.getMessage()));
        }
      }
    }

    // ---- B. value constraints added over records that violate them ----
    final String[][] vc = { { "MIN 10", "INTEGER", "5" }, { "MAX 20", "INTEGER", "25" }, { "REGEXP '[a-z]+'", "STRING", "'ABC'" },
        { "MAX 3", "STRING", "'abcd'" }, { "MIN '2020-01-01'", "DATE", "'2019-12-31'" } };
    i = 0;
    for (String[] c : vc) {
      final String t = "B" + (i++);
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".v " + c[1]);
      db.transaction(() -> db.command("sql", "INSERT INTO " + t + " SET id = 1, v = " + c[2]).close());
      String outcome;
      try {
        db.command("sql", "ALTER PROPERTY " + t + ".v " + c[0]);
        outcome = "ACCEPTED";
      } catch (Throwable e) {
        outcome = "REFUSED (" + first(e.getMessage()) + ")";
      }
      System.out.println("B ALTER PROPERTY " + t + ".v " + c[0] + " over a record holding " + c[2] + " -> " + outcome);
      try {
        db.transaction(() -> db.command("sql", "UPDATE " + t + " SET note = 'x' WHERE id = 1").close());
        System.out.println("B   UPDATE of that record (other property) -> accepted");
      } catch (Throwable e) {
        System.out.println("B   UPDATE of that record (other property) -> " + e.getClass().getSimpleName() + ": " + first(e.getMessage()));
      }
    }

    // ---- C. CREATE PROPERTY over values of another type (docs: "the property creation fails") ----
    final String[][] cp = { { "INTEGER", "'abc'" }, { "INTEGER", "'12'" }, { "INTEGER", "3000000000" }, { "INTEGER", "12.7" },
        { "INTEGER", "true" }, { "DATETIME", "'not a date'" }, { "DATETIME", "'2026-10-03 10:20:30'" }, { "LIST OF INTEGER", "['a']" },
        { "BOOLEAN", "'maybe'" } };
    i = 0;
    for (String[] c : cp) {
      final String t = "C" + (i++);
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      db.transaction(() -> db.command("sql", "INSERT INTO " + t + " SET id = 1, v = " + c[1]).close());
      String outcome;
      try {
        db.command("sql", "CREATE PROPERTY " + t + ".v " + c[0]);
        outcome = "ACCEPTED";
      } catch (Throwable e) {
        outcome = "REFUSED (" + first(e.getMessage()) + ")";
      }
      final Object stored = db.query("sql", "SELECT v FROM " + t).next().getProperty("v");
      System.out.println("C CREATE PROPERTY " + t + ".v " + c[0] + " over v = " + c[1] + " -> " + outcome + "; stored value now "
          + (stored == null ? "null" : stored.getClass().getSimpleName() + ":" + stored));
      if (outcome.equals("ACCEPTED")) {
        try {
          db.command("sql", "CREATE INDEX ON " + t + " (v) NOTUNIQUE");
          System.out.println("C   CREATE INDEX -> accepted; WHERE v = <stored> via index -> " + one("sql", "SELECT count(*) AS c FROM " + t
              + " WHERE v = ?", stored));
        } catch (Throwable e) {
          System.out.println("C   CREATE INDEX -> " + e.getClass().getSimpleName() + ": " + first(e.getMessage()));
        }
      }
    }
    db.close();
    System.exit(0);
  }

  static String first(String s) {
    if (s == null)
      return "null";
    s = s.replace('\n', ' ');
    return s.length() > 200 ? s.substring(0, 200) + "..." : s;
  }

  static Object one(String lang, String q, Object... args) {
    try (ResultSet rs = db.query(lang, q, args)) {
      return rs.next().getProperty("c");
    } catch (Throwable e) {
      return e.getClass().getSimpleName() + ": " + first(e.getMessage());
    }
  }

  static String ids(String lang, String q) {
    try (ResultSet rs = db.query(lang, q)) {
      final List<Object> l = new ArrayList<>();
      rs.stream().forEach(r -> l.add(r.getProperty("id")));
      return l.toString();
    } catch (Throwable e) {
      return e.getClass().getSimpleName() + ": " + first(e.getMessage());
    }
  }
}
