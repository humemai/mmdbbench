import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

/** After a crash during CREATE TYPE left a bucket file behind, does running the same CREATE TYPE again work? */
public class OrphanBucketRetry {
  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    Database db = new DatabaseFactory(a[0]).open();
    System.out.println("types: " + db.getSchema().getTypes().stream().map(t -> t.getName()).filter(n -> n.startsWith("Tn_4")).toList());
    try {
      db.command("sql", "CREATE DOCUMENT TYPE Tn_4_1").close();
      System.out.println("CREATE TYPE Tn_4_1: ok");
      db.transaction(() -> db.newDocument("Tn_4_1").set("p", 1).save());
      System.out.println("count " + db.countType("Tn_4_1", false));
    } catch (Throwable e) {
      System.out.println("CREATE TYPE Tn_4_1: " + e.getClass().getName() + ": " + e.getMessage());
    }
    try (ResultSet rs = db.command("sql", "CHECK DATABASE")) { Result r = rs.next(); System.out.println("unreferencedFiles " + r.getProperty("unreferencedFiles")); }
    db.close();
  }
}
