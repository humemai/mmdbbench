import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Property;

import java.util.ArrayList;
import java.util.List;

public class IndexInferredType {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    String[] queries = {
        "MATCH (n:A) WHERE n.x > 2.2 RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x < 2.7 RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x > 2 AND n.x < 3 RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) RETURN n.id AS id, n.x AS x ORDER BY id" };

    // 1. integers and floats in one property, index created after the data
    for (boolean index : new boolean[] { false, true }) {
      Database db = fresh(args[0] + (index ? "-index" : "-noindex"));
      db.transaction(() -> db.command("opencypher", "CREATE (:A {id: 1, x: 3}), (:A {id: 2, x: 2.5}), (:A {id: 3, x: 2})"));
      if (index)
        db.command("opencypher", "CREATE INDEX FOR (n:A) ON (n.x)");
      System.out.println(index ? "-- CREATE INDEX FOR (n:A) ON (n.x), A.x is now declared " + type(db, "A") : "-- no index");
      for (String q : queries)
        System.out.println(q + "  ->  " + rows(db, q));
      db.close();
    }

    // 2. integers and strings in one property: the index build fails, the declared type stays
    Database db = fresh(args[0] + "-failed");
    db.transaction(() -> db.command("opencypher", "CREATE (:B {id: 1, x: 3}), (:B {id: 2, x: 'abc'})"));
    try {
      db.command("opencypher", "CREATE INDEX FOR (n:B) ON (n.x)");
    } catch (Exception e) {
      System.out.println("-- CREATE INDEX FOR (n:B) ON (n.x) failed: " + rootCause(e));
    }
    System.out.println("B.x declared after the failed statement: " + type(db, "B") + ", indexes on B: " + db.getSchema().getType("B").getAllIndexes(false));
    for (String q : new String[] { "CREATE (n:B {id: 3, x: 4.5}) RETURN n.x AS x", "CREATE (n:B {id: 4, x: 'def'}) RETURN n.x AS x",
        "MATCH (n:B {id: 2}) SET n:C RETURN n.x AS x" })
      System.out.println(q + "  ->  " + rows(db, q));
    db.close();
  }

  static String type(Database db, String typeName) {
    Property p = db.getSchema().getType(typeName).getPropertyIfExists("x");
    return p == null ? "(undeclared)" : p.getType().toString();
  }

  static String rootCause(Throwable t) {
    while (t.getCause() != null)
      t = t.getCause();
    return t.toString();
  }

  static String rows(Database db, String q) {
    List<String> out = new ArrayList<>();
    try {
      db.transaction(() -> {
        try (ResultSet rs = db.command("opencypher", q)) {
          rs.stream().forEach(r -> out.add(r.toJSON().toString()));
        }
      });
    } catch (Exception e) {
      return "error: " + rootCause(e);
    }
    return out.toString();
  }

  static Database fresh(String path) {
    DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    return factory.create();
  }
}
