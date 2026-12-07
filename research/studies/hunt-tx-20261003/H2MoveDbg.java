import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import com.arcadedb.index.TypeIndex;

public class H2MoveDbg {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    for (String kind : new String[] {"UNIQUE", "UNIQUE_HASH"}) {
      String t = "K_" + kind;
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".key INTEGER");
      db.command("sql", "CREATE INDEX ON " + t + " (key) " + kind);
      db.transaction(() -> { db.newDocument(t).set("key", 1).save(); db.newDocument(t).set("key", 2).save(); });
      db.begin();
      db.command("sql", "UPDATE " + t + " SET key = 2 WHERE key = 1");
      System.out.println(kind + " in tx: key1 -> " + rids(db.lookupByKey(t, "key", 1)) + " key2 -> " + rids(db.lookupByKey(t, "key", 2))
          + " indexChanges=" + ((DatabaseInternal) db).getTransaction().getIndexChanges().toMap());
      TypeIndex ti = db.getSchema().getType(t).getPolymorphicIndexByProperties("key");
      System.out.println(kind + " in tx polymorphic get(2, limit 2) -> " + rids(ti.get(new Object[] {2}, 2)) + " ; per bucket index:");
      for (IndexInternal ii : ti.getIndexesOnBuckets()) System.out.println("   " + ii.getName() + " get(2,2) -> " + rids(ii.get(new Object[] {2}, 2)) + " get(2,-1) -> " + rids(ii.get(new Object[] {2}, -1)));
      try { db.commit(); System.out.println(kind + " committed"); } catch (Exception e) { System.out.println(kind + " " + e.getClass().getSimpleName()); e.printStackTrace(System.out); }
      for (IndexInternal ii : db.getSchema().getType(t).getPolymorphicIndexByProperties("key").getIndexesOnBuckets()) System.out.println(kind + " countEntries after commit = " + ii.countEntries());
      System.out.println(kind + " after: key1 -> " + rids(db.lookupByKey(t, "key", 1)) + " key2 -> " + rids(db.lookupByKey(t, "key", 2)));
      System.out.println("active after failed commit? " + db.isTransactionActive());
      try { db.command("sql", "DELETE FROM " + t + " WHERE key = 2"); } catch (Exception e) { e.printStackTrace(System.out); }
      System.out.println(kind + " after DELETE WHERE key = 2: records left " + db.countType(t, true) + ", key2 -> " + rids(db.lookupByKey(t, "key", 2)));
    }
    db.close();
  }
  static List<RID> rids(IndexCursor c) { List<RID> l = new ArrayList<>(); while (c.hasNext()) l.add(c.next().getIdentity()); return l; }
}
