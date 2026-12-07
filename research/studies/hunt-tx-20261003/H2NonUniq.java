import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class H2NonUniq {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    for (String kind : new String[] {"NOTUNIQUE", "NOTUNIQUE_HASH", "UNIQUE", "UNIQUE_HASH"}) {
      String t = "K_" + kind;
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".key INTEGER");
      db.command("sql", "CREATE INDEX ON " + t + " (key) " + kind);
      db.transaction(() -> { db.newDocument(t).set("key", 1).save(); db.newDocument(t).set("key", 2).save(); });
      db.transaction(() -> db.command("sql", "UPDATE " + t + " SET key = 3 WHERE key = 1"));
      IndexInternal ii = db.getSchema().getType(t).getPolymorphicIndexByProperties("key").getIndexesOnBuckets()[0];
      List<RID> k3 = new ArrayList<>(); IndexCursor c = db.lookupByKey(t, "key", 3); while (c.hasNext()) k3.add(c.next().getIdentity());
      long sql3; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM " + t + " WHERE key = 3")) { sql3 = ((Number) rs.next().getProperty("c")).longValue(); }
      System.out.println(kind + ": after UPDATE key 1 -> 3: lookupByKey(3) = " + k3 + ", sql count where key = 3: " + sql3 + ", countEntries = " + ii.countEntries() + " (2 records)");
    }
    db.close();
  }
}
