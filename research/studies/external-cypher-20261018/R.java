import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.nio.file.*;
import java.util.*;
public class R {
  public static void main(String[] a) throws Exception {
    String dir=a[0]; String file=a[1];
    System.out.println("JDK "+System.getProperty("java.version")+" ArcadeDB "+com.arcadedb.Constants.getVersion()+" "+com.arcadedb.Constants.getBranch());
    DatabaseFactory f=new DatabaseFactory(dir+"/db"); Database db=null;
    for(String blk: new String(Files.readAllBytes(Paths.get(file))).split("\n###\n")){
      blk=blk.trim();
      if(blk.equals("!reset")){ if(f.exists()) f.open().drop(); db=f.create(); continue; }
      boolean show=blk.startsWith("?"); if(show) blk=blk.substring(1);
      final String q=blk; final Database d=db;
      try {
        List<String> rows=new ArrayList<>();
        d.transaction(()->{ try(ResultSet rs=d.command("opencypher",q)){ while(rs.hasNext()) rows.add(rs.next().toJSON().toString()); } });
        if(show){ System.out.println(rows.size()+" rows: "+(rows.size()<=6?rows.toString():rows.get(0))); }
      } catch(Throwable t){ System.out.println("EXC on: "+q.substring(0,Math.min(70,q.length()))+"\n  "+t); StackTraceElement[] st=t.getStackTrace(); for(int i=0;i<Math.min(25,st.length);i++) System.out.println("    at "+st[i]); }
    }
    db.close();
  }
}
