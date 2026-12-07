// REMOVE WHEN: the Graph Analytical View transient null node in algo.* right after commits that follow an edge-property update (background compaction) is filed and verified on its fix.
// java GavSlotReuse.java <dir> <SYNCHRONOUS|ASYNCHRONOUS> <repeats> <vertices> <variant> ; RESULT lines only; ends with RESULT DONE.
// variant: full = (edge-property update on a base edge, then edge+delete+create commits); noprop = same without the property update (no compaction).
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

public class GavSlotReuse {
  static List<String> q(Database db) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", "CALL algo.wcc(['K']) YIELD node, componentId RETURN id(node) AS n")) { while (rs.hasNext()) out.add(String.valueOf(rs.next().<Object>getProperty("n"))); } catch (Throwable e) { out.add("EXC " + e); }
    return out;
  }
  public static void main(String[] a) throws Exception {
    String mode = a[1]; int reps = Integer.parseInt(a[2]), nv = Integer.parseInt(a[3]); String variant = a[4];
    System.out.println("RESULT java=" + System.getProperty("java.version") + " mode=" + mode + " vertices=" + nv + " variant=" + variant);
    int bad = 0, badAfter = 0, nulls = 0; String sample = "";
    for (int r = 0; r < reps; r++) {
      DatabaseFactory f = new DatabaseFactory(a[0] + "/db"); if (f.exists()) f.open().drop(); Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE EDGE TYPE K");
      db.begin(); List<RID> vs = new ArrayList<>(); List<Edge> es = new ArrayList<>();
      for (int i = 0; i < nv; i++) vs.add(db.newVertex("P").set("id", (long) i).save().getIdentity());
      for (int i = 0; i + 1 < nv; i += 2) es.add(vs.get(i).asVertex().newEdge("K", vs.get(i + 1)).set("ep", 1L).save());
      db.commit();
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P) EDGE TYPES (K) PROPERTIES (id) EDGE PROPERTIES (ep) UPDATE MODE " + mode).close(); GraphAnalyticalViewRegistry.get(db, "gav").awaitReady(120, TimeUnit.SECONDS);
      if (variant.equals("full")) { db.begin(); es.get(0).modify().set("ep", 5L).save(); db.commit(); }
      var x = vs.get(1).asVertex(); boolean wrongHere = false;
      int rounds = variant.equals("loop") || variant.equals("loopnoprop") ? 60 : 1;
      if (variant.equals("loop")) { db.begin(); es.get(0).modify().set("ep", 5L).save(); db.commit(); }
      for (int k = 0; k < rounds && !wrongHere; k++) {
        db.begin(); var y = db.newVertex("P").set("id", -2L).save(); db.commit();
        db.begin(); x.newEdge("K", y); y.delete(); db.newVertex("P").set("id", -1L).save(); db.commit();
        List<String> x1 = q(db); long live = db.countType("P", true);
        if (x1.contains("null") || x1.size() != live || x1.get(0).startsWith("EXC")) { wrongHere = true; bad++; nulls += Collections.frequency(x1, "null"); if (sample.isEmpty()) sample = "round=" + k + " rows=" + x1.size() + " expected=" + live + " nulls=" + Collections.frequency(x1, "null");
          Thread.sleep(1500); List<String> x2 = q(db); if (x2.contains("null") || x2.size() != db.countType("P", true)) badAfter++; }
      }
      db.drop();
    }
    System.out.println("RESULT wrong=" + bad + "/" + reps + " stillWrongAfter1.5s=" + badAfter + " sample=" + sample);
    System.out.println("RESULT DONE");
  }
}
