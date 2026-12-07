// REMOVE WHEN: the stale Graph Analytical View property finding is filed and verified on its fix (2026-10-19).
// A path 2 -> 3 -> 4 of P vertices over K edges, with a Graph Analytical View holding `id` (UPDATE MODE from args).
// One committed edit to the middle vertex's id after the view is built; then each query with its expected answer,
// the expected one computed from the records, before and after a close and reopen.   java GavStaleProp.java <dir> <SYNCHRONOUS|ASYNCHRONOUS|none>
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class GavStaleProp {
  static String q(Database db, String s) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", s)) { while (rs.hasNext()) { Result r = rs.next(); out.add(r.getPropertyNames().stream().sorted().map(k -> k + "=" + r.getProperty(k)).toList().toString()); } }
    Collections.sort(out); return String.join(" ", out);
  }
  public static void main(String[] a) throws Exception {
    String mode = a[1];
    System.out.println("RESULT java=" + System.getProperty("java.version") + " view=" + mode);
    String[][] queries = {
      { "MATCH (x:P)-[:K]->(y:P) WHERE x.id < y.id RETURN count(*) AS n", null },
      { "MATCH (x:P)-[:K]->(y:P) RETURN x.id AS xi, y.id AS yi", null },
      { "MATCH (x:P)-[:K]->(y:P) WHERE y.id = 3 RETURN count(*) AS n", null },
      { "MATCH (n:P) WHERE n.id = 3 RETURN count(*) AS n", null } };
    for (String edit : new String[] { "REMOVE id", "SQL UPDATE REMOVE id", "Cypher REMOVE y.id", "SET id = 10", "SET id = null", "no edit" }) {
      DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE EDGE TYPE K");
      RID[] r = new RID[3];
      db.begin(); for (int i = 0; i < 3; i++) { var v = db.newVertex("P").set("id", (long) (2 + i)); v.save(); r[i] = v.getIdentity(); }
      r[0].asVertex().newEdge("K", r[1]).save(); r[1].asVertex().newEdge("K", r[2]).save(); db.commit();
      if (!mode.equals("none")) { db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P) EDGE TYPES (K) PROPERTIES (id) UPDATE MODE " + mode); Thread.sleep(3000); }
      if (edit.startsWith("SQL")) { db.begin(); db.command("sql", "UPDATE " + r[1] + " REMOVE id").close(); db.commit(); }
      else if (edit.startsWith("Cypher")) { db.begin(); db.command("opencypher", "MATCH (y:P) WHERE id(y) = '" + r[1] + "' REMOVE y.id").close(); db.commit(); }
      else {
        db.begin(); var m = r[1].asVertex().modify();
        switch (edit) { case "REMOVE id" -> m.remove("id"); case "SET id = 10" -> m.set("id", 10L); case "SET id = null" -> m.set("id", (Object) null); default -> {} }
        m.save(); db.commit();
      }
      Thread.sleep(3000);
      // expected answers from the records (no Cypher), openCypher semantics: a comparison with null is not true
      Long[] id = new Long[3]; for (int i = 0; i < 3; i++) { Object o = r[i].asVertex().get("id"); id[i] = o == null ? null : ((Number) o).longValue(); }
      int lt = 0; for (int i = 0; i < 2; i++) if (id[i] != null && id[i + 1] != null && id[i] < id[i + 1]) lt++;
      queries[0][1] = "[n=" + lt + "]";
      List<String> rows = new ArrayList<>(List.of("[xi=" + id[0] + ", yi=" + id[1] + "]", "[xi=" + id[1] + ", yi=" + id[2] + "]")); Collections.sort(rows); queries[1][1] = String.join(" ", rows);
      queries[2][1] = "[n=" + ((id[1] != null && id[1] == 3 ? 1 : 0) + (id[2] != null && id[2] == 3 ? 1 : 0)) + "]";
      int eq3 = 0; for (Long x : id) if (x != null && x == 3) eq3++; queries[3][1] = "[n=" + eq3 + "]";
      for (String phase : new String[] { "after commit", "after reopen" }) {
        if (phase.equals("after reopen")) { db.close(); db = f.open(); Thread.sleep(3000); }
        for (String[] qe : queries) {
          String got = q(db, qe[0]);
          System.out.println("RESULT " + edit + " | " + phase + " | " + qe[0] + " -> " + got + (got.equals(qe[1]) ? "" : "   WRONG, expected " + qe[1]));
        }
      }
      db.drop();
    }
  }
}
