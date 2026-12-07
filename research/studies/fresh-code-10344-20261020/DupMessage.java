// REMOVE WHEN: the #10344 duplicate-message finding is filed or dropped. java DupMessage.java DBDIR N: one duplicated key in N records,
// CREATE INDEX ... UNIQUE, prints the exception and its whole cause chain.
import com.arcadedb.database.*;
public class DupMessage {
  public static void main(String[] a) throws Exception {
    int n = Integer.parseInt(a[1]); DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    db.getSchema().createDocumentType("P"); db.command("sql", "CREATE PROPERTY P.k STRING");
    db.begin(); for (int i = 0; i < n; i++) db.newDocument("P").set("k", i == n - 1 ? "k0" : "k" + i).save(); db.commit();
    try { db.command("sql", "CREATE INDEX ON P (k) UNIQUE").close(); System.out.println("RESULT n=" + n + " built"); }
    catch (Exception e) { int d = 0; for (Throwable t = e; t != null; t = t.getCause()) System.out.println("RESULT n=" + n + " cause " + (d++) + ": " + t.getClass().getName() + ": " + String.valueOf(t.getMessage()).split("\n")[0]); }
    db.close(); System.exit(0);
  }
}
