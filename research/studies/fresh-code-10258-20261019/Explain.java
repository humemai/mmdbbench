// REMOVE WHEN: the 10258 triangle push-down review is answered.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
public class Explain {
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    db.command("sql","CREATE VERTEX TYPE L1"); db.command("sql","CREATE VERTEX TYPE L3 EXTENDS L1"); db.command("sql","CREATE EDGE TYPE T");
    db.begin(); com.arcadedb.database.RID[] r = new com.arcadedb.database.RID[6];
    for (int i=0;i<6;i++){ var v=db.newVertex(i%2==0?"L1":"L3").set("id",(long)i); v.save(); r[i]=v.getIdentity(); }
    for (int i=0;i<6;i++) for(int j=i+1;j<6;j++) r[i].asVertex().newEdge("T", r[j]).save(); db.commit();
    for (int pass=0; pass<2; pass++) { if (pass==1) { db.command("sql","CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (L1, L3) EDGE TYPES (T) PROPERTIES (id) UPDATE MODE OFF"); try{Thread.sleep(4000);}catch(Exception e){} } System.out.println("PASS view="+pass);
    String[] qs = {
      "MATCH (a)-[:T]-(b)-[:T]-(c)-[:T]-(a) RETURN count(*) AS n",
      "MATCH (a:L1)-[:T]-(b:L1)-[:T]-(c:L1)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n",
      "MATCH (a:L1)-[:T]-(b:L1)-[:T]-(c:L1)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id WITH a,b,c RETURN count(*) AS n",
      "MATCH (a:L1)-[:T]-(b:L1)-[:T]-(c:L1)-[:T]-(a) WITH a,b,c RETURN count(*) AS n",
      "MATCH (a:L1)-[:T]-(b:L1)-[:T]-(c:L1)-[:T]-(a) RETURN count(a) AS n",
      "MATCH (a:L1)-[:T]-(b:L1)-[:T]-(c:L1)-[:T]-(a) RETURN count(DISTINCT a) AS n",
      "MATCH (a:L1)-[:T]-(b:L1)-[:T]-(c:L1)-[:T]-(a) WHERE a.id < b.id < c.id RETURN count(*) AS n",
      "MATCH (a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND NOT (b.id >= c.id) RETURN count(*) AS n",
      "MATCH (a)-[:T]-(b)-[:T]-(c)-[:T]-(a) WHERE a.id < b.id AND b.id < c.id AND a <> c RETURN count(*) AS n",
    };
    for (String q : qs) try (ResultSet rs = db.query("opencypher","EXPLAIN "+q)) {
      String p = rs.getExecutionPlan().map(pl->pl.prettyPrint(0,2)).orElse(""); System.out.println(q+"\n   -> "+(p.contains("COUNT TRIANGLES")?"PUSHDOWN":"no"));
    } catch (Throwable t) { System.out.println(q+" ERR "+t); }
    }
    db.drop();
  }
}
