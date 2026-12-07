import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ProbeCase2 {
  public static void main(String[] a) throws Exception {
    final Database db = new DatabaseFactory(a[0]).create();
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", "CREATE (:N {id: 1, tags: []}), (:N {id: 2, tags: ['a']}), (:N {id: 3, tags: ['a', 'b']}), (:N {id: 4, m: 1})"));
    final String[] qs = { "RETURN CASE 2 WHEN [1, 2] THEN 'in' ELSE 'no' END AS c", "RETURN CASE 'a' WHEN ['a'] THEN 'in' ELSE 'no' END AS c",
        "RETURN CASE 1 WHEN {k: 1} THEN 'in' ELSE 'no' END AS c", "RETURN CASE {k: 1} WHEN {k: 1.0} THEN 'in' ELSE 'no' END AS c",
        "WITH {k: 1} AS m RETURN CASE m WHEN {k: 1} THEN 'in' ELSE 'no' END AS c", "WITH [1, 2] AS l, [1, 2] AS w RETURN CASE l WHEN w THEN 'in' ELSE 'no' END AS c",
        "RETURN CASE [1, 2] WHEN [1, 2] THEN 'in' ELSE 'no' END AS c", "WITH [1,2] AS w RETURN CASE 1 WHEN w THEN 'in' ELSE 'no' END AS c" };
    for (String q : qs) {
      final List<String> out = new ArrayList<>();
      try (ResultSet rs = db.query("opencypher", q)) {
        while (rs.hasNext())
          out.add(rs.next().toJSON().toString());
      } catch (Exception e) {
        out.add("ERR " + e);
      }
      System.out.println(q + " -> " + out);
    }
    db.close();
  }
}
