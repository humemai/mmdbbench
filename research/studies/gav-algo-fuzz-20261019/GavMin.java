// REMOVE WHEN: the Graph Analytical View transient deleted-vertex bug (seed 286 reduction, 2026-10-19) is fixed or reported and verified.
// java GavMin.java <dir> <repeats> [-Dpad=N -Dskip=3,4 -Dmode=SYNCHRONOUS -Dqall=1 -Dsleep=ms]
// Replays a fixed tx list with a view; after the last tx, queries algo.wcc once and counts null-node rows / wrong row count.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

public class GavMin {
  // each tx: ops "CV a id w s" | "DV a" | "CEK a b" | "CEL a b [light]" | "SP a prop"
  static final String[][] TX = {
    {"CV 0", "CV 1", "CV 2", "CV 3"},                      // 0 base
    {"SPS 2 s b0", "CEL 0 3 light"},                       // 1 base (light edge L 0->3)
    {"SPW 0 0.4", "SPW 1 0.1"},                            // 2
    {"CEK 3 1"},                                           // 3
    {"SPI 0 7", "CEL 2 0", "SPS 0 0", "DV 0"},             // 4
    {"SPW 2 0.1", "SPW 3 1.0", "CV 4", "DV 2", "CV 5"},    // 5
    {"CEL 5 1", "CEK 1 4", "SPI 3 7", "DV 5", "CV 6"},     // 6
  };
  static Database db; static Map<Integer, RID> vs = new HashMap<>();
  static void op(String s) {
    String[] p = s.split(" ");
    switch (p[0]) {
      case "CV" -> { var v = db.newVertex("P"); v.set("id", 1L); v.set("w", 0.5); v.set("s", "a"); v.save(); vs.put(Integer.parseInt(p[1]), v.getIdentity()); }
      case "DV" -> { RID r = vs.remove(Integer.parseInt(p[1])); if (r != null) r.asVertex().delete(); }
      case "CEK", "CEL" -> { RID f = vs.get(Integer.parseInt(p[1])), t = vs.get(Integer.parseInt(p[2])); if (f == null || t == null) return;
        if (p.length > 3) f.asVertex().newLightEdge("L", t); else { var e = f.asVertex().newEdge(p[0].equals("CEK") ? "K" : "L", t); if (p[0].equals("CEK")) e.set("ep", 5L); e.save(); } }
      case "SPW" -> { RID r = vs.get(Integer.parseInt(p[1])); if (r == null) return; var m = r.asVertex().modify(); m.set("w", Double.parseDouble(p[2])); m.save(); }
      case "SPI" -> { RID r = vs.get(Integer.parseInt(p[1])); if (r == null) return; var m = r.asVertex().modify(); m.set("id", Long.parseLong(p[2])); m.save(); }
      case "SPS" -> { RID r = vs.get(Integer.parseInt(p[1])); if (r == null) return; var m = r.asVertex().modify(); m.set("s", p[2]); m.save(); }
    }
  }
  static String check(String what) {
    long expect; try (ResultSet rs = db.query("sql", "SELECT (SELECT count(*) FROM P) + (SELECT count(*) FROM Q) AS c")) { expect = ((Number) rs.next().getProperty("c")).longValue(); }
    int rows = 0, nul = 0;
    try (ResultSet rs = db.query("opencypher", "CALL algo.wcc() YIELD node, componentId RETURN id(node) AS n, componentId AS c")) { while (rs.hasNext()) { Result r = rs.next(); rows++; if (r.getProperty("n") == null) nul++; } }
    return (rows != expect || nul > 0) ? what + ": rows=" + rows + " expected=" + expect + " nullNodes=" + nul : null;
  }
  public static void main(String[] a) throws Exception {
    String dir = a[0]; int reps = Integer.parseInt(a[1]); int pad = Integer.getInteger("pad", 0); String mode = System.getProperty("mode", "SYNCHRONOUS");
    Set<Integer> skip = new HashSet<>(); for (String s : System.getProperty("skip", "").split(",")) if (!s.isEmpty()) skip.add(Integer.parseInt(s));
    Set<String> skipOp = new HashSet<>(Arrays.asList(System.getProperty("skipop", "").split(","))); boolean qall = System.getProperty("qall") != null; int sleep = Integer.getInteger("sleep", 0);
    int first = 0, bad = 0, persistent = 0;
    for (int rep = 0; rep < reps; rep++) {
      DatabaseFactory f = new DatabaseFactory(dir + "/r" + rep); if (f.exists()) f.open().drop(); db = f.create(); vs.clear();
      db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE VERTEX TYPE Q"); db.command("sql", "CREATE EDGE TYPE K"); db.command("sql", "CREATE EDGE TYPE L");
      if (pad > 0) { db.begin(); for (int i = 0; i < pad; i++) db.newVertex("Q").set("id", (long) i).save(); db.commit(); }
      boolean made = false; String res = null;
      for (int i = 0; i < TX.length; i++) {
        if (skip.contains(i)) continue;
        if (i >= 2 && !made) { db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P, Q) EDGE TYPES (K, L) PROPERTIES (id, w, s) EDGE PROPERTIES (ep) UPDATE MODE " + mode).close();
          GraphAnalyticalViewRegistry.get(db, "gav").awaitReady(60, TimeUnit.SECONDS); made = true; }
        db.begin(); for (int k = 0; k < TX[i].length; k++) if (!skipOp.contains(i + "." + k)) op(TX[i][k]); db.commit();
        if (sleep > 0) Thread.sleep(sleep);
        if (made && (qall || i == TX.length - 1)) { String r = check("after tx " + i); if (r != null && res == null) res = r; if (r != null) break; }
      }
      if (res != null) { bad++; Thread.sleep(1500); String again = check("again"); if (again != null) { persistent++; res += " PERSISTENT " + again; } if (bad <= 3) System.out.println("RESULT rep " + rep + " " + res); }
      db.drop();
    }
    System.out.println("RESULT SUMMARY reps=" + reps + " wrong=" + bad + " persistent=" + persistent + " pad=" + pad + " mode=" + mode + " skip=" + skip + " qall=" + qall + " java=" + System.getProperty("java.version"));
    System.out.println("RESULT DONE");
  }
}
