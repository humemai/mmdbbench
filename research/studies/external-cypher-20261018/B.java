import com.arcadedb.*;
import com.arcadedb.server.*;
import org.neo4j.driver.*;
import java.nio.file.*;
import java.util.*;
public class B {
  public static void main(String[] a) throws Exception {
    String dir=a[0];
    System.out.println("JDK "+System.getProperty("java.version")+" ArcadeDB "+Constants.getVersion());
    ContextConfiguration c=new ContextConfiguration();
    c.setValue(GlobalConfiguration.SERVER_ROOT_PATH, dir);
    c.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, dir+"/databases");
    c.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "playwithdata");
    c.setValue(GlobalConfiguration.SERVER_PLUGINS, "Bolt:com.arcadedb.bolt.BoltProtocolPlugin");
    c.setValue(GlobalConfiguration.HA_ENABLED, false);
    ArcadeDBServer s=new ArcadeDBServer(c); s.start();
    s.getOrCreateDatabase("t");
    try(Driver d=GraphDatabase.driver("bolt://localhost:7687", AuthTokens.basic("root","playwithdata")); Session se=d.session(SessionConfig.forDatabase("t"))){
      for(String blk: new String(Files.readAllBytes(Paths.get(a[1]))).split("\n###\n")){
        blk=blk.trim(); if(blk.equals("!reset")) continue;
        boolean show=blk.startsWith("?"); if(show) blk=blk.substring(1); boolean rb=blk.startsWith("~"); if(rb){blk=blk.substring(1);}
        try { List<org.neo4j.driver.Record> r; if(rb){ try(Transaction tx=se.beginTransaction()){ r=tx.run(blk).list(); tx.rollback(); } } else { r=se.run(blk).list(); if(!show) System.out.println("OK "+r.size()+" rows: "+blk.replace("\n"," ").substring(0,Math.min(110,blk.length()))); } if(rb) System.out.println("["+blk.replace("\n"," ").substring(0,Math.min(150,blk.length()))+"] -> "+r.size()+" rows"); if(show) System.out.println(r.size()+" rows: "+(r.size()<=3?r.toString():r.get(0).toString())); }
        catch(Throwable t){ System.out.println("EXC "+t.getClass().getSimpleName()+": "+blk.replace("\n"," ").substring(0,Math.min(110,blk.length()))); }
      }
    }
    s.stop();
  }
}
