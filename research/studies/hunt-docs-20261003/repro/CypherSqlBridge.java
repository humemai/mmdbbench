import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// cypher-expressions.adoc: SQL function bridge examples pow() and distance(point(0, 0), point(3, 4)).
public class CypherSqlBridge {
  static Database db;

  static void run(String lang, String q) {
    String out;
    try {
      out = exec(lang, q);
    } catch (com.arcadedb.exception.TransactionException e) {
      db.begin();
      try { out = exec(lang, q); db.commit(); } catch (Throwable t) { if (db.isTransactionActive()) db.rollback(); out = describe(t); }
    } catch (Throwable t) {
      out = describe(t);
    }
    System.out.println(lang + " | " + q.replace("\n", " ") + "\n      -> " + out);
  }

  static String exec(String lang, String q) {
    try (ResultSet rs = db.command(lang, q)) {
      StringBuilder sb = new StringBuilder();
      int n = 0;
      while (rs.hasNext()) { Result r = rs.next(); if (n++ < 3) sb.append(r.toJSON()).append(' '); }
      return "rows=" + n + " " + sb;
    }
  }

  static String describe(Throwable t) {
    return t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0];
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    run("sql", "SELECT pow(2, 8) AS r");
    run("opencypher", "RETURN pow(2, 8) AS result");
    run("opencypher", "RETURN distance(point(0, 0), point(3, 4)) AS dist");
    run("opencypher", "RETURN distance(point({x: 0, y: 0}), point({x: 3, y: 4})) AS dist");
    run("opencypher", "RETURN point({x: 1, y: 2}) AS p");
    run("opencypher", "RETURN point(0, 0) AS p");
    run("opencypher", "RETURN uuid() AS r");
    run("sql", "SELECT ifnull(null, 1) AS r");
    run("opencypher", "RETURN ifnull(null, 1) AS r");
    run("opencypher", "RETURN sysdate() AS r");
    run("opencypher", "RETURN sqrt(16) AS r");
    run("opencypher", "RETURN date() AS r");
    run("opencypher", "RETURN sql.pow(2, 8) AS r");
    run("opencypher", "RETURN math.pow(2, 8) AS r");
    db.close();
  }
}
