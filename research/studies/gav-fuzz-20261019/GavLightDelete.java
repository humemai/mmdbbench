// REMOVE WHEN: the Graph Analytical View count after a lightweight edge is created and its vertex deleted in one transaction (fuzz seed 157, 2026-10-19) is filed and verified on its fix.
// java GavLightDelete.java <dir> <SYNCHRONOUS|ASYNCHRONOUS|none>   prints the L edge count from openCypher and from the records, per variant
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.concurrent.TimeUnit;

public class GavLightDelete {
  static long cnt(Database db, String lang, String q) { try (ResultSet rs = db.query(lang, q)) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  public static void main(String[] a) throws Exception {
    String mode = a[1];
    System.out.println("RESULT java=" + System.getProperty("java.version") + " view=" + mode);
    String[] variants = { "slot reuse, light, target deleted same tx", "slot reuse, regular, target deleted same tx", "no slot reuse (first vertex kept), light, target deleted same tx", "slot reuse, light, target NOT deleted", "slot reuse, light, source deleted same tx", "slot reuse, light, target deleted next tx" };
    for (String variant : variants) {
      DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE EDGE TYPE L");
      db.begin(); MutableVertex first = db.newVertex("P").set("id", 3L).save(); db.commit();
      if (!mode.equals("none")) { db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P) EDGE TYPES (L) PROPERTIES (id) UPDATE MODE " + mode);
        if (!com.arcadedb.graph.olap.GraphAnalyticalViewRegistry.get(db, "gav").awaitReady(60, TimeUnit.SECONDS)) throw new IllegalStateException("view not ready"); Thread.sleep(1000); }
      db.begin(); if (variant.startsWith("slot reuse")) first.delete(); MutableVertex x = db.newVertex("P").set("id", 7L).save(); db.commit();
      db.begin(); MutableVertex y = db.newVertex("P").set("id", 9L).save(); db.commit();
      db.begin();
      if (variant.contains("light")) x.newLightEdge("L", y); else x.newEdge("L", y).save();
      if (variant.contains("target deleted same")) y.delete(); else if (variant.contains("source deleted same")) x.delete();
      db.commit();
      if (variant.contains("next tx")) { db.begin(); y.delete(); db.commit(); }
      Thread.sleep(1500);
      long expected = -1, got = cnt(db, "opencypher", "MATCH ()-[r:L]->() RETURN count(r) AS c");
      long exp2 = cnt(db, "sql", "SELECT count(*) AS c FROM P");
      System.out.println("RESULT " + variant + " | cntL cypher=" + got + " "+ " (compare with the view=none run)" + " | vertices sql=" + exp2 + " cypher=" + cnt(db, "opencypher", "MATCH (n:P) RETURN count(n) AS c"));
      db.close(); db = f.open(); Thread.sleep(2000);
      got = cnt(db, "opencypher", "MATCH ()-[r:L]->() RETURN count(r) AS c");
      System.out.println("RESULT " + variant + " | after reopen cntL cypher=" + got + "");
      db.drop();
    }
    System.out.println("RESULT DONE");
  }
}
