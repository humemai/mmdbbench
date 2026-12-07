import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** Single thread: change a key to one that already exists, under each unique index kind and each write path. */
public class H2Move {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    for (String kind : new String[] {"UNIQUE", "UNIQUE_HASH"}) {
      for (String path : new String[] {"sql-update", "java-modify", "cypher-set", "sql-insert", "java-insert"}) {
        String t = "K_" + kind + "_" + path.replace("-", "_");
        db.command("sql", "CREATE VERTEX TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".key INTEGER");
        db.command("sql", "CREATE INDEX ON " + t + " (key) " + kind);
        db.transaction(() -> { db.newVertex(t).set("key", 1).save(); db.newVertex(t).set("key", 2).save(); });
        String outcome;
        try {
          db.transaction(() -> {
            switch (path) {
            case "sql-update" -> db.command("sql", "UPDATE " + t + " SET key = 2 WHERE key = 1");
            case "java-modify" -> db.lookupByKey(t, "key", 1).next().asVertex().modify().set("key", 2).save();
            case "cypher-set" -> db.command("opencypher", "MATCH (x:" + t + " {key: 1}) SET x.key = 2");
            case "sql-insert" -> db.command("sql", "INSERT INTO " + t + " SET key = 2");
            default -> db.newVertex(t).set("key", 2).save();
            }
          });
          outcome = "committed";
        } catch (Exception e) {
          outcome = e.getClass().getSimpleName();
        }
        Map<Integer, Integer> scan = new TreeMap<>();
        Iterator<? extends Identifiable> it = db.iterateType(t, true);
        while (it.hasNext()) scan.merge(it.next().asDocument().getInteger("key"), 1, Integer::sum);
        long ix2 = 0; IndexCursor c = db.lookupByKey(t, "key", 2); while (c.hasNext()) { c.next(); ix2++; }
        long ix1 = 0; c = db.lookupByKey(t, "key", 1); while (c.hasNext()) { c.next(); ix1++; }
        System.out.printf("%-11s %-12s -> %-28s scan key->count %s, index key 1: %d, key 2: %d%n", kind, path, outcome, scan, ix1, ix2);
      }
    }
    db.close();
  }
}
