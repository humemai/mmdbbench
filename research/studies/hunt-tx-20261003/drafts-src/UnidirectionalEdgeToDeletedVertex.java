import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;

public class UnidirectionalEdgeToDeletedVertex {
  public static void main(String[] args) throws Exception {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE EDGE TYPE U UNIDIRECTIONAL");
    db.command("sql", "CREATE EDGE TYPE E");
    ExecutorService otherThread = Executors.newSingleThreadExecutor();

    for (String edgeType : new String[] { "E", "U" }) {
      String a = "a" + edgeType, b = "b" + edgeType;
      RID[] rids = new RID[2];
      db.transaction(() -> {
        rids[0] = db.newVertex("V").set("name", a).save().getIdentity();
        rids[1] = db.newVertex("V").set("name", b).save().getIdentity();
      });

      // this thread creates a -> b; before it commits, another thread deletes b and commits
      String outcome;
      try {
        db.begin();
        db.lookupByRID(rids[0], true).asVertex().newEdge(edgeType, db.lookupByRID(rids[1], true).asVertex());
        otherThread.submit(() -> db.transaction(() -> db.lookupByRID(rids[1], true).asVertex().delete())).get();
        db.commit();
        outcome = "edge committed";
      } catch (Exception e) {
        outcome = e.getClass().getSimpleName();
        if (db.isTransactionActive())
          db.rollback();
      }
      System.out.println(edgeType + (edgeType.equals("U") ? " (unidirectional)" : " (bidirectional)") + ": " + outcome);
      query(db, "sql", "SELECT count(*) AS edges FROM " + edgeType);
      query(db, "sql", "SELECT out('" + edgeType + "').size() AS n FROM V WHERE name = '" + a + "'");
      query(db, "sql", "SELECT expand(out('" + edgeType + "')) FROM V WHERE name = '" + a + "'");
      query(db, "opencypher", "MATCH (x:V {name: '" + a + "'})-[:" + edgeType + "]->(y) RETURN y.name AS name");
    }
    otherThread.shutdown();

    check(db);

    // a new vertex takes the RID that bU had
    RID[] c = new RID[1];
    db.transaction(() -> c[0] = db.newVertex("V").set("name", "c").save().getIdentity());
    System.out.println("new vertex c: " + c[0]);
    query(db, "sql", "SELECT expand(out('U')) FROM V WHERE name = 'aU'");
    check(db);
    db.close();
  }

  static void check(Database db) {
    try (ResultSet rs = db.command("sql", "CHECK DATABASE")) {
      Result r = rs.next();
      System.out.println("CHECK DATABASE: totalCorruptedRecords = " + r.getProperty("totalCorruptedRecords") + ", invalidLinks = "
          + r.getProperty("invalidLinks") + ", warnings = " + r.getProperty("warnings"));
    }
  }

  static void query(Database db, String language, String query) {
    try (ResultSet rs = db.query(language, query)) {
      List<String> rows = new ArrayList<>();
      while (rs.hasNext())
        rows.add(rs.next().toJSON().toString());
      System.out.println("   " + query + " -> " + rows);
    } catch (Exception e) {
      System.out.println("   " + query + " -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }
}
