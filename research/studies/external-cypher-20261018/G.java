import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
public class G {
  static void q(Database db,String t,String c){ try(ResultSet rs=db.command("opencypher",c)){ List<String> r=new ArrayList<>(); while(rs.hasNext()) r.add(rs.next().toJSON().toString()); System.out.println("  "+t+" -> "+r); } catch(Throwable e){ System.out.println("  "+t+" EXC "+e);} }
  public static void main(String[] a){
    System.out.println("JDK "+System.getProperty("java.version")+" ArcadeDB "+com.arcadedb.Constants.getVersion());
    String[] modes={"edge.delete","db.deleteRecord","sql DELETE EDGE","cypher DELETE r","bucket.deleteRecord"};
    for(String m: modes){
      DatabaseFactory f=new DatabaseFactory(a[0]+"/db_"+m.replaceAll("\\W","_")); if(f.exists()) f.open().drop();
      Database db=f.create();
      db.getSchema().createVertexType("G"); db.getSchema().createEdgeType("LINK");
      final RID[] er=new RID[1];
      db.transaction(()->{
        MutableVertex ga=db.newVertex("G").set("name","ga").save(), gb=db.newVertex("G").set("name","gb").save(), gc=db.newVertex("G").set("name","gc").save();
        er[0]=ga.newEdge("LINK",gb).getIdentity(); ga.newEdge("LINK",gc).set("tag","t");
        ga.save();
      });
      System.out.println("== "+m+" edge "+er[0]);
      try {
        db.transaction(()->{
          switch(m){
            case "edge.delete": db.lookupByRID(er[0],true).asEdge().delete(); break;
            case "db.deleteRecord": db.deleteRecord(db.lookupByRID(er[0],true)); break;
            case "sql DELETE EDGE": db.command("sql","DELETE FROM LINK WHERE @rid = "+er[0]).close(); break;
            case "cypher DELETE r": db.command("opencypher","MATCH (:G {name:'ga'})-[r:LINK]->(:G {name:'gb'}) DELETE r").close(); break;
            case "bucket.deleteRecord": ((com.arcadedb.engine.LocalBucket)db.getSchema().getBucketById(er[0].getBucketId())).deleteRecord(er[0]); break;
          }
        });
      } catch(Throwable e){ System.out.println("  delete EXC "+e); }
      q(db,"edge still loadable?","MATCH ()-[r:LINK]->() RETURN count(r) AS edges");
      q(db,"A var-len no r","MATCH (a:G {name:'ga'})-[:LINK*1..3]->(b:G) RETURN DISTINCT b.name AS n ORDER BY n");
      q(db,"B var-len r,size","MATCH (a:G {name:'ga'})-[r:LINK*1..3]->(b:G) RETURN DISTINCT b.name AS n, size(r) AS s ORDER BY n");
      q(db,"C one hop","MATCH (a:G {name:'ga'})-[:LINK]->(b:G) RETURN DISTINCT b.name AS n ORDER BY n");
      try(ResultSet rs=db.query("sql","SELECT out('LINK').name AS o FROM G WHERE name='ga'")){ System.out.println("  sql out(): "+rs.next().toJSON()); }
      db.close();
    }
  }
}
