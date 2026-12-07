// REMOVE WHEN: see ListEq.java.
// java NestedEq.java DIR: two vertices hold li = [1, 2] and nl = [[1, 2], [3]], with Long and with Integer elements; each condition prints
// which of them it returns (both is right: the values are equal).
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
public class NestedEq {
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.transaction(() -> {
      db.newVertex("V").set("k", "long").set("li", List.of(1L, 2L)).set("nl", List.of(List.of(1L, 2L), List.of(3L))).save();
      db.newVertex("V").set("k", "integer").set("li", List.of(1, 2)).set("nl", List.of(List.of(1, 2), List.of(3))).save();
    });
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion());
    for (String c : new String[] {"li = [1, 2]", "[1, 2] = li", "li IN [[1, 2]]", "[1, 2] IN nl", "nl CONTAINS [1, 2]", "nl CONTAINSALL [[3]]",
        "nl CONTAINSANY [[3]]", "nl[0] = [1, 2]", "li[0] = 1", "li CONTAINSALL [1, 2]"}) {
      List<String> out = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT k FROM V WHERE " + c + " ORDER BY k")) { while (rs.hasNext()) out.add(String.valueOf(rs.next().<Object>getProperty("k"))); }
      catch (Exception e) { out.add("ERR " + e.getClass().getSimpleName()); }
      System.out.println("RESULT " + c + " | " + out);
    }
    db.drop();
  }
}
