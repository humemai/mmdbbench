import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/** search: tiny random graphs where the partitioned triangle count(*) differs from count(p1) (same rows). Prints the smallest failing graphs. */
public class TriSearch {
  static final String PRE = "MATCH (t:Tag) MATCH (p1:Person)-[:HAS_INTEREST]->(t) MATCH (p2:Person)-[:HAS_INTEREST]->(t) MATCH (p3:Person)-[:HAS_INTEREST]->(t) MATCH (p1)-[:KNOWS]-(p2)-[:KNOWS]-(p3)-[:KNOWS]-(p1) RETURN ";
  public static void main(final String[] args) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(args[0] + "/d");
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE Person"); db.command("sql", "CREATE VERTEX TYPE Tag");
    db.command("sql", "CREATE EDGE TYPE KNOWS"); db.command("sql", "CREATE EDGE TYPE HAS_INTEREST");
    int best = 1 << 30; int found = 0;
    for (int it = 0; it < 4000 && found < 6; it++) {
      final Random r = new Random(it);
      final int np = 3 + r.nextInt(2), nt = 1 + r.nextInt(2);
      final int mode = r.nextInt(4); // 0 plain, 1 allow parallel, 2 allow loops, 3 both
      final List<int[]> kn = new ArrayList<>(), hi = new ArrayList<>();
      final int nk = 3 + r.nextInt(5), nh = np + r.nextInt(4);
      for (int i = 0; i < nk; i++) { int a = r.nextInt(np), b = r.nextInt(np); if (a == b && (mode & 2) == 0) continue; if ((mode & 1) == 0) { boolean dup = false; for (int[] e : kn) if (e[0] == a && e[1] == b) dup = true; if (dup) continue; } kn.add(new int[] {a, b}); }
      for (int i = 0; i < nh; i++) { int a = r.nextInt(np), b = r.nextInt(nt); if ((mode & 1) == 0) { boolean dup = false; for (int[] e : hi) if (e[0] == a && e[1] == b) dup = true; if (dup) continue; } hi.add(new int[] {a, b}); }
      db.transaction(() -> { db.command("sql", "DELETE FROM KNOWS UNSAFE"); db.command("sql", "DELETE FROM HAS_INTEREST UNSAFE"); db.command("sql", "DELETE FROM Person UNSAFE"); db.command("sql", "DELETE FROM Tag UNSAFE");
        final MutableVertex[] p = new MutableVertex[np], t = new MutableVertex[nt];
        for (int i = 0; i < np; i++) p[i] = db.newVertex("Person").set("id", i).save();
        for (int i = 0; i < nt; i++) t[i] = db.newVertex("Tag").set("id", i).save();
        for (int[] e : kn) p[e[0]].newEdge("KNOWS", p[e[1]]);
        for (int[] e : hi) p[e[0]].newEdge("HAS_INTEREST", t[e[1]]); });
      final long a = q(db, PRE + "count(*) AS n"), b = q(db, PRE + "count(p1) AS n");
      if (a != b) { found++; final int size = kn.size() + hi.size();
        System.out.println("FAIL it=" + it + " mode=" + mode + " count(*)=" + a + " count(p1)=" + b + " persons=" + np + " tags=" + nt + " KNOWS=" + str(kn) + " HAS_INTEREST=" + str(hi)); }
    }
    db.close(); System.exit(0);
  }
  static String str(List<int[]> l) { StringBuilder sb = new StringBuilder(); for (int[] e : l) sb.append(e[0]).append('>').append(e[1]).append(' '); return sb.toString().trim(); }
  static long q(Database db, String s) { try (ResultSet rs = db.query("opencypher", s)) { return ((Number) rs.next().getProperty("n")).longValue(); } }
}
