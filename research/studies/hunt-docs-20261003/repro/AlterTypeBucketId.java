import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// sql-types.adoc and performance-tuning.adoc: ALTER TYPE ... BUCKET with a numeric bucket id.
public class AlterTypeBucketId {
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
    run("sql", "CREATE DOCUMENT TYPE Account");
    run("sql", "CREATE BUCKET account2");
    run("sql", "SELECT name, buckets FROM schema:types WHERE name = 'Account'");
    run("sql", "ALTER TYPE Account BUCKET +account2");
    run("sql", "SELECT name, buckets FROM schema:types WHERE name = 'Account'");
    run("sql", "ALTER TYPE Account BUCKET -1");
    run("sql", "ALTER TYPE Account BUCKET +4");
    run("sql", "ALTER TYPE Account BUCKET -account2");
    db.close();
  }
}
