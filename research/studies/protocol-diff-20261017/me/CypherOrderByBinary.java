// REMOVE WHEN: the Cypher ORDER BY BINARY candidate of 2026-10-17 is filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.util.*;

/** CypherOrderByBinary DIR: two vertices with a BINARY property; the same ORDER BY 20 times in Cypher and in SQL; prints the distinct orders seen. */
public class CypherOrderByBinary {
  static String ids(Database db, String lang, String q) {
    final StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.query(lang, q)) { while (rs.hasNext()) sb.append(rs.next().<Object>getProperty("id")); }
    return sb.toString();
  }
  public static void main(String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(new File(a[0], "db").getPath());
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.getSchema().createVertexType("PV").createProperty("c_bin", com.arcadedb.schema.Type.BINARY);
    db.getSchema().getType("PV").createProperty("id", com.arcadedb.schema.Type.INTEGER);
    db.transaction(() -> {
      db.newVertex("PV").set("id", 1).set("c_bin", new byte[] { 0, 1, (byte) 0xfe, (byte) 0xff }).save();
      db.newVertex("PV").set("id", 2).set("c_bin", new byte[] {}).save();
      db.newVertex("PV").set("id", 3).set("c_bin", new byte[] { 0x7f }).save();
    });
    final String[][] qs = {
        { "opencypher", "MATCH (n:PV) RETURN n.id AS id ORDER BY n.c_bin" },
        { "opencypher", "MATCH (n:PV) RETURN n.id AS id ORDER BY n.c_bin DESC" },
        { "sql", "SELECT id FROM PV ORDER BY c_bin" },
        { "sql", "SELECT id FROM PV ORDER BY c_bin DESC" } };
    for (String[] q : qs) {
      final Map<String, Integer> seen = new TreeMap<>();
      for (int i = 0; i < 20; i++) seen.merge(ids(db, q[0], q[1]), 1, Integer::sum);
      System.out.println("RESULT " + q[0] + " | " + q[1] + " | orders of ids over 20 runs " + seen);
    }
    db.drop(); System.exit(0);
  }
}
