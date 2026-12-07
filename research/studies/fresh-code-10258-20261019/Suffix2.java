// REMOVE WHEN: the 10258 triangle push-down review is answered.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
/** Same graph, query variants around the single-MATCH triangle; prints  pd=Y/N | query | result.  Diff the output of two jars. */
public class Suffix2 {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    int view = Integer.parseInt(a[1]);
    db.command("sql","CREATE VERTEX TYPE L1"); db.command("sql","CREATE VERTEX TYPE L3 EXTENDS L1"); db.command("sql","CREATE EDGE TYPE T");
    Random r = new Random(5); int n = 14; RID[] rid = new RID[n];
    db.begin();
    for (int i=0;i<n;i++){ var v=db.newVertex(i%3==0?"L3":"L1"); if (i%5!=4) v.set("id",(long)i); if (i%4!=3) v.set("w",(long)(i%3)); v.save(); rid[i]=v.getIdentity(); }
    for (int k=0;k<45;k++){ int x=r.nextInt(n), y=r.nextInt(n); rid[x].asVertex().newEdge("T", rid[y]).save(); }
    db.commit();
    if (view==1) { db.command("sql","CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (L1, L3) EDGE TYPES (T) PROPERTIES (id, w) UPDATE MODE OFF"); Thread.sleep(5000); }
    String[] pats = {"(a)-[:T]-(b)-[:T]-(c)-[:T]-(a)", "(a:L1)-[:T]-(b:L1)-[:T]-(c:L1)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id",
      "(a:L1:L3)-[:T]-(b:L1:L3)-[:T]-(c:L1:L3)-[:T]-(a)", "(a:L1&L3)-[:T]-(b:L1&L3)-[:T]-(c:L1&L3)-[:T]-(a)", "(a:L1|L3)-[:T]-(b:L1|L3)-[:T]-(c:L1|L3)-[:T]-(a)", "(a:!L3)-[:T]-(b:!L3)-[:T]-(c:!L3)-[:T]-(a)", "(a:%)-[:T]-(b:%)-[:T]-(c:%)-[:T]-(a)",
      "(a)-[:T|U]-(b)-[:T|U]-(c)-[:T|U]-(a)", "(a)-[:T*1..1]-(b)-[:T]-(c)-[:T]-(a)", "(a)-[r:T]-(b)-[:T]-(c)-[:T]-(a)", "(a)-[:T {p:1}]-(b)-[:T]-(c)-[:T]-(a)", "(a)<-[:T]->(b)<-[:T]->(c)<-[:T]->(a)", "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id AND a.id < c.id",
      "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id AND true", "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE (a.id < b.id AND b.id < c.id)", "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id OR a.id > b.id AND b.id > c.id",
      "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id AND a.id <> 5", "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < 100", "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id + 0 < b.id AND b.id < c.id",
      "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id AND NOT a.id = c.id", "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id AND a.id IS NOT NULL", "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id < c.id",
      "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id AND id(a) <> id(c)", "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE id(a) < id(b) AND id(b) < id(c)", "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id AND a:L3",
      "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a)-[:T]-(d)", "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a), (b)-[:T]-(d)", "p = (a)-[:T]-(b)-[:T]-(c)-[:T]-(a)", "(a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id AND $x = 1"};
    String[] mids = {""};
    String[] pre = {"", "UNWIND [1,2] AS u ", "WITH 1 AS z ", "WITH 1 AS z WHERE z = 2 ", "CALL { RETURN 1 AS q UNION ALL RETURN 2 AS q } ", "UNWIND [] AS u ", "OPTIONAL "};
    String[] rets = {"count(*) AS n", "count(*) AS n, 7 AS k"};
    for (String pr : pre) for (String p : pats) for (String m : mids) for (String ret : rets) {
      // the WHERE belongs to the MATCH, so the mid goes after it
      String q = pr.equals("OPTIONAL ") ? "OPTIONAL MATCH " + p + " RETURN " + ret : pr + "MATCH " + p + " RETURN " + ret;
      String pd = "?", res;
      try (ResultSet rs = db.query("opencypher","EXPLAIN "+q, Map.of("x",1))) { pd = rs.getExecutionPlan().map(pl->pl.prettyPrint(0,2)).orElse("").contains("COUNT TRIANGLES") ? "Y" : "N"; } catch (Throwable t) { pd = "E"; }
      try (ResultSet rs = db.query("opencypher", q, Map.of("x",1))) { StringBuilder sb = new StringBuilder(); while (rs.hasNext()) { Result x = rs.next(); sb.append(new TreeMap<>(x.toMap())).append(';'); } res = sb.toString(); }
      catch (Throwable t) { res = "ERR " + t.getClass().getSimpleName(); }
      System.out.println("pd=" + pd + " | " + q + " | " + res);
    }
    db.drop();
  }
}
