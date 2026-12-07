import com.arcadedb.database.*;
import com.arcadedb.index.*;

public class UniqueKeyDeleteTwiceTrace {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE Item");
    db.command("sql", "CREATE PROPERTY Item.code STRING");
    db.command("sql", "CREATE INDEX ON Item (code) UNIQUE");
    db.transaction(() -> {
      db.newDocument("Item").set("code", "x").save();
      db.newDocument("Item").set("code", "y").save();
    });

    // 1) delete the committed record, insert B, delete B, insert C: one record with code 'x' at the end
    try {
      db.transaction(() -> {
        db.query("sql", "SELECT FROM Item WHERE code = 'x'").next().getRecord().get().asDocument().delete();
        MutableDocument b = db.newDocument("Item").set("code", "x").save();
        b.delete();
        db.newDocument("Item").set("code", "x").save();
      });
      System.out.println("1) committed");
    } catch (Exception e) {
      System.out.println("1) " + e); for (StackTraceElement st : e.getStackTrace()) if (st.getClassName().startsWith("com.arcadedb")) System.out.println("   at " + st);
    }

    // 2) delete the committed record, insert B, delete B: no record with code 'y' at the end
    db.transaction(() -> {
      db.query("sql", "SELECT FROM Item WHERE code = 'y'").next().getRecord().get().asDocument().delete();
      MutableDocument b = db.newDocument("Item").set("code", "y").save();
      b.delete();
    });
    System.out.println("2) committed; records with code 'y': " + db.query("sql", "SELECT FROM Item WHERE code + '' = 'y'").stream().count()
        + ", index entries for 'y': " + db.getSchema().getIndexByName("Item[code]").get(new Object[] { "y" }).estimateSize());
    IndexCursor cursor = db.getSchema().getIndexByName("Item[code]").get(new Object[] { "y" });
    while (cursor.hasNext()) {
      RID rid = cursor.next().getIdentity();
      System.out.println("   'y' -> " + rid + " exists: " + db.existsRecord(rid));
    }
    db.close();
  }
}
