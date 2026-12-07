import com.arcadedb.database.*;
import com.arcadedb.index.*;
import java.util.*;

public class H2MoveDbg2 {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    for (String kind : new String[] {"UNIQUE", "UNIQUE_HASH"}) {
      String t = "K_" + kind;
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".key INTEGER");
      db.command("sql", "CREATE INDEX ON " + t + " (key) " + kind);
      for (IndexInternal ii : db.getSchema().getType(t).getPolymorphicIndexByProperties("key").getIndexesOnBuckets())
        System.out.println(kind + " bucket index typeName=" + ii.getTypeName() + " props=" + ii.getPropertyNames() + " -> polymorphic " + (ii.getTypeName() == null ? "n/a" : db.getSchema().getType(ii.getTypeName()).getPolymorphicIndexByProperties(ii.getPropertyNames())));
      db.transaction(() -> { db.newDocument(t).set("key", 1).save(); db.newDocument(t).set("key", 2).save(); });
      db.begin();
      String where = "save";
      try {
        db.newDocument(t).set("key", 2).save();
        where = "commit";
        db.commit();
        System.out.println(kind + " insert of key 2 committed");
      } catch (Exception e) { System.out.println(kind + " insert of key 2 refused at " + where + ": " + e.getClass().getSimpleName()); if (db.isTransactionActive()) db.rollback(); }
    }
    db.close();
  }
}
