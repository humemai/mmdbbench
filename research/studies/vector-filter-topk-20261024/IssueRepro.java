import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
public class IssueRepro {
 public static void main(String[] a) {
Database db = new DatabaseFactory(a[0]).create();
Map<String, Object> p = Map.of("label", "Finding");
for (String q : List.of(
    "CREATE (n:$($label) {uuid: 'd'}) RETURN labels(n) AS l",
    "MERGE (n:$($label) {uuid: 'e'}) RETURN labels(n) AS l",
    "CREATE (n:Finding {uuid: 'g'}) RETURN labels(n) AS l",
    "MERGE (n:Entity {uuid: 'b'}) SET n:$($label) RETURN labels(n) AS l",
    "MATCH (n:$($label)) RETURN n.uuid AS uuid ORDER BY uuid")) {
  try (ResultSet rs = db.command("opencypher", q, p)) {
    while (rs.hasNext()) System.out.println(q + "  ->  " + rs.next().toJSON());
  }
}
db.query("sql", "SELECT name FROM schema:types").forEachRemaining(r -> System.out.println(r.<String>getProperty("name")));

 db.close();
 }
}
