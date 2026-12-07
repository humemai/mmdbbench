import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

public class ParenProbe {
  public static void main(String[] args) {
    Database db = new DatabaseFactory(args[0]).create();
    for (String q : new String[] { "RETURN (true) AS x", "WITH 1 AS x WHERE true RETURN x", "MATCH (true) RETURN count(*) AS c" }) {
      try (ResultSet rs = db.query("opencypher", q)) {
        StringBuilder sb = new StringBuilder();
        while (rs.hasNext()) sb.append(rs.next().toJSON()).append(' ');
        System.out.println(q + "  ->  " + sb);
      } catch (Exception e) { System.out.println(q + "  ->  " + e.getClass().getSimpleName() + ": " + e.getMessage()); }
    }
    db.close();
  }
}
