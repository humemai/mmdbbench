import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// sql-custom-functions.adoc: the utils.currentYear example; sql-functions / date functions.
public class CustomFunctionDocs {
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
    run("sql", "DEFINE FUNCTION utils.currentYear 'SELECT date_format(sysdate(), \"yyyy\") AS result' LANGUAGE sql");
    run("sql", "SELECT `utils.currentYear`()");
    run("sql", "SELECT date_format(sysdate(), 'yyyy') AS y");
    run("sql", "SELECT sysdate('yyyy') AS y");
    run("sql", "SELECT format('%tY', sysdate()) AS y");
    run("sql", "SELECT sysdate().format('yyyy') AS y");
    db.close();
  }
}
