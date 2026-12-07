import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// sql-indexes.adoc, performance-tuning.adoc, cypher-tutorial.adoc: index forms.
public class IndexDocExamples {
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
    run("sql", "CREATE DOCUMENT TYPE Session");
    run("sql", "CREATE PROPERTY Session.token STRING");
    run("sql", "CREATE INDEX ON Session (token) UNIQUE HASH");
    run("sql", "CREATE INDEX ON Session (token) UNIQUE_HASH");
    run("sql", "CREATE DOCUMENT TYPE Order");
    run("sql", "CREATE PROPERTY Order.customerId STRING");
    run("sql", "CREATE PROPERTY Order.orderDate DATETIME");
    run("sql", "CREATE INDEX ON Order (customerId, orderDate)");
    run("sql", "CREATE DOCUMENT TYPE Movie");
    run("sql", "CREATE PROPERTY Movie.actors LIST");
    run("sql", "CREATE INDEX ON Movie (actors BY ITEM) NOTUNIQUE");
    run("sql", "CREATE INDEX ON Movie (actors.name BY ITEM) NOTUNIQUE");
    run("sql", "CREATE INDEX `mostRecentRecords` UNIQUE DATE");
    run("sql", "CREATE DOCUMENT TYPE Person");
    run("sql", "CREATE PROPERTY Person.name STRING");
    run("sql", "CREATE INDEX ON Person (name)");
    db.close();
  }
}
