import com.arcadedb.database.*;
public class HashTrace {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.command("sql", "CREATE PROPERTY T.k INTEGER");
    db.command("sql", "CREATE INDEX ON T (k) NOTUNIQUE_HASH");
    db.transaction(() -> db.newDocument("T").set("k", 0).save());
    System.out.println("--- key change starts");
    db.transaction(() -> db.command("sql", "UPDATE T SET k = 1 WHERE k = 0"));
    System.out.println("--- key change committed");
    db.close();
  }
}
