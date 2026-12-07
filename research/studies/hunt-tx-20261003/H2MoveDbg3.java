import com.arcadedb.database.*;
import com.arcadedb.index.*;
import java.lang.reflect.*;
import java.util.*;

public class H2MoveDbg3 {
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
      TransactionIndexContext ic = ((DatabaseInternal) db).getTransaction().getIndexChanges();
      Method del = TransactionIndexContext.class.getDeclaredMethod("getTxDeletedEntries");
      del.setAccessible(true);
      Map<?, ?> d = (Map<?, ?>) del.invoke(ic);
      for (Map.Entry<?, ?> e : d.entrySet()) {
        Map<?, ?> m = (Map<?, ?>) e.getValue();
        for (Map.Entry<?, ?> k : m.entrySet()) System.out.println(kind + " deleted entry: typeIndex=" + e.getKey() + " key=" + Arrays.toString(fieldValues(k.getKey())) + " rid=" + k.getValue());
      }
      for (Map.Entry<String, TreeMap<TransactionIndexContext.ComparableKey, Map<TransactionIndexContext.IndexKey, TransactionIndexContext.IndexKey>>> e : ic.toMap().entrySet())
        for (Map<TransactionIndexContext.IndexKey, TransactionIndexContext.IndexKey> vals : e.getValue().values())
          for (TransactionIndexContext.IndexKey ik : vals.values()) System.out.println(kind + " entry " + ik.operation + " " + Arrays.toString(ik.keyValues) + " rid=" + ik.rid + " oldRid=" + ik.oldRid);
      Method chk = TransactionIndexContext.class.getDeclaredMethod("checkUniqueIndexKeys");
      chk.setAccessible(true);
      try { chk.invoke(ic); System.out.println(kind + " checkUniqueIndexKeys(): passed"); } catch (InvocationTargetException e) { System.out.println(kind + " checkUniqueIndexKeys(): " + e.getCause()); }
      db.rollback();
    }
    db.close();
  }
  static Object[] fieldValues(Object comparableKey) throws Exception {
    Field fl = TransactionIndexContext.ComparableKey.class.getDeclaredField("values"); fl.setAccessible(true); return (Object[]) fl.get(comparableKey);
  }
}
