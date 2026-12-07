import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// concepts/indexes.adoc: "The same null strategies as LSM are supported (SKIP, ERROR, INDEX)" for UNIQUE_HASH and NOTUNIQUE_HASH.
public class HashNullStrategy {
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
    run("sql", "CREATE DOCUMENT TYPE L");
    run("sql", "CREATE PROPERTY L.a STRING");
    run("sql", "CREATE INDEX ON L (a) NOTUNIQUE NULL_STRATEGY ERROR");
    run("sql", "INSERT INTO L SET b = 1");
    run("sql", "INSERT INTO L SET b = 2, a = null");
    run("sql", "CREATE DOCUMENT TYPE H");
    run("sql", "CREATE PROPERTY H.a STRING");
    run("sql", "CREATE INDEX ON H (a) NOTUNIQUE_HASH NULL_STRATEGY ERROR");
    run("sql", "INSERT INTO H SET b = 1");
    run("sql", "INSERT INTO H SET b = 2, a = null");
    run("sql", "SELECT count(*) AS inserted FROM H");
    run("sql", "CREATE DOCUMENT TYPE U");
    run("sql", "CREATE PROPERTY U.a STRING");
    run("sql", "CREATE INDEX ON U (a) UNIQUE_HASH NULL_STRATEGY ERROR");
    run("sql", "INSERT INTO U SET b = 1");
    run("sql", "SELECT count(*) AS inserted FROM U");
    db.close();
  }
}
