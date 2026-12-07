import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// cypher-clauses.adoc: EXPLAIN and PROFILE examples start with a // comment line.
public class CypherExplainComment {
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
    run("opencypher", "CREATE (:Person {name: 'a'})");
    run("opencypher", "EXPLAIN MATCH (p:Person) RETURN p.name");
    run("opencypher", "// Show execution plan for a simple query\nEXPLAIN MATCH (p:Person) RETURN p.name");
    run("opencypher", "PROFILE MATCH (p:Person) RETURN p.name");
    run("opencypher", "// Profile a simple query\nPROFILE MATCH (p:Person) RETURN p.name");
    run("opencypher", "/* c */ EXPLAIN MATCH (p:Person) RETURN p.name");
    run("opencypher", "// a leading comment\nMATCH (p:Person) RETURN p.name");
    db.close();
  }
}
