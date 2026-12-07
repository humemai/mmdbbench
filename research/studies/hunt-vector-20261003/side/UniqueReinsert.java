import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;

public class UniqueReinsert {
  public static void main(String[] args) {
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V BUCKETS 1");
    db.command("sql", "CREATE PROPERTY V.id INTEGER");
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    db.begin();
    RID a = null;
    for (int i = 0; i < 10; i++) { MutableVertex v = db.newVertex("V").set("id", i).save(); if (i == 5) a = v.getIdentity(); }
    db.commit();
    for (String variant : List.of("del-ins", "del-ins-del-ins")) {
      try {
        db.begin();
        RID cur = db.query("sql", "SELECT FROM V WHERE id = 5").next().getIdentity().get();
        db.lookupByRID(cur, true).asVertex().delete();
        MutableVertex b = db.newVertex("V").set("id", 5).save();
        System.out.println(variant + ": deleted " + cur + ", inserted " + b.getIdentity());
        if (variant.equals("del-ins-del-ins")) {
          b.delete();
          MutableVertex c = db.newVertex("V").set("id", 5).save();
          System.out.println(variant + ": deleted " + b.getIdentity() + ", inserted " + c.getIdentity());
        }
        db.commit();
        System.out.println(variant + ": committed, count id=5: " + db.query("sql", "SELECT count(*) AS c FROM V WHERE id = 5").next().getProperty("c"));
      } catch (Exception e) {
        System.out.println(variant + ": " + e);
        if (db.isTransactionActive()) db.rollback();
      }
    }
    db.close();
  }
}
