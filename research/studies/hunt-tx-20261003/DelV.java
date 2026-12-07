import com.arcadedb.database.*;
public class DelV {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    RID[] r = new RID[3];
    db.transaction(() -> { for (int i = 0; i < 3; i++) r[i] = db.newVertex("V").save().getIdentity(); });
    for (String q : new String[] {"DELETE VERTEX " + r[0], "DELETE VERTEX V WHERE @rid = " + r[1], "DELETE FROM " + r[2]}) {
      try { db.transaction(() -> db.command("sql", q).close()); System.out.println(q + " -> ok"); }
      catch (Exception e) { System.out.println(q + " -> " + e.getMessage().split("\n")[0]); }
    }
    db.close();
  }
}
