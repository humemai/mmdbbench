import com.arcadedb.database.*;
import com.arcadedb.graph.*;

public class SelfLoopCount {
  public static void main(String[] args) throws Exception {
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE EDGE TYPE K");
      db.transaction(() -> {
        final MutableVertex a = db.newVertex("V").set("name", "a").save();
        final MutableVertex b = db.newVertex("V").set("name", "b").save();
        a.newEdge("K", b);
        b.newEdge("K", a);
        a.newEdge("K", a);   // the only self-loop
      });
      for (String q : new String[] {
          "MATCH (x:V)-[:K]->(x) RETURN count(*) AS n",
          "MATCH (x:V)-[:K]-(x) RETURN count(*) AS n",
          "MATCH (x:V)-[:K]->(x) RETURN collect(x.name) AS n",
          "MATCH (x:V)-[:K]->(x) WITH x RETURN count(*) AS n",
          "MATCH (x:V)-[:K]-(x) WITH x RETURN count(*) AS n",
          "MATCH (x:V)-[:K]->(y) WHERE x = y RETURN count(*) AS n" })
        System.out.printf("%-54s -> %s%n", q, db.query("opencypher", q).next().getProperty("n"));
    }
  }
}
