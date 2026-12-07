import com.arcadedb.database.*;
import com.arcadedb.engine.*;
import java.util.*;
public class Shape {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    for (int size : new int[] {30000, 32000, 32700, 32800, 33000, 40000, 50000, 60000, 65000, 70000}) {
      String t = "Doc" + size;
      db.command("sql", "CREATE DOCUMENT TYPE " + t + " BUCKETS 1");
      db.transaction(() -> db.newDocument(t).set("n", 0).set("s", "x".repeat(size)).save());
      LocalBucket b = (LocalBucket) db.getSchema().getType(t).getBuckets(false).get(0);
      Map<String, Object> st = b.check(0, false);
      System.out.println(size + ": pageSize=" + st.get("pageSize") + " multiPage=" + st.get("totalMultiPageRecords") + " chunks=" + st.get("totalChunks") + " placeholders=" + st.get("totalPlaceholderRecords"));
    }
    db.close();
  }
}
