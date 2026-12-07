import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;

public class UniqueReinsert2 {
  public static void main(String[] args) {
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE D BUCKETS 1");
    db.command("sql", "CREATE PROPERTY D.k INTEGER");
    db.command("sql", "CREATE INDEX ON D (k) UNIQUE");
    db.begin();
    for (int i = 0; i < 10; i++) db.newDocument("D").set("k", i).save();
    db.commit();
    // A: committed record with k=1. In one tx: delete A, insert B(k=1), delete B, insert C(k=1)
    run(db, "delete A, insert B, delete B, insert C", 1, true, true);
    // only: insert B(k=100), delete B, insert C(k=100) -- no committed record
    run(db, "insert B, delete B, insert C (new key)", 100, false, true);
    // delete A, insert B, delete B -- expect no record left
    run(db, "delete A, insert B, delete B", 2, true, false);
    try {
      db.begin();
      db.newDocument("D").set("k", 2).save();
      db.commit();
      System.out.println("later tx inserts k=2: committed");
    } catch (Exception e) {
      System.out.println("later tx inserts k=2: " + e);
      if (db.isTransactionActive()) db.rollback();
    }
    System.out.println("index entries for k=2: " + db.getSchema().getIndexByName("D[k]").get(new Object[] { 2 }).estimateSize()
        + ", rows: " + db.query("sql", "SELECT count(*) AS c FROM D WHERE k + 0 = 2").next().getProperty("c"));
    db.close();
  }

  static void run(Database db, String label, int k, boolean deleteCommitted, boolean insertC) {
    try {
      db.begin();
      if (deleteCommitted)
        db.query("sql", "SELECT FROM D WHERE k = ?", k).next().getRecord().get().asDocument().delete();
      MutableDocument b = db.newDocument("D").set("k", k).save();
      b.delete();
      if (insertC)
        db.newDocument("D").set("k", k).save();
      db.commit();
      System.out.println(label + ": committed; rows with k=" + k + ": " + db.query("sql", "SELECT count(*) AS c FROM D WHERE k = ?", k).next().getProperty("c")
          + " (scan: " + db.query("sql", "SELECT count(*) AS c FROM D WHERE k + 0 = ?", k).next().getProperty("c") + ")");
    } catch (Exception e) {
      System.out.println(label + ": " + e);
      if (db.isTransactionActive()) db.rollback();
    }
  }
}
