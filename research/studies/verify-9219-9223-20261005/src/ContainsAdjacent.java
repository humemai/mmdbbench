import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// #9076 adjacent cases (PR #9223): CONTAINSALL/CONTAINSANY with any parenthesized condition (AND chain), CONTAINSANY
// (condition) meaning "at least one element" and false on an empty list, embedded maps in a list exposing their fields
// to the condition, and the issue's literal docs statement over a property named `map` (back-ticked).
public class ContainsAdjacent {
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
      while (rs.hasNext()) { Result r = rs.next(); if (n++ < 5) sb.append(r.toJSON()).append(' '); }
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
    run("sql", "INSERT INTO L SET name = 'mixed', l = [1, -1]");
    run("sql", "INSERT INTO L SET name = 'positive', l = [1, 2]");
    run("sql", "INSERT INTO L SET name = 'negative', l = [-1, -2]");
    run("sql", "INSERT INTO L SET name = 'empty', l = []");
    run("sql", "SELECT name FROM L WHERE l CONTAINSANY (@this > 0) ORDER BY name");
    run("sql", "SELECT name FROM L WHERE l CONTAINSALL (@this > 0) ORDER BY name");
    run("sql", "SELECT name FROM L WHERE l CONTAINSALL (@this > 0 AND @this < 2) ORDER BY name");
    run("sql", "SELECT name FROM L WHERE l CONTAINSANY (@this > 0 AND @this < 2) ORDER BY name");
    run("sql", "CREATE DOCUMENT TYPE M");
    run("sql", "INSERT INTO M SET name = 'a', items = [{\"k\": 1}, {\"k\": 2}]");
    run("sql", "INSERT INTO M SET name = 'b', items = [{\"k\": 3}]");
    run("sql", "SELECT name FROM M WHERE items CONTAINSALL (k > 0) ORDER BY name");
    run("sql", "SELECT name FROM M WHERE items CONTAINSANY (k = 2) ORDER BY name");
    run("sql", "SELECT name FROM M WHERE items CONTAINSALL (k < 3) ORDER BY name");
    run("sql", "CREATE DOCUMENT TYPE Clients");
    run("sql", "INSERT INTO Clients SET name = 'a', map = {\"x\": 1, \"y\": 2}");
    run("sql", "INSERT INTO Clients SET map = {\"x\": 1}");
    run("sql", "SELECT FROM Clients WHERE `map`.values() CONTAINSALL (name IS NOT NULL)");
    run("sql", "SELECT FROM Clients WHERE `map`.values() CONTAINSALL (@this > 0)");
    run("sql", "SELECT FROM Clients WHERE map.values() CONTAINSALL (@this > 0)");
    db.close();
  }
}
