// REMOVE WHEN: the 10258 triangle push-down review is answered.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
/** Same graph, query variants around the single-MATCH triangle; prints  pd=Y/N | query | result.  Diff the output of two jars. */
public class Suffix {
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
    String[] pats = {"(a)-[:T]-(b)-[:T]-(c)-[:T]-(a)", "(a:L1)-[:T]-(b:L1)-[:T]-(c:L1)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id"};
    String[] mids = {"", "WITH a", "WITH a, b, c", "WITH DISTINCT a", "WITH DISTINCT a, b", "WITH a LIMIT 3", "WITH a SKIP 2", "WITH a, b, c WHERE a.id > 3", "WITH a WHERE a.w = 1",
      "WITH a ORDER BY a.id LIMIT 2", "WITH a.id AS x", "WITH a, count(*) AS k", "WITH a.w AS x", "WITH a AS z", "WITH * ", "WITH a, b, c WHERE a <> b", "WITH a ORDER BY a.id", "WITH b"};
    String[] rets = {"count(*) AS n", "count(a) AS n", "count(a.id) AS n", "count(b.id) AS n", "count(DISTINCT a) AS n", "count(*) + 1 AS n", "count(*) AS n LIMIT 0", "count(*) AS n SKIP 1", "count(*) AS n ORDER BY n",
      "count(*) AS n, 1 AS one", "sum(1) AS n", "count(1) AS n", "count(a.w) AS n", "count(*) AS n, count(*) AS m", "count(DISTINCT *) AS n", "collect(a) AS n", "count(a) = count(*) AS n", "count(*) AS n LIMIT 1", "count(NULL) AS n", "count(*) / 2 AS n"};
    for (String p : pats) for (String m : mids) for (String ret : rets) {
      // the WHERE belongs to the MATCH, so the mid goes after it
      String q = "MATCH " + p + " " + m + " RETURN " + ret;
      String pd = "?", res;
      try (ResultSet rs = db.query("opencypher","EXPLAIN "+q)) { pd = rs.getExecutionPlan().map(pl->pl.prettyPrint(0,2)).orElse("").contains("COUNT TRIANGLES") ? "Y" : "N"; } catch (Throwable t) { pd = "E"; }
      try (ResultSet rs = db.query("opencypher", q)) { StringBuilder sb = new StringBuilder(); while (rs.hasNext()) { Result x = rs.next(); sb.append(new TreeMap<>(x.toMap())).append(';'); } res = sb.toString(); }
      catch (Throwable t) { res = "ERR " + t.getClass().getSimpleName(); }
      System.out.println("pd=" + pd + " | " + q + " | " + res);
    }
    db.drop();
  }
}
