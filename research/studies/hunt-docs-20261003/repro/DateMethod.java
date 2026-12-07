import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// sql-methods.adoc: a property called date followed by a method call.
public class DateMethod {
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
    run("sql", "CREATE DOCUMENT TYPE Log");
    run("sql", "INSERT INTO Log SET date = 1700000000000, value = '12345', map = {\"x\": 1}, ts = 5, text = 'a'");
    run("sql", "SELECT date FROM Log");
    run("sql", "SELECT date.asLong() FROM Log");
    run("sql", "SELECT date.type() FROM Log");
    run("sql", "SELECT `date`.asLong() FROM Log");
    run("sql", "SELECT value.asLong() FROM Log");
    run("sql", "SELECT map.values() FROM Log");
    run("sql", "SELECT `map`.values() FROM Log");
    run("sql", "SELECT ts.asString() FROM Log");
    run("sql", "SELECT text.asString() FROM Log");
    run("sql", "SELECT text FROM Log");
    db.close();
  }
}
