// REMOVE WHEN: the Graph Analytical View count after a lightweight-edge vertex delete (fuzz seed 115, 2026-10-19) is filed and verified on its fix.
// java GavLightLoop.java <dir> <SYNCHRONOUS|ASYNCHRONOUS|none>   variants of the minimized fuzz sequence; prints the L edge count (expected from records vs openCypher)
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class GavLightLoop {
  static long cnt(Database db, String q) { try (ResultSet rs = db.query("opencypher", q)) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  static void probe(Database db, boolean on) { if (on) for (String t : new String[] { "K", "L" }) cnt(db, "MATCH ()-[r:" + t + "]->() RETURN count(r) AS c"); }
  public static void main(String[] a) throws Exception {
    String mode = a[1]; boolean probes = a.length > 2 && a[2].equals("probe"); boolean sleepAfterBuild = !(a.length > 3 && a[3].equals("nosleep"));
    System.out.println("RESULT probes=" + probes + " java=" + System.getProperty("java.version") + " view=" + mode);
    // variant flags: light first edge, delete other vertex step, extra K pair, self loop
    for (String variant : new String[] { "full", "regularFirstEdge", "noExtraKPair", "noTx10Delete", "plainTarget(not selfloop)", "noFirstEdge", "tx9Skipped" }) {
      DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE VERTEX TYPE Q"); db.command("sql", "CREATE EDGE TYPE K"); db.command("sql", "CREATE EDGE TYPE L");
      db.begin();
      MutableVertex v0 = db.newVertex("P").set("id", 2L).save(); MutableVertex v1 = db.newVertex("Q").set("id", 6L).save(); MutableVertex v2 = db.newVertex("P").set("id", 6L).save();
      if (!variant.equals("noFirstEdge")) { if (variant.equals("regularFirstEdge")) v0.newEdge("L", v2).save(); else v0.newLightEdge("L", v2); }
      v1.newEdge("K", v1).save();
      MutableVertex v5 = db.newVertex("Q").set("id", 6L).save(); MutableVertex v6 = db.newVertex("P").set("id", 5L).save();
      if (!variant.equals("noExtraKPair")) v5.newEdge("K", v6).save();
      db.commit(); probe(db, probes);
      if (!mode.equals("none")) { db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P, Q) EDGE TYPES (K, L) PROPERTIES (id, w, s) EDGE PROPERTIES (ep) UPDATE MODE " + mode); if (sleepAfterBuild) Thread.sleep(2000); else System.out.println("RESULT   status right after CREATE: " + com.arcadedb.graph.olap.GraphAnalyticalViewRegistry.get(db, "gav").getStatus()); }
      if (variant.equals("reopenBefore")) { db.close(); db = f.open(); Thread.sleep(2000); }
      db.begin(); v0.delete(); db.commit(); probe(db, probes);
      MutableVertex v15 = null;
      if (!variant.equals("tx9Skipped")) { db.begin(); v15 = db.newVertex("P").set("id", 2L).save(); db.commit(); probe(db, probes); }
      if (!variant.equals("noTx10Delete")) { db.begin(); v6.delete(); db.commit(); probe(db, probes); }
      db.begin(); MutableVertex v23 = db.newVertex("P").set("id", 4L).save();
      MutableVertex tgt = variant.startsWith("plainTarget") ? v23 : v15;
      MutableVertex src = v15 != null ? v15 : v23; if (tgt == null) tgt = v23;
      src.newEdge("L", tgt).save(); db.commit(); probe(db, probes);
      long expected = 0;
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM L")) { expected = ((Number) rs.next().getProperty("c")).longValue(); }
      long got = cnt(db, "MATCH ()-[r:L]->() RETURN count(r) AS c");
      System.out.println("RESULT " + variant + " | cntL cypher=" + got + " sql(records)=" + expected + (got == expected ? "" : "   WRONG"));
      if (!mode.equals("none")) { var gv = com.arcadedb.graph.olap.GraphAnalyticalViewRegistry.get(db, "gav"); boolean rdy = gv.awaitReady(60, java.util.concurrent.TimeUnit.SECONDS); Thread.sleep(2000); long g2 = cnt(db, "MATCH ()-[r:L]->() RETURN count(r) AS c");
        System.out.println("RESULT " + variant + " | after the build finished (ready=" + rdy + ", status=" + gv.getStatus() + ") cntL cypher=" + g2 + (g2 == expected ? "" : "   WRONG-LATE")); }
      db.close(); db = f.open(); Thread.sleep(2000);
      got = cnt(db, "MATCH ()-[r:L]->() RETURN count(r) AS c");
      System.out.println("RESULT " + variant + " | after reopen cntL cypher=" + got + (got == expected ? "" : "   WRONG"));
      db.drop();
    }
    System.out.println("RESULT DONE");
  }
}
