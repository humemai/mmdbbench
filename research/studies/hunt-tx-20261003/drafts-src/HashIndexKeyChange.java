import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class HashIndexKeyChange {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();

    System.out.println("1. Change k from 1 to 2 while another record holds k = 2");
    for (String kind : new String[] { "UNIQUE", "UNIQUE_HASH" }) {
      String t = create(db, "A_" + kind, kind);
      db.transaction(() -> {
        db.newDocument(t).set("k", 1).save();
        db.newDocument(t).set("k", 2).save();
      });
      String outcome;
      try {
        db.transaction(() -> db.command("sql", "UPDATE " + t + " SET k = 2 WHERE k = 1"));
        outcome = "committed";
      } catch (Exception e) {
        outcome = e.getClass().getSimpleName();
      }
      System.out.println("   " + kind + ": " + outcome + ", records per k " + rows(db, "SELECT k, count(*) AS records FROM " + t + " GROUP BY k ORDER BY k"));
    }

    System.out.println("2. Change k from 0 to 1, delete that record, insert a new one with k = 5");
    for (String kind : new String[] { "NOTUNIQUE", "NOTUNIQUE_HASH" }) {
      String t = create(db, "B_" + kind, kind);
      RID[] rids = new RID[2];
      db.transaction(() -> rids[0] = db.newDocument(t).set("k", 0).save().getIdentity());
      db.transaction(() -> db.command("sql", "UPDATE " + t + " SET k = 1 WHERE k = 0"));
      db.transaction(() -> db.command("sql", "DELETE FROM " + t + " WHERE k = 1"));
      db.transaction(() -> rids[1] = db.newDocument(t).set("k", 5).save().getIdentity());
      System.out.println("   " + kind + ": deleted " + rids[0] + ", new record " + rids[1] + ", SELECT FROM " + t + " WHERE k = 1 -> "
          + rows(db, "SELECT @rid AS rid, k FROM " + t + " WHERE k = 1"));
    }

    System.out.println("3. Index entries after one record changes k from 0 to 1");
    for (String kind : new String[] { "UNIQUE", "NOTUNIQUE", "UNIQUE_HASH", "NOTUNIQUE_HASH" }) {
      String t = create(db, "C_" + kind, kind);
      db.transaction(() -> db.newDocument(t).set("k", 0).save());
      db.transaction(() -> db.command("sql", "UPDATE " + t + " SET k = 1 WHERE k = 0"));
      System.out.println("   " + kind + ": " + db.getSchema().getType(t).getPolymorphicIndexByProperties("k").countEntries() + " entries for 1 record");
    }
    db.close();
  }

  static String create(Database db, String type, String kind) {
    db.command("sql", "CREATE DOCUMENT TYPE " + type);
    db.command("sql", "CREATE PROPERTY " + type + ".k INTEGER");
    db.command("sql", "CREATE INDEX ON " + type + " (k) " + kind);
    return type;
  }

  static List<String> rows(Database db, String query) {
    List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query("sql", query)) {
      while (rs.hasNext())
        rows.add(rs.next().toJSON().toString());
    }
    return rows;
  }
}
