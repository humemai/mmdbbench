import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

/** The snippets of the issue bodies, verbatim: java IssueRepros <dbDir> subtype|hash|nulls */
public class IssueRepros {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", case " + args[1]);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    switch (args[1]) {
    case "subtype" -> {
      db.command("sql", "CREATE VERTEX TYPE P");
      db.command("sql", "CREATE VERTEX TYPE Q EXTENDS P");
      db.command("sql", "CREATE VERTEX TYPE R EXTENDS P");
      db.command("sql", "CREATE PROPERTY P.a LONG");
      db.command("sql", "CREATE INDEX ON P (a) NOTUNIQUE");
      db.transaction(() -> {
        db.newVertex("P").set("a", 1000L).save();
        db.newVertex("Q").set("a", -1L).save();
        db.newVertex("R").set("a", 2000L).save();
      });
      print(db, "opencypher", "MATCH (n:Q) WHERE n.a > 500 RETURN n.a AS v, labels(n) AS l"); // expected: no rows
      print(db, "opencypher", "MATCH (n:R) WHERE n.a > 500 RETURN n.a AS v, labels(n) AS l"); // expected: 2000 only
      print(db, "opencypher", "MATCH (n:Q) WHERE n.a > 500 RETURN n.a AS v ORDER BY v");
      print(db, "sql", "SELECT a AS v FROM Q WHERE a > 500");
    }
    case "hash" -> {
      db.command("sql", "CREATE VERTEX TYPE P");
      db.command("sql", "CREATE PROPERTY P.h LONG");
      db.command("sql", "CREATE PROPERTY P.u LONG");
      db.command("sql", "CREATE INDEX ON P (h) NOTUNIQUE_HASH");
      db.command("sql", "CREATE INDEX ON P (u) UNIQUE_HASH");
      db.transaction(() -> {
        for (long i = 0; i < 10; i++)
          db.newVertex("P").set("h", i, "u", i).save();
      });
      print(db, "opencypher", "MATCH (n:P) WHERE n.h > 7 RETURN n.h AS h"); // expected: 8, 9
      print(db, "opencypher", "MATCH (n:P) WHERE n.u <= 1 RETURN n.u AS u"); // expected: 0, 1
      print(db, "opencypher", "MATCH (n:P) WHERE n.h = 7 RETURN n.h AS h");
      print(db, "sql", "SELECT h FROM P WHERE h > 7");
    }
    case "nulls" -> {
      db.command("sql", "CREATE VERTEX TYPE T");
      db.command("sql", "CREATE PROPERTY T.n LONG");
      db.command("sql", "CREATE INDEX ON T (n) NOTUNIQUE NULL_STRATEGY INDEX");
      db.transaction(() -> {
        for (long i = 0; i < 10; i++)
          db.newVertex("T").set("n", i).save();
        for (int i = 0; i < 3; i++)
          db.newVertex("T").save(); // no n
      });
      print(db, "sql", "SELECT count(*) AS c FROM T WHERE n < 2"); // expected 2
      print(db, "sql", "SELECT n FROM T WHERE n < 2"); // expected 0, 1
      print(db, "sql", "SELECT n FROM T WHERE n <= 0 ORDER BY n LIMIT 1"); // expected 0
      print(db, "sql", "SELECT count(*) AS c FROM T WHERE n >= 0 AND n < 2");
      print(db, "opencypher", "MATCH (x:T) WHERE x.n < 2 RETURN count(*) AS c");
    }
    case "workarounds" -> {
      db.command("sql", "CREATE VERTEX TYPE P");
      db.command("sql", "CREATE VERTEX TYPE Q EXTENDS P");
      db.command("sql", "CREATE VERTEX TYPE R EXTENDS P");
      db.command("sql", "CREATE PROPERTY P.a LONG");
      db.command("sql", "CREATE INDEX ON P (a) NOTUNIQUE");
      db.command("sql", "CREATE VERTEX TYPE H");
      db.command("sql", "CREATE PROPERTY H.h LONG");
      db.command("sql", "CREATE INDEX ON H (h) NOTUNIQUE_HASH");
      db.command("sql", "CREATE VERTEX TYPE T");
      db.command("sql", "CREATE PROPERTY T.n LONG");
      db.command("sql", "CREATE INDEX ON T (n) NOTUNIQUE NULL_STRATEGY INDEX");
      db.transaction(() -> {
        db.newVertex("P").set("a", 1000L).save();
        db.newVertex("Q").set("a", -1L).save();
        db.newVertex("Q").set("a", 700L).save();
        db.newVertex("R").set("a", 2000L).save();
        for (long i = 0; i < 10; i++) {
          db.newVertex("H").set("h", i).save();
          db.newVertex("T").set("n", i).save();
        }
        for (int i = 0; i < 3; i++)
          db.newVertex("T").save();
      });
      // #8834, expected: 700 only
      print(db, "opencypher", "MATCH (n:Q) WHERE n.a > 500 RETURN n.a AS v");
      print(db, "opencypher", "MATCH (n:Q) WHERE n.a > 500 AND n:Q RETURN n.a AS v");
      print(db, "opencypher", "MATCH (n:Q) WHERE n.a > 500 AND 'Q' IN labels(n) RETURN n.a AS v");
      print(db, "opencypher", "MATCH (n:Q) WHERE n.a > 500 RETURN n.a AS v ORDER BY v");
      print(db, "opencypher", "MATCH (n:Q) WHERE n.a + 0 > 500 RETURN n.a AS v");
      print(db, "sql", "SELECT a AS v FROM Q WHERE a > 500");
      // #8835, expected: 8, 9
      print(db, "opencypher", "MATCH (n:H) WHERE n.h > 7 RETURN n.h AS h");
      print(db, "opencypher", "MATCH (n:H) WHERE n.h + 0 > 7 RETURN n.h AS h");
      print(db, "sql", "SELECT h FROM H WHERE h > 7");
      try {
        db.command("sql", "CREATE INDEX ON H (h) NOTUNIQUE");
        print(db, "sql", "SELECT name, type FROM schema:indexes WHERE typeName = 'H'");
        print(db, "opencypher", "MATCH (n:H) WHERE n.h > 7 RETURN n.h AS h");
        print(db, "opencypher", "MATCH (n:H) WHERE n.h = 7 RETURN n.h AS h");
      } catch (Exception e) {
        System.out.println("RESULT second index on H(h): " + e.getClass().getSimpleName() + ": " + e.getMessage());
      }
      // #8833, expected: 2
      print(db, "sql", "SELECT count(*) AS c FROM T WHERE n < 2");
      print(db, "sql", "SELECT count(*) AS c FROM T WHERE n < 2 AND n IS NOT NULL");
      print(db, "sql", "SELECT count(*) AS c FROM T WHERE n >= -9223372036854775808 AND n < 2");
      print(db, "sql", "SELECT count(*) AS c FROM T WHERE n BETWEEN -9223372036854775808 AND 1");
      print(db, "sql", "SELECT n FROM T WHERE n < 2 AND n IS NOT NULL ORDER BY n LIMIT 1");
      print(db, "sql", "SELECT n FROM T WHERE n >= -9223372036854775808 AND n <= 0 ORDER BY n LIMIT 1");
      print(db, "sql", "SELECT count(*) AS c FROM T WHERE n + 0 < 2");
      print(db, "opencypher", "MATCH (x:T) WHERE x.n < 2 RETURN count(*) AS c");
    }
    default -> throw new IllegalArgumentException(args[1]);
    }
    db.close();
  }

  static void print(Database db, String lang, String q) {
    final StringBuilder b = new StringBuilder();
    try (ResultSet rs = db.query(lang, q)) {
      while (rs.hasNext())
        b.append(rs.next().toJSON()).append(' ');
    } catch (Exception e) {
      b.append(e.getClass().getSimpleName()).append(": ").append(String.valueOf(e.getMessage()).split("\n")[0]);
    }
    System.out.printf("RESULT %-10s %-62s -> %s%n", lang, q, b.toString().trim());
  }
}
