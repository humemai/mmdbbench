// REMOVE WHEN: the Cypher write candidates of 2026-10-17 are filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.util.*;
import java.util.concurrent.*;

/**
 * CypherAutoCommitWrites DIR: each case runs on a fresh database, once inside db.transaction(...) ("tx") and once as a
 * plain db.command(...) with no transaction open ("auto"), and prints the outcome and the graph afterwards.
 */
public class CypherAutoCommitWrites {
  static String graph(Database db) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", "MATCH (n) RETURN labels(n) AS l, properties(n) AS p ORDER BY n.k")) { while (rs.hasNext()) { var r = rs.next(); out.add(r.getProperty("l") + "" + r.getProperty("p")); } }
    long rels; try (ResultSet rs = db.query("opencypher", "MATCH ()-[r]->() RETURN count(r) AS c")) { rels = ((Number) rs.next().getProperty("c")).longValue(); }
    return "nodes " + out + ", relationships " + rels;
  }

  static void run(String dir, String name, String setup, String q, boolean tx) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(new File(dir, name + (tx ? "-tx" : "-auto")).getPath());
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.getSchema().createVertexType("A"); db.getSchema().createVertexType("B"); db.getSchema().createEdgeType("R"); db.getSchema().createEdgeType("S");
    if (!setup.isEmpty()) db.transaction(() -> db.command("opencypher", setup));
    final ExecutorService ex = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    final Future<String> fut = ex.submit(() -> {
      try {
        if (tx) db.transaction(() -> { try (ResultSet rs = db.command("opencypher", q)) { while (rs.hasNext()) rs.next(); } });
        else try (ResultSet rs = db.command("opencypher", q)) { while (rs.hasNext()) rs.next(); }
        return "ok";
      } catch (Exception e) { return "error " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0].replaceAll("#\\d+:\\d+", "#R"); }
    });
    String outcome;
    try { outcome = fut.get(15, TimeUnit.SECONDS); } catch (TimeoutException e) { outcome = "NO ANSWER AFTER 15 s"; }
    System.out.println("RESULT " + name + " | " + (tx ? "in a transaction" : "no transaction") + " | " + outcome + " | " + graph(db));
    if (outcome.startsWith("NO ANSWER")) { System.out.println("RESULT " + name + " | stopping here: the query thread is still running"); System.exit(0); }
    db.drop();
  }

  public static void main(String[] a) throws Exception {
    final String[][] cases = {
        { "create-then-error", "", "CREATE (:A {k: 1}) WITH 1 AS z RETURN 1 / (z - 1) AS e" },
        { "set-then-error", "CREATE (:A {k: 0}), (:A {k: 1})", "MATCH (n:A) WITH n ORDER BY n.k SET n.i = 10 / (n.k - 1)" },
        { "delete-connected", "CREATE (:A {k: 0}), (:A {k: 1})-[:R]->(:A {k: 2})", "MATCH (n:A) DELETE n" },
        { "merge-pairs", "CREATE (:A {k: 0}), (:A {k: 1}), (:A {k: 2})", "MATCH (a:A), (b:A) WHERE a.k < b.k MERGE (a)-[:S]->(b)" },
        { "label-round-trip", "CREATE (:A {k: 0})", "MATCH (n:A) REMOVE n:A SET n:A RETURN labels(n) AS l" },
    };
    for (String[] c : cases) { run(a[0], c[0], c[1], c[2], true); run(a[0], c[0], c[1], c[2], false); }
    System.exit(0);
  }
}
