import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

// Extras for #8996 beyond the five filed queries: the forms the closing comment names (comma-separated WHEN values,
// WHEN > 5, WHEN IS NULL), other comparison forms, nested and reordered literals, null inside a list, and plain values
// that must keep matching. Same printing as SimpleCaseList.java, with errors printed instead of thrown.
public class Extra8996 {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", "CREATE (:N {id: 1, tags: []}), (:N {id: 2, tags: ['a']}), (:N {id: 3, tags: ['a', 'b']})"));

    String[] queries = {
        "UNWIND [1, 2, 3, 4] AS x RETURN x, CASE x WHEN 1, 2 THEN 'low' WHEN 3 THEN 'three' ELSE 'other' END AS v ORDER BY x",
        "MATCH (n:N) RETURN n.id AS id, CASE n.tags WHEN [], ['a'] THEN 'short' ELSE 'long' END AS v ORDER BY id",
        "UNWIND [1, null] AS v RETURN v, CASE v WHEN IS NULL THEN 'n' ELSE 'v' END AS r",
        "UNWIND [1, null] AS v RETURN v, CASE v WHEN IS NOT NULL THEN 'v' ELSE 'n' END AS r",
        "UNWIND [1, 7, -3] AS v RETURN v, CASE v WHEN > 5 THEN 'big' WHEN < 0 THEN 'neg' ELSE 'mid' END AS r ORDER BY v",
        "UNWIND [1, 7, -3] AS v RETURN v, CASE v WHEN > 5, < 0 THEN 'out' ELSE 'in' END AS r ORDER BY v",
        "UNWIND [1, 5, 6] AS v RETURN v, CASE v WHEN >= 5 THEN 'ge' WHEN <> 1 THEN 'ne' ELSE 'one' END AS r ORDER BY v",
        "UNWIND ['a bc', 'xbc', 'zz'] AS v RETURN v, CASE v WHEN STARTS WITH 'a b' THEN 'hit' WHEN ENDS WITH 'bc' THEN 'end' ELSE 'miss' END AS r ORDER BY v",
        "UNWIND range(1, 10) AS i RETURN CASE count(*) WHEN > 20 THEN 'big' WHEN > 5 THEN 'mid' ELSE 'small' END AS r",
        "RETURN CASE [1, 2] WHEN [1, 3] THEN 'match' ELSE 'no match' END AS r",
        "RETURN CASE [[1], {a: [2]}] WHEN [[1], {a: [2]}] THEN 'match' ELSE 'no match' END AS r",
        "RETURN CASE {a: 1, b: 2} WHEN {b: 2, a: 1} THEN 'match' ELSE 'no match' END AS r",
        "RETURN CASE [1, null] WHEN [1, null] THEN 'match' ELSE 'no match' END AS r",
        "RETURN CASE [1, 2] WHEN [1.0, 2.0] THEN 'match' ELSE 'no match' END AS r",
        "RETURN CASE 3 WHEN 1 + 2 THEN 'match' ELSE 'no match' END AS r",
        "RETURN CASE 'a b' WHEN 'a b' THEN 'match' ELSE 'no match' END AS r",
        "RETURN CASE null WHEN null THEN 'match' ELSE 'no match' END AS r" };
    for (String q : queries)
      System.out.println(q + "  ->  " + rows(db, q));
    db.close();
  }

  static String rows(Database db, String q) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q)) {
      rs.stream().forEach(r -> out.add(r.toJSON().toString()));
    } catch (Exception e) {
      return e.getClass().getSimpleName() + ": " + e.getMessage();
    }
    return out.toString();
  }

  static Database fresh(String path) {
    DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    return factory.create();
  }
}
