// REMOVE WHEN: see GavLightFuzz.java. Hypothesis check for the DELETE refusal: on the minimal setup (a self-loop on n0 and two twins
// n1->n0), delete only relationships in one statement and count what is left after commit, per edge declaration.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

public class TwinDel {
  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    String[] setups = {"CREATE (n0:A {k: 0}), (n1:A {k: 1}), (n0)-[:R]->(n0), (n1)-[:R]->(n0), (n1)-[:R]->(n0)",
                       "CREATE (n0:A {k: 0}), (n1:A {k: 1}), (n1)-[:R]->(n0), (n1)-[:R]->(n0)"};
    String[] writes = {"MATCH ()-[r]->() DELETE r", "MATCH (n) OPTIONAL MATCH (n)-[r]-() DELETE r", "MATCH (n) OPTIONAL MATCH (n)-[r]-() DELETE r, n"};
    for (String su : setups) for (String w : writes) {
      StringBuilder sb = new StringBuilder("RESULT ").append(su.contains("(n0)-[:R]->(n0)") ? "loop+twins" : "twins     ").append(" | ").append(String.format("%-48s", w));
      for (String decl : new String[]{"", "LIGHTWEIGHT", "UNIDIRECTIONAL LIGHTWEIGHT"}) {
        final DatabaseFactory f = new DatabaseFactory(a[0] + "/t"); if (f.exists()) f.open().drop(); final Database db = f.create();
        db.command("sql", "CREATE VERTEX TYPE A"); db.command("sql", "CREATE EDGE TYPE R" + (decl.isEmpty() ? "" : " " + decl));
        db.transaction(() -> db.command("opencypher", su).close());
        String r; try { db.transaction(() -> db.command("opencypher", w).close()); r = "ok"; } catch (Throwable t) { r = "ERR"; }
        long out, in, n; try (ResultSet rs = db.query("opencypher", "MATCH ()-[r]->() RETURN count(r) AS c")) { out = ((Number) rs.next().getProperty("c")).longValue(); }
        try (ResultSet rs = db.query("opencypher", "MATCH ()<-[r]-() RETURN count(r) AS c")) { in = ((Number) rs.next().getProperty("c")).longValue(); }
        try (ResultSet rs = db.query("opencypher", "MATCH (x) RETURN count(x) AS c")) { n = ((Number) rs.next().getProperty("c")).longValue(); }
        sb.append(String.format(" | %s: %s nodes=%d out=%d in=%d", decl.isEmpty() ? "plain" : decl.replace("UNIDIRECTIONAL ", "UNI-"), r, n, out, in));
        db.drop();
      }
      System.out.println(sb);
    }
  }
}
