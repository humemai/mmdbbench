import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

// DecDelete DB "v1,v2;v3;..." deleteIndex(es)  : inserts groups as transactions, then deletes the records at the given insert positions in one tx
public class DecDelete {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE D");
    db.command("sql", "CREATE PROPERTY D.dec DECIMAL");
    db.command("sql", "CREATE INDEX ON D (dec) NOTUNIQUE");
    List<RID> rids = new ArrayList<>();
    for (String tx : args[1].split(";"))
      db.transaction(() -> {
        for (String v : tx.split(","))
          rids.add(db.newDocument("D").set("dec", new BigDecimal(v)).save().getIdentity());
      });
    for (String d : args[2].split(",")) {
      RID rid = rids.get(Integer.parseInt(d));
      try {
        db.transaction(() -> rid.asDocument().delete());
        System.out.println("delete " + rid + " (" + d + ") -> committed");
      } catch (Exception e) {
        Throwable c = e;
        while (c.getCause() != null)
          c = c.getCause();
        System.out.println("delete " + rid + " (" + d + ") -> " + e.getClass().getSimpleName() + " caused by " + c);
      }
    }
    System.out.println("records left: " + db.countType("D", false));
    db.close();
  }
}
