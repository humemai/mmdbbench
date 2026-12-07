// REMOVE WHEN: candidates filed or dropped. PR 10116: an edge vetoed by a before-create listener is a typed refusal. Probes what a refused edge leaves behind: out list, in list, edge count, Cypher/SQL traversal must agree, in the same transaction and after commit.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.event.BeforeRecordCreateListener;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.database.RID;
import java.util.*;

public class P10116_EdgeVeto {
  static Database db; static int bad = 0; static volatile boolean veto = false; static volatile long vetoW = -1;
  static void line(String name, Object actual, Object expected) {
    boolean ok = Objects.equals(String.valueOf(actual), String.valueOf(expected)); if (!ok) bad++;
    System.out.println("CASE " + name + " | actual=" + actual + " | expected=" + expected + (ok ? "" : " | BAD"));
  }
  static long scalar(String lang, String q) { try (var rs = db.query(lang, q)) { Object o = rs.next().getProperty("c"); return o == null ? -1 : ((Number) o).longValue(); } catch (Exception e) { return -999; } }
  /** out entries of every vertex, in entries of every vertex, E records, SQL traversal, Cypher traversal */
  static String state() {
    long out = 0, in = 0;
    try (var rs = db.query("sql", "SELECT FROM V")) { while (rs.hasNext()) { Vertex v = rs.next().getVertex().get(); out += v.countEdges(Vertex.DIRECTION.OUT, "E"); in += v.countEdges(Vertex.DIRECTION.IN, "E"); } }
    return "out=" + out + " in=" + in + " records=" + db.countType("E", true) + " sqlOut=" + scalar("sql", "SELECT sum(out('E').size()) AS c FROM V") + " cypher=" + scalar("opencypher", "MATCH (x:V)-[r:E]->(y:V) RETURN count(r) AS c");
  }
  static String attempt(Runnable r) { try { r.run(); return "ok"; } catch (Exception e) { return e.getClass().getSimpleName(); } }
  static void fresh() { db.transaction(() -> { db.command("sql", "DELETE FROM E").close(); }); }

  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE VERTEX TYPE V").close(); db.command("sql", "CREATE PROPERTY V.id INTEGER").close(); db.command("sql", "CREATE EDGE TYPE E").close(); db.command("sql", "CREATE PROPERTY E.w LONG").close();
    db.getSchema().getType("E").getEvents().registerListener((BeforeRecordCreateListener) rec -> !(veto && (vetoW < 0 || ((Number) rec.asEdge().get("w")).longValue() == vetoW)));
    final RID[] ids = new RID[4];
    db.transaction(() -> { for (int i = 0; i < 4; i++) ids[i] = db.newVertex("V").set("id", i).save().getIdentity(); });
    line("baseline state", state(), "out=0 in=0 records=0 sqlOut=0 cypher=0");

    for (boolean bidir : new boolean[] {true, false}) {
      // java API: refuse one edge in a transaction that creates two others
      fresh();
      veto = false; vetoW = 1;
      db.transaction(() -> {
        veto = true;
        List<String> r = new ArrayList<>();
        for (int w = 0; w < 3; w++) { final int ww = w; r.add(attempt(() -> db.lookupByRID(ids[0], true).asVertex().newEdge("E", db.lookupByRID(ids[1 + ww], true).asVertex(), bidir, new Object[] {"w", (long) ww}))); }
        System.out.println("INFO java newEdge bidirectional=" + bidir + " outcomes " + r);
        veto = false;
        System.out.println("INFO state inside the tx " + state());
      });
      veto = false; vetoW = -1;
      line("java newEdge bidirectional=" + bidir + ", edge w=1 refused, two others kept: state after commit", state(), "out=2 in=2 records=2 sqlOut=2 cypher=2");
      // every vertex's edge lists vs the records: the refused edge must be reachable from nowhere
      long w1 = scalar("sql", "SELECT count(*) AS c FROM E WHERE w = 1"), viaOut = scalar("sql", "SELECT count(*) AS c FROM (SELECT expand(outE('E')) FROM V) WHERE w = 1");
      line("java newEdge bidirectional=" + bidir + ": refused edge not reachable through outE", viaOut, 0);
    }

    // SQL CREATE EDGE with three endpoint pairs, one refused
    fresh(); vetoW = 1;
    veto = true;
    String r1 = attempt(() -> db.transaction(() -> { db.command("sql", "CREATE EDGE E FROM " + ids[0] + " TO " + ids[1] + " SET w = 0").close(); db.command("sql", "CREATE EDGE E FROM " + ids[0] + " TO " + ids[2] + " SET w = 1").close(); db.command("sql", "CREATE EDGE E FROM " + ids[0] + " TO " + ids[3] + " SET w = 2").close(); }));
    veto = false; vetoW = -1;
    System.out.println("INFO sql CREATE EDGE x3 (w=1 refused): " + r1 + " state " + state());
    line("sql CREATE EDGE x3, w=1 refused: state is all-or-nothing and consistent", state().replaceAll("[0-9]+", "N").equals("out=N in=N records=N sqlOut=N cypher=N") && state().matches("out=(\\d+) in=\\1 records=\\1 sqlOut=\\1 cypher=\\1") ? "consistent" : "INCONSISTENT " + state(), "consistent");

    // one statement creating three edges, the middle one refused
    fresh(); vetoW = 1; veto = true;
    String r2 = attempt(() -> db.transaction(() -> db.command("sql", "CREATE EDGE E FROM " + ids[0] + " TO [" + ids[1] + "," + ids[2] + "," + ids[3] + "] SET w = 1").close()));
    veto = false; vetoW = -1;
    line("sql CREATE EDGE one statement, all three refused (w=1): consistent", state().matches("out=(\\d+) in=\\1 records=\\1 sqlOut=\\1 cypher=\\1") ? "consistent " + state() : "INCONSISTENT " + state(), "consistent " + state());
    System.out.println("INFO sql one-statement outcome: " + r2 + " " + state());

    // Cypher CREATE / MERGE
    fresh(); veto = true; vetoW = -1;
    String r3 = attempt(() -> db.transaction(() -> db.command("opencypher", "MATCH (x:V {id: 0}), (y:V) WHERE y.id > 0 CREATE (x)-[:E {w: 5}]->(y)").close()));
    veto = false;
    line("cypher CREATE edge fully refused: nothing left (" + r3 + ")", state(), "out=0 in=0 records=0 sqlOut=0 cypher=0");
    fresh(); veto = true;
    String r4 = attempt(() -> db.transaction(() -> db.command("opencypher", "MATCH (x:V {id: 0}), (y:V {id: 1}) MERGE (x)-[:E {w: 5}]->(y)").close()));
    veto = false;
    line("cypher MERGE edge fully refused: nothing left (" + r4 + ")", state(), "out=0 in=0 records=0 sqlOut=0 cypher=0");
    // veto on, then off: a later create works and the lists are not poisoned
    fresh(); veto = true; attempt(() -> db.transaction(() -> db.lookupByRID(ids[0], true).asVertex().newEdge("E", db.lookupByRID(ids[1], true).asVertex(), true, new Object[] {"w", 9L}))); veto = false;
    db.transaction(() -> db.lookupByRID(ids[0], true).asVertex().newEdge("E", db.lookupByRID(ids[1], true).asVertex(), true, new Object[] {"w", 10L}));
    line("after a refused edge, the next edge between the same pair", state(), "out=1 in=1 records=1 sqlOut=1 cypher=1");
    System.out.println("SUMMARY bad=" + bad);
    db.close();
  }
}
