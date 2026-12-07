import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ProbeCase {
  public static void main(String[] a) throws Exception {
    final Database db = new DatabaseFactory(a[0]).create();
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", "CREATE (:N {id: 1, tags: []}), (:N {id: 2, tags: ['a']}), (:N {id: 3, tags: ['a', 'b']}), (:N {id: 4, m: 1})"));
    final String[] qs = { "MATCH (n:N) RETURN n.id AS id, CASE n.tags WHEN [] THEN 'empty' WHEN ['a'] THEN 'a' ELSE 'other' END AS c ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, CASE WHEN n.tags = [] THEN 'empty' WHEN n.tags = ['a'] THEN 'a' ELSE 'other' END AS c ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, n.tags = [] AS e, n.tags = ['a'] AS a ORDER BY id",
        "RETURN CASE [] WHEN [] THEN 'yes' ELSE 'no' END AS c",
        "RETURN CASE ['a'] WHEN ['a'] THEN 'yes' ELSE 'no' END AS c",
        "RETURN CASE [1] WHEN [1.0] THEN 'yes' ELSE 'no' END AS c",
        "RETURN CASE {a: 1} WHEN {a: 1} THEN 'yes' ELSE 'no' END AS c",
        "WITH ['a'] AS l RETURN CASE l WHEN ['a'] THEN 'yes' ELSE 'no' END AS c",
        "WITH [1, 2] AS l RETURN CASE l WHEN [1, 2] THEN 'yes' ELSE 'no' END AS c",
        "RETURN CASE 1 WHEN 1.0 THEN 'yes' ELSE 'no' END AS c",
        "RETURN CASE null WHEN null THEN 'yes' ELSE 'no' END AS c",
        "RETURN CASE [null] WHEN [null] THEN 'yes' ELSE 'no' END AS c" };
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
