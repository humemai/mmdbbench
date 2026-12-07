// REMOVE WHEN: the commits-right-after-CREATE finding (fuzz candidate A, 2026-10-19; cf. closed #8378) is filed and verified on its fix.
// The minimized fuzz sequence, repeated: P/Q vertices, a regular L edge v0 -> v2, a K self-loop on a Q vertex, a K edge v5 -> v6;
// CREATE GRAPH ANALYTICAL VIEW (SYNCHRONOUS) and then, with or without a wait, four committed transactions: delete v0, create a,
// delete v6, create b plus a regular L edge a -> b. One L edge remains. Prints how many repeats the view answers wrong
// once READY.   java GavBuildHandoff.java <dir> <SYNCHRONOUS|ASYNCHRONOUS> <wait ms after CREATE> <repeats>
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.concurrent.TimeUnit;

public class GavBuildHandoff {
  static long cnt(Database db, String lang, String q) { try (ResultSet rs = db.query(lang, q)) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  public static void main(String[] a) throws Exception {
    String mode = a[1]; int wait = Integer.parseInt(a[2]), reps = Integer.parseInt(a[3]);
    System.out.println("RESULT java=" + System.getProperty("java.version") + " mode=" + mode + " wait=" + wait + " ms");
    int wrong = 0, wrongReopen = 0, stuck = 0; String status = "", stuckStatus = "";
    for (int rep = 0; rep < reps; rep++) {
      DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
      for (String s : new String[] { "CREATE VERTEX TYPE P", "CREATE VERTEX TYPE Q", "CREATE EDGE TYPE K", "CREATE EDGE TYPE L" }) db.command("sql", s).close();
      db.begin();
      MutableVertex v0 = db.newVertex("P").set("id", 2L).save(), v1 = db.newVertex("Q").set("id", 6L).save(), v2 = db.newVertex("P").set("id", 6L).save();
      v0.newEdge("L", v2).save(); v1.newEdge("K", v1).save();
      MutableVertex v5 = db.newVertex("Q").set("id", 6L).save(), v6 = db.newVertex("P").set("id", 5L).save(); v5.newEdge("K", v6).save();
      db.commit();
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P, Q) EDGE TYPES (K, L) PROPERTIES (id) UPDATE MODE " + mode).close();
      GraphAnalyticalView v = GraphAnalyticalViewRegistry.get(db, "gav"); if (rep == 0) status = String.valueOf(v.getStatus());
      if (wait > 0) Thread.sleep(wait);
      db.begin(); v0.delete(); db.commit();
      db.begin(); MutableVertex x = db.newVertex("P").set("id", 2L).save(); db.commit();
      db.begin(); v6.delete(); db.commit();
      db.begin(); MutableVertex y = db.newVertex("P").set("id", 4L).save(); x.newEdge("L", y).save(); db.commit();
      if (!v.awaitReady(60, TimeUnit.SECONDS)) { stuck++; stuckStatus = String.valueOf(v.getStatus()); db.close(); f.open().drop(); continue; } Thread.sleep(500);
      long exp = cnt(db, "sql", "SELECT count(*) AS c FROM L"), got = cnt(db, "opencypher", "MATCH ()-[r:L]->() RETURN count(r) AS c");
      if (got != exp) { wrong++; if (wrong == 1) System.out.println("RESULT first wrong repeat " + rep + ": MATCH ()-[r:L]->() RETURN count(r) -> " + got + ", records " + exp); }
      db.close(); db = f.open(); GraphAnalyticalViewRegistry.get(db, "gav").awaitReady(60, TimeUnit.SECONDS); Thread.sleep(500);
      if (cnt(db, "opencypher", "MATCH ()-[r:L]->() RETURN count(r) AS c") != exp) wrongReopen++;
      db.drop();
    }
    System.out.println("RESULT status right after CREATE: " + status + " | wrong once READY: " + wrong + " of " + reps + " | wrong after reopen: " + wrongReopen + " of " + reps + " | not READY within 60 s: " + stuck + (stuck > 0 ? " (status " + stuckStatus + ")" : ""));
    System.out.println("RESULT DONE");
  }
}
