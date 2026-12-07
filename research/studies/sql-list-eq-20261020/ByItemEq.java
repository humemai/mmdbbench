// REMOVE WHEN: see ListEq.java.
// java ByItemEq.java DIR: the list [1, 2] written with Long and with Integer elements into a type without an
// index (P) and one with a BY ITEM index on the list (X); each query prints what each type returns and whether X's plan reads the index.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
public class ByItemEq {
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    for (String t : new String[] {"P", "X"}) {
      db.command("sql", "CREATE VERTEX TYPE " + t); db.command("sql", "CREATE PROPERTY " + t + ".li LIST");
      if (t.equals("X")) db.command("sql", "CREATE INDEX ON X (li BY ITEM) NOTUNIQUE");
      db.transaction(() -> {
        db.newVertex(t).set("k", "long").set("li", List.of(1L, 2L)).save();
        db.newVertex(t).set("k", "integer").set("li", List.of(1, 2)).save();
      });
    }
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion());
    for (String q : new String[] {"SELECT k FROM %s WHERE li = [1, 2] ORDER BY k", "SELECT k FROM %s WHERE li CONTAINS 2 ORDER BY k",
        "SELECT k FROM %s WHERE li CONTAINSANY [2] ORDER BY k"}) {
      StringBuilder sb = new StringBuilder("RESULT " + q.formatted("T"));
      for (String t : new String[] {"P", "X"}) {
        List<String> out = new ArrayList<>();
        try (ResultSet rs = db.query("sql", q.formatted(t))) { while (rs.hasNext()) out.add(String.valueOf(rs.next().<Object>getProperty("k"))); }
        catch (Exception e) { out.add("ERR " + e.getClass().getSimpleName()); }
        sb.append(t.equals("P") ? " | no index " : " | BY ITEM ").append(out);
      }
      String plan = db.query("sql", "EXPLAIN " + q.formatted("X")).next().<Object>getProperty("executionPlanAsString").toString();
      System.out.println(sb.append(plan.contains("FETCH FROM INDEX") ? " | index" : " | scan"));
    }
    db.drop();
  }
}
