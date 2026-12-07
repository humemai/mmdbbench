// REMOVE WHEN: the 10258 triangle push-down review is answered.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
/** usage: Mut dbdir viewMode(none|OFF|SYNCHRONOUS|ASYNCHRONOUS). Mutations inside / after a transaction; prints the answers after every step. Diff two jars. */
public class Mut {
  static Database db;
  static final String[] QS = {
    "MATCH (a)-[:T]-(b)-[:T]-(c)-[:T]-(a) RETURN count(*) AS n",
    "MATCH (a:L1)-[:T]-(b:L1)-[:T]-(c:L1)-[:T]-(a) RETURN count(*) AS n",
    "MATCH (a:L1)-[:T]-(b:L1)-[:T]-(c:L1)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n",
    "MATCH (a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n",
    "MATCH (a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id > b.id AND b.id > c.id RETURN count(*) AS n",
    "MATCH (a:L3)-[:T]-(b:L3)-[:T]-(c:L3)-[:T]-(a) WHERE a.w < b.w AND b.w < c.w RETURN count(*) AS n",
  };
  static void show(String step) {
    StringBuilder sb = new StringBuilder(step + " :");
    for (String q : QS) { try (ResultSet rs = db.query("opencypher", q)) { sb.append(' ').append(rs.next().<Object>getProperty("n")); } catch (Throwable t) { sb.append(" ERR(").append(t.getClass().getSimpleName()).append(')'); } }
    System.out.println(sb);
  }
  static RID[] rid = new RID[16];
  static RID v(int i) { return rid[i]; }
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create(); String vm = a[1];
    db.command("sql","CREATE VERTEX TYPE L1"); db.command("sql","CREATE VERTEX TYPE L3 EXTENDS L1"); db.command("sql","CREATE EDGE TYPE T");
    db.begin();
    for (int i=0;i<12;i++){ var x=db.newVertex(i%3==0?"L3":"L1").set("id",(long)i).set("w",(long)(i%4)); x.save(); rid[i]=x.getIdentity(); }
    int[][] es = {{0,1},{1,2},{2,0},{2,3},{3,4},{4,2},{4,5},{5,6},{6,4},{6,7},{7,8},{8,6},{0,9},{9,10},{10,0},{10,11},{11,9}};
    for (int[] e : es) rid[e[0]].asVertex().newEdge("T", rid[e[1]]).save();
    db.commit();
    if (!vm.equals("none")) { db.command("sql","CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (L1, L3) EDGE TYPES (T) PROPERTIES (id, w) UPDATE MODE " + vm); Thread.sleep(5000); }
    show("initial");
    String[] steps = {"edge 1-3", "parallel 1-2", "loop 2", "id of 3 -> 'x'", "id of 4 -> null", "id of 5 -> 2.5", "delete edge 0-1", "delete vertex 6", "new vertex 12 + edges", "id of 1 -> NaN", "id of 2 -> 5 as Integer"};
    for (int s = 0; s < steps.length; s++) {
      for (int commit = 0; commit < 2; commit++) {
        db.begin();
        switch (s) {
          case 0 -> v(1).asVertex().newEdge("T", v(3)).save();
          case 1 -> v(1).asVertex().newEdge("T", v(2)).save();
          case 2 -> v(2).asVertex().newEdge("T", v(2)).save();
          case 3 -> { var m = v(3).asVertex().modify(); m.set("id", "x"); m.save(); }
          case 4 -> { var m = v(4).asVertex().modify(); m.remove("id"); m.save(); }
          case 5 -> { var m = v(5).asVertex().modify(); m.set("id", 2.5); m.save(); }
          case 6 -> { var it = v(0).asVertex().getEdges(Vertex.DIRECTION.OUT).iterator(); while (it.hasNext()) { var e = it.next(); if (e.getIn().equals(v(1))) { e.delete(); break; } } }
          case 7 -> v(6).asVertex().delete();
          case 8 -> { var x = db.newVertex("L1").set("id", 12L).set("w", 1L); x.save(); rid[12] = x.getIdentity(); x.newEdge("T", v(0)).save(); x.newEdge("T", v(1)).save(); }
          case 9 -> { var m = v(1).asVertex().modify(); m.set("id", Double.NaN); m.save(); }
          case 10 -> { var m = v(2).asVertex().modify(); m.set("id", 5); m.save(); }
        }
        show(steps[s] + (commit == 0 ? " [uncommitted]" : " [committed]"));
        if (commit == 0) { db.commit(); } else { /* keep committed state */ db.commit(); }
        if (commit == 0) show(steps[s] + " [after commit]");
        break;
      }
      Thread.sleep(300);
      show(steps[s] + " [settled]");
    }
    db.drop();
  }
}
