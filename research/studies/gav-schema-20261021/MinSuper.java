// REMOVE WHEN: the Graph Analytical View / ALTER TYPE ... SUPERTYPE bug (issue-view-supertype-wcc.md, 2026-10-21) is filed and verified fixed.
// java MinSuper.java DBDIR   (-Drep=30 -Dmode=SYNCHRONOUS -Dinserts=1 -Dedge=1 -Du=4)
// Base and U are vertex types, E1 an edge type; a view over Base and E1; ALTER TYPE U SUPERTYPE +Base (U holds -Du vertices); then -Dinserts new U vertices, each with
// an E1 edge from a Base vertex when -Dedge=1; algo.wcc(['E1']) with the view (node ids, component count), DROP GRAPH ANALYTICAL VIEW, the same call. One RESULT line per rep.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class MinSuper {
  static Database db;
  static void cmd(String s) { db.command("sql", s).close(); }
  static String status() { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) { return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none"; } }
  static void ready() throws Exception { for (int i = 0; i < 1500 && !status().equals("READY"); i++) Thread.sleep(20); }
  /** node ids and the number of components of algo.wcc(['E1']) */
  static String wcc(Set<String> ids) {
    final Set<Object> comps = new HashSet<>();
    try (ResultSet rs = db.query("opencypher", "CALL algo.wcc(['E1']) YIELD node, componentId RETURN node.id AS pid, componentId AS c")) {
      while (rs.hasNext()) { final Result r = rs.next(); ids.add(String.valueOf(r.<Object>getProperty("pid"))); comps.add(r.getProperty("c")); }
    }
    return "nodes=" + ids.size() + " components=" + comps.size();
  }
  public static void main(String[] a) throws Exception {
    final int rep = Integer.getInteger("rep", 30), inserts = Integer.getInteger("inserts", 1), nu = Integer.getInteger("u", 4); final boolean edge = !"0".equals(System.getProperty("edge", "1"));
    final String mode = System.getProperty("mode", "SYNCHRONOUS");
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber().substring(0, 10) + " java " + System.getProperty("java.version") + " mode " + mode + " inserts " + inserts + " edge " + edge + " u " + nu);
    int diff = 0;
    for (int i = 0; i < rep; i++) {
      final DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
      try {
        cmd("CREATE VERTEX TYPE Base"); cmd("CREATE VERTEX TYPE U"); cmd("CREATE EDGE TYPE E1");
        db.begin();
        for (int k = 0; k < 4; k++) cmd("INSERT INTO Base SET id = " + k);
        for (int k = 0; k < nu; k++) cmd("INSERT INTO U SET id = " + (30 + k));
        for (int k = 0; k < 3; k++) cmd("CREATE EDGE E1 FROM (SELECT FROM Base WHERE id = " + k + ") TO (SELECT FROM Base WHERE id = " + (k + 1) + ")");
        db.commit();
        cmd("CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (Base) EDGE TYPES (E1) UPDATE MODE " + mode); ready();
        cmd("ALTER TYPE U SUPERTYPE +Base");
        for (int k = 0; k < inserts; k++) {
          db.begin(); cmd("INSERT INTO U SET id = " + (130 + k)); if (edge) cmd("CREATE EDGE E1 FROM (SELECT FROM Base WHERE id = 0) TO (SELECT FROM U WHERE id = " + (130 + k) + ")"); db.commit();
        }
        ready();
        final Set<String> live = new TreeSet<>(), orc = new TreeSet<>(); final String l = wcc(live);
        cmd("DROP GRAPH ANALYTICAL VIEW g"); final String o = wcc(orc);
        final Set<String> miss = new TreeSet<>(orc); miss.removeAll(live); final boolean d = !l.equals(o); if (d) diff++;
        System.out.println("RESULT rep " + i + " view " + l + " | no view " + o + " | " + (d ? "DIFF missing " + miss : "same"));
      } finally { db.close(); new DatabaseFactory(a[0]).open().drop(); }
    }
    System.out.println("RESULT SUMMARY reps=" + rep + " differing=" + diff); System.out.println("RESULT DONE"); System.exit(0);
  }
}
