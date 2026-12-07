import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** SQL: a comment between ORDER and BY (or GROUP and BY) is a syntax error, while a comment anywhere else is fine; Cypher accepts it. */
public class OrderByComment {
  static Database db;

  static void run(String lang, String q) {
    String out;
    try (ResultSet rs = db.query(lang, q)) {
      int n = 0; String first = "";
      while (rs.hasNext()) { Result r = rs.next(); if (n++ == 0) first = r.toJSON().toString(); }
      out = "OK rows=" + n + " first=" + first;
    } catch (Throwable t) {
      out = t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0];
    }
    System.out.println(lang + " | " + q.replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r") + "\n      -> " + out);
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.transaction(() -> { for (int i = 3; i >= 1; i--) db.command("sql", "INSERT INTO T SET id = " + i + ", g = " + (i % 2)).close(); });
    // controls
    run("sql", "SELECT id FROM T ORDER BY id");
    run("sql", "SELECT id FROM T ORDER \n\t\r\n BY id");
    run("sql", "SELECT g, count(*) AS c FROM T GROUP BY g ORDER BY g");
    run("sql", "SELECT id FROM T /* c */ ORDER BY /* c */ id /* c */");
    run("sql", "SELECT id FROM T -- c\nORDER BY id");
    // the finding
    run("sql", "SELECT id FROM T ORDER /* c */ BY id");
    run("sql", "SELECT id FROM T ORDER/**/BY id");
    run("sql", "SELECT id FROM T ORDER -- c\nBY id");
    run("sql", "SELECT g, count(*) AS c FROM T GROUP /* c */ BY g");
    run("sql", "SELECT g, count(*) AS c FROM T GROUP/**/BY g");
    // the same shape in openCypher
    run("opencypher", "MATCH (n:T) RETURN n.id AS id ORDER BY id");
    run("opencypher", "MATCH (n:T) RETURN n.id AS id ORDER /* c */ BY id");
    run("opencypher", "MATCH (n:T) RETURN n.id AS id ORDER // c\nBY id");
    db.close();
  }
}
