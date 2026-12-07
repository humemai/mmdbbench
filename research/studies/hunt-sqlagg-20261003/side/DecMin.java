import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

// DecMin DB "v1,v2;v3;..."   (each ; separated group is one transaction)
public class DecMin {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE D");
    db.command("sql", "CREATE PROPERTY D.dec DECIMAL");
    db.command("sql", "CREATE INDEX ON D (dec) NOTUNIQUE");
    List<BigDecimal> all = new ArrayList<>();
    for (String tx : args[1].split(";")) {
      db.transaction(() -> {
        for (String v : tx.split(",")) {
          db.newDocument("D").set("dec", new BigDecimal(v)).save();
          all.add(new BigDecimal(v));
        }
      });
    }
    TypeIndex ti = (TypeIndex) db.getSchema().getType("D").getAllIndexes(false).iterator().next();
    for (String lit : args[2].split(",")) {
      BigDecimal key = new BigDecimal(lit);
      long expect = all.stream().filter(x -> x.compareTo(key) == 0).count();
      List<String> got = new ArrayList<>();
      IndexCursor cur = ti.get(new Object[] { key });
      while (cur.hasNext()) {
        Identifiable id = cur.next();
        try {
          got.add(id.getIdentity() + "=" + id.asDocument().get("dec"));
        } catch (Exception e) {
          got.add(id.getIdentity() + "=" + e.getClass().getSimpleName());
        }
      }
      String sql;
      try {
        sql = String.valueOf((Object) db.query("sql", "SELECT count(*) AS c FROM D WHERE dec = " + lit).next().getProperty("c"));
      } catch (Exception e) {
        sql = e.getClass().getSimpleName();
      }
      System.out.println("key " + lit + ": expected " + expect + ", index.get -> " + got.size() + " " + (got.size() > 10 ? got.subList(0, 10) + "..." : got) + ", SQL count " + sql);
    }
    db.close();
  }
}
