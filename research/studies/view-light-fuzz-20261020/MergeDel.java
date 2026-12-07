// REMOVE WHEN: see GavLightFuzz.java. Minimal repros of the declared-edge-type write differential (cypher-writes-20261017/out-decl):
// MERGE over a LIGHTWEIGHT type, and DELETE of connected nodes together with their relationships over UNIDIRECTIONAL LIGHTWEIGHT.
// Each case runs on a fresh database per edge declaration (plain, LIGHTWEIGHT, UNIDIRECTIONAL LIGHTWEIGHT, UNIDIRECTIONAL).
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class MergeDel {
  static final String[] DECLS = {"", "LIGHTWEIGHT", "UNIDIRECTIONAL LIGHTWEIGHT", "UNIDIRECTIONAL"};
  // {name, setup (may be empty), write, check query returning one row}
  static final String[][] CASES = {
    {"merge-unwind-dup", "", "UNWIND [1, 2, 1] AS x MERGE (a:A {k: x})-[:R]->(b:B {k: x})",
      "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"merge-unwind-dup-2stmt", "MERGE (a:A {k: 1})-[:R]->(b:B {k: 1})", "MERGE (a:A {k: 1})-[:R]->(b:B {k: 1})",
      "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"merge-existing-plain", "CREATE (:A {k: 0})-[:R]->(:B {k: 1})", "MERGE (a:A {k: 0})-[:R]->(b:B {k: 1})",
      "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"merge-existing-w00087", "CREATE (n0:A {k: 0, i: 3, b: false}), (n1:B {k: 1, s: 'x', b: false}), (n0)-[:R]->(n0), (n0)-[:R]->(n1), (n0)-[:R]->(n0), (n0)-[:S]->(n0)",
      "MERGE (a:A {k: 0})-[:R]->(b:B {k: 1})", "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"merge-existing-selfloop-first", "CREATE (n0:A {k: 0}), (n1:B {k: 1}), (n0)-[:R]->(n0), (n0)-[:R]->(n1)",
      "MERGE (a:A {k: 0})-[:R]->(b:B {k: 1})", "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"merge-existing-other-first", "CREATE (n0:A {k: 0}), (n1:B {k: 1}), (n2:B {k: 2}), (n0)-[:R]->(n2), (n0)-[:R]->(n1)",
      "MERGE (a:A {k: 0})-[:R]->(b:B {k: 1})", "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"match-existing-control", "CREATE (:A {k: 0})-[:R]->(:B {k: 1})", "MATCH (a:A {k: 0})-[:R]->(b:B {k: 1}) SET a.seen = 1",
      "MATCH (n) WITH count(n) AS nodes, sum(coalesce(n.seen, 0)) AS rels RETURN nodes, rels"},
    {"merge-relonly-bound", "CREATE (:A {k: 0}), (:B {k: 1})", "MATCH (a:A {k: 0}), (b:B {k: 1}) MERGE (a)-[:R]->(b) WITH a, b MATCH (a), (b) MERGE (a)-[:R]->(b)",
      "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"merge-relonly-2stmt", "CREATE (a:A {k: 0}), (b:B {k: 1}) MERGE (a)-[:R]->(b)", "MATCH (a:A {k: 0}), (b:B {k: 1}) MERGE (a)-[:R]->(b)",
      "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"delete-w02758", "CREATE (n0:B {k: 0, s: 'y', li: [1, 2]}), (n1:B {k: 1, i: -1}), (n2:A {k: 2, i: 5, b: true}), (n3:B {k: 3, i: -1, s: 'y', li: [1, 2]}), (n0)-[:R]->(n0), (n3)-[:R]->(n1), (n0)-[:S]->(n2), (n0)-[:S]->(n2), (n2)-[:R]->(n1), (n1)-[:R]->(n0)",
      "MATCH (a)-[r]->(b) DELETE a, r, b", "MATCH (n) WITH count(n) AS nodes OPTIONAL MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"delete-w00401", "CREATE (n0:A {k: 0}), (n1:A {k: 1, i: 2, s: 'z'}), (n0)-[:R]->(n0), (n1)-[:R]->(n0), (n0)-[:R]->(n0), (n0)-[:R]->(n0), (n1)-[:R]->(n0), (n0)-[:R]->(n0)",
      "MATCH (n) OPTIONAL MATCH (n)-[r]-() DELETE r, n", "MATCH (n) WITH count(n) AS nodes OPTIONAL MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"delete-one-edge", "CREATE (:A {k: 0})-[:R]->(:B {k: 1})", "MATCH (a)-[r]->(b) DELETE a, r, b",
      "MATCH (n) WITH count(n) AS nodes OPTIONAL MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"delete-selfloop", "CREATE (a:A {k: 0}), (a)-[:R]->(a)", "MATCH (a)-[r]->(b) DELETE a, r, b",
      "MATCH (n) WITH count(n) AS nodes OPTIONAL MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"delete-twins", "CREATE (a:A {k: 0}), (b:B {k: 1}), (a)-[:R]->(b), (a)-[:R]->(b)", "MATCH (a)-[r]->(b) DELETE a, r, b",
      "MATCH (n) WITH count(n) AS nodes OPTIONAL MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"delete-chain", "CREATE (a:A {k: 0}), (b:B {k: 1}), (c:B {k: 2}), (a)-[:R]->(b), (b)-[:R]->(c)", "MATCH (a)-[r]->(b) DELETE a, r, b",
      "MATCH (n) WITH count(n) AS nodes OPTIONAL MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"delete-optional-w00401", "CREATE (n0:A {k: 0}), (n1:A {k: 1}), (n1)-[:R]->(n0)", "MATCH (n) OPTIONAL MATCH (n)-[r]-() DELETE r, n",
      "MATCH (n) WITH count(n) AS nodes OPTIONAL MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
    {"delete-r-then-n", "CREATE (:A {k: 0})-[:R]->(:B {k: 1})", "MATCH (a)-[r]->(b) DELETE r WITH a, b DELETE a, b",
      "MATCH (n) WITH count(n) AS nodes OPTIONAL MATCH ()-[r]->() RETURN nodes, count(r) AS rels"},
  };
  public static void main(String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    for (String[] c : CASES) {
      StringBuilder line = new StringBuilder(String.format("RESULT %-30s", c[0]));
      for (String decl : DECLS) {
        final DatabaseFactory f = new DatabaseFactory(args[0] + "/" + c[0] + decl.replace(' ', '_')); if (f.exists()) f.open().drop(); final Database db = f.create();
        db.command("sql", "CREATE VERTEX TYPE A"); db.command("sql", "CREATE VERTEX TYPE B");
        for (String t : new String[]{"R", "S"}) db.command("sql", "CREATE EDGE TYPE " + t + (decl.isEmpty() ? "" : " " + decl));
        String out;
        try {
          if (!c[1].isEmpty()) db.transaction(() -> db.command("opencypher", c[1]).close());
          String w = "ok"; try { db.transaction(() -> db.command("opencypher", c[2]).close()); } catch (Throwable t) { w = "ERR " + t.getClass().getSimpleName() + (t.getMessage() != null && t.getMessage().contains("still has relationships") ? "(still has relationships)" : ""); }
          try (ResultSet rs = db.query("opencypher", c[3])) { Result r = rs.next(); out = w + " nodes=" + r.getProperty("nodes") + " rels=" + r.getProperty("rels"); }
        } catch (Throwable t) { out = "SETUP-ERR " + t.getClass().getSimpleName(); }
        line.append(String.format(" | %s: %s", decl.isEmpty() ? "plain" : decl.replace("UNIDIRECTIONAL", "UNI").replace("LIGHTWEIGHT", "LW"), out));
        db.drop();
      }
      System.out.println(line);
    }
    System.out.println("RESULT DONE");
  }
}
