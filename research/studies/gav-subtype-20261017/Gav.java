import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class Gav {
  static Database db;
  static void sql(String s){ db.transaction(() -> db.command("sql", s).close()); }
  static long q(String lang, String s){ try(ResultSet rs=db.query(lang,s)){ return ((Number)rs.next().getProperty("n")).longValue(); } }
  static String explain(String lang,String s){ try(ResultSet rs=db.query(lang,"EXPLAIN "+s)){ StringBuilder sb=new StringBuilder(); while(rs.hasNext()){var r=rs.next(); sb.append(r.toJSON());} return sb.toString(); } }
  static long[] javaCount(){
    long[] n={0,0,0,0};
    db.begin();
    Iterator<com.arcadedb.database.Record> it=db.iterateType("V",true);
    while(it.hasNext()){ Vertex a=it.next().asVertex();
      for(Edge e1:a.getEdges(Vertex.DIRECTION.OUT,"E")){ Vertex b=e1.getInVertex(); n[2]++; Object x0=b.get("x"); if(x0!=null && ((Number)x0).intValue()==1) n[3]++;
        for(Edge e2:b.getEdges(Vertex.DIRECTION.OUT,"E")){ n[0]++; Object x=b.get("x"); if(x!=null && ((Number)x).intValue()==1) n[1]++; } } }
    db.rollback(); return n;
  }
  static void waitReady() throws Exception {
    for(int i=0;i<200;i++){ try(ResultSet rs=db.query("sql","SELECT status FROM schema:graphAnalyticalViews")){
      boolean ok=true,any=false; while(rs.hasNext()){any=true; if(!"READY".equals(String.valueOf((Object)rs.next().getProperty("status")))) ok=false;} if(any&&ok) return; } Thread.sleep(100);}
    System.out.println("WARN not READY"); }
  static final String Q1="MATCH (a:V)-[:E]->(b:V)-[:E]->(c:V) RETURN count(*) AS n";
  static final String[][] QS={
   {"opencypher","MATCH (a:V)-[:E]->(b:V)-[:E]->(c:V) RETURN count(*) AS n","0"},
   {"opencypher","MATCH (a:V)-[:E]->(b:V)-[:E]->(c:V) WHERE b.x = 1 RETURN count(*) AS n","1"},
   {"opencypher","MATCH (a:V)-[:E]->(b:V) RETURN count(*) AS n","2"},
   {"opencypher","MATCH ()-[r:E]->() RETURN count(r) AS n","2"},
   {"sql","SELECT count(*) AS n FROM (SELECT expand(out('E').out('E')) FROM V)","0"},
   {"sql","SELECT count(*) AS n FROM (SELECT expand(out('E')) FROM V)","2"},
   {"sql","SELECT count(*) AS n FROM (SELECT expand(out('E')) FROM V) WHERE x = 1","3"}};
  static void step(String mode,String name) throws Exception {
    if(mode.equals("ASYNCHRONOUS")){ Thread.sleep(1500); waitReady(); }
    long[] j=javaCount();
    StringBuilder sb=new StringBuilder();
    for(int i=0;i<QS.length;i++){ long t=j[Integer.parseInt(QS[i][2])]; long v=q(QS[i][0],QS[i][1]); sb.append(String.format(" q%d=%d/%d%s",i,v,t,v==t?"":"*DIFF*")); }
    try(ResultSet rs=db.query("sql","SELECT FROM schema:graphAnalyticalViews")){ System.out.println("VIEW "+rs.next().toJSON()); }
    System.out.println("RES "+mode+" | "+name+" |"+sb+"   (view/java)");
  }
  public static void main(String[] a) throws Exception {
    String mode=a[0]; boolean B=a.length>1&&a[1].equals("B"); String path="/work/db-"+mode+(B?"B":"");
    new java.io.File(path).mkdirs();
    DatabaseFactory f=new DatabaseFactory(path); if(f.exists()) f.open().drop();
    db=f.create();
    sql("CREATE VERTEX TYPE V"); sql("CREATE VERTEX TYPE W EXTENDS V");
    sql("CREATE EDGE TYPE E"); sql("CREATE EDGE TYPE F EXTENDS E");
    sql("CREATE PROPERTY V.id INTEGER"); sql("CREATE PROPERTY V.x INTEGER");
    for(int i=1;i<=4;i++) sql("CREATE VERTEX V SET id="+i+", x=1");
    if(!B) for(int i=5;i<=6;i++) sql("CREATE VERTEX W SET id="+i+", x=1");
    String[][] ed=B? new String[][]{{"E","1","2"},{"E","2","3"},{"E","3","4"},{"F","2","4"},{"E","4","1"}} : new String[][]{{"E","1","2"},{"E","2","5"},{"E","5","3"},{"E","3","4"},{"F","2","3"},{"F","5","6"},{"E","6","1"}};
    for(String[] e:ed) sql("CREATE EDGE "+e[0]+" FROM (SELECT FROM V WHERE id="+e[1]+") TO (SELECT FROM V WHERE id="+e[2]+")");
    sql("CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (V) EDGE TYPES (E) UPDATE MODE "+mode);
    waitReady();
    for(int i=0;i<QS.length;i++){ String p; try(ResultSet rs=db.query(QS[i][0],"PROFILE "+QS[i][1])){ StringBuilder sb=new StringBuilder(); while(rs.hasNext()) sb.append(rs.next().toJSON()); rs.getExecutionPlan().ifPresent(ep -> sb.append(ep.prettyPrint(0, 2))); p=sb.toString(); } /* 2026-10-18: an openCypher PROFILE carries its plan in getExecutionPlan(), not in the rows */ if(i==4) System.out.println("PROFILE4 "+p.replaceAll("\\s+"," ").substring(0,Math.min(900,p.length()))); System.out.println("PLAN "+mode+" q"+i+" csr="+p.contains("CSR")+" gav="+(p.toLowerCase().contains("analytical") || p.contains("GAV") || p.contains("[provider="))); }
    step(mode,"build");
    sql("CREATE VERTEX W SET id=7, x=1"); sql("CREATE EDGE E FROM (SELECT FROM V WHERE id=4) TO (SELECT FROM V WHERE id=7)"); sql("CREATE EDGE E FROM (SELECT FROM V WHERE id=7) TO (SELECT FROM V WHERE id=1)");
    step(mode,"new W vertex + E edge");
    sql("CREATE EDGE F FROM (SELECT FROM V WHERE id=1) TO (SELECT FROM V WHERE id=3)");
    step(mode,"new F edge V-V");
    sql("UPDATE W SET x=0 WHERE id="+(B?7:5));
    step(mode,"update W.x (WHERE)");
    sql("DELETE VERTEX FROM W WHERE id=7");
    step(mode,"delete W vertex");
    sql("DELETE FROM F WHERE @out IN (SELECT FROM V WHERE id=2)");
    step(mode,"delete F edge");
    db.close();
  }
}
