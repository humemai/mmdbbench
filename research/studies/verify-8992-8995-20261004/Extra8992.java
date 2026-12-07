import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

/**
 * Supplement to the filed LabelExpressions repro (#8992), not filed: the EXPLAIN detail the issue mentions
 * (EXPLAIN MATCH (n:N:A) RETURN n printed MATCH NODE (n:N|A)), and the behaviour changes PR #9119 lists
 * beyond the issue ([r:R&S], variable-length and CREATE refusals), plus plain forms that must not move.
 * Same graph as LabelExpressions, plus (:N {id: 6}), (:N:A {id: 7}).
 */
public class Extra8992 {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", """
        CREATE (a:A {id: 1}), (b:B {id: 2}), (c:A:B {id: 3}), (d {id: 4}), (e:C {id: 5}),
               (a)-[:R]->(b), (a)-[:S]->(c), (b)-[:T]->(d), (c)-[:R]->(e), (:N {id: 6}), (:N:A {id: 7})"""));

    System.out.println("-- EXPLAIN detail");
    for (String q : new String[] { "EXPLAIN MATCH (n:N:A) RETURN n", "EXPLAIN MATCH (n:N&A) RETURN n", "EXPLAIN MATCH (n:N|A) RETURN n" }) {
      try (ResultSet rs = db.query("opencypher", q)) {
        while (rs.hasNext()) {
          Result r = rs.next();
          Object p = r.getProperty("executionPlanAsString");
          String s = String.valueOf(p != null ? p : r.toJSON());
          for (String line : s.split("\n"))
            if (line.contains("MATCH NODE"))
              System.out.println(q + "  ->  " + line.trim());
        }
      } catch (Exception e) {
        System.out.println(q + "  ->  ERROR " + firstLine(e));
      }
    }
    String[] queries = {
        "MATCH (n:N:A) RETURN n.id AS id ORDER BY id",
        "MATCH (n:N|A) RETURN n.id AS id ORDER BY id",
        "MATCH (n:A&B) RETURN n.id AS id ORDER BY id",
        "MATCH (n:A:B) RETURN n.id AS id ORDER BY id",
        "MATCH ()-[r:R|S]->() RETURN type(r) AS t ORDER BY t",
        "MATCH ()-[r:R&S]->() RETURN type(r) AS t ORDER BY t",
        "MATCH (a {id: 1})-[:S|R*1..2]->(b) RETURN b.id AS id ORDER BY id",
        "MATCH (a {id: 1})-[:!R*1..2]->(b) RETURN b.id AS id ORDER BY id" };
    System.out.println("-- reads");
    for (String q : queries)
      System.out.println(q + "  ->  " + rows(db, q));
    System.out.println("-- writes (each rolled back)");
    for (String q : new String[] { "CREATE (n:!A) RETURN n.id AS id", "MERGE (n:%) RETURN n.id AS id" }) {
      try {
        db.begin();
        List<String> out = new ArrayList<>();
        try (ResultSet rs = db.command("opencypher", q)) {
          rs.stream().forEach(r -> out.add(r.toJSON().toString()));
        }
        System.out.println(q + "  ->  " + out);
      } catch (Exception e) {
        System.out.println(q + "  ->  ERROR " + firstLine(e));
      } finally {
        if (db.isTransactionActive())
          db.rollback();
      }
    }
    db.close();
  }

  static List<String> rows(Database db, String q) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q)) {
      rs.stream().forEach(r -> out.add(r.toJSON().toString()));
    } catch (Exception e) {
      out.add("ERROR " + firstLine(e));
    }
    return out;
  }

  static String firstLine(Throwable e) {
    String m = e.getClass().getSimpleName() + ": " + e.getMessage();
    int i = m.indexOf('\n');
    return i < 0 ? m : m.substring(0, i);
  }

  static Database fresh(String path) {
    DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    return factory.create();
  }
}
