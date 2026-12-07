import com.arcadedb.database.*;
import com.arcadedb.index.*;
import java.util.*;

public class H2Count {
  static String keys(Database db, String t) {
    StringBuilder s = new StringBuilder("{");
    for (int k = 0; k <= 3; k++) { IndexCursor c = db.lookupByKey(t, "k", k); List<RID> l = new ArrayList<>(); while (c.hasNext()) l.add(c.next().getIdentity()); if (!l.isEmpty()) s.append(k).append("->").append(l).append(" "); }
    return s.append("}").toString();
  }
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    for (String kind : new String[] {"UNIQUE", "UNIQUE_HASH", "NOTUNIQUE_HASH"}) {
      String t = "K_" + kind;
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".k INTEGER");
      db.command("sql", "CREATE INDEX ON " + t + " (k) " + kind);
      TypeIndex ti = db.getSchema().getType(t).getPolymorphicIndexByProperties("k");
      RID[] r = new RID[1];
      db.transaction(() -> r[0] = db.newDocument(t).set("k", 0).save().getIdentity());
      StringBuilder sb = new StringBuilder(kind + ": entries after insert " + ti.countEntries());
      for (int i = 1; i <= 3; i++) {
        final int k = i;
        db.transaction(() -> db.lookupByRID(r[0], true).asDocument().modify().set("k", k).save());
        sb.append(", after change to ").append(k).append(": ").append(ti.countEntries()).append(" ").append(keys(db, t));
      }
      db.transaction(() -> db.lookupByRID(r[0], true).asDocument().modify().set("other", 1).save());
      sb.append(", after a non-key change: ").append(ti.countEntries());
      db.transaction(() -> db.lookupByRID(r[0], true).asDocument().delete());
      sb.append(", after delete: ").append(ti.countEntries()).append(" ").append(keys(db, t));
      System.out.println(sb);
    }
    db.close();
  }
}
