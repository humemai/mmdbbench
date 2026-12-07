import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

/**
 * The LSQB q3 shape (three people of one partition, all pairwise KNOWS) over graphs that hold only self loops. One Person p and one Tag t with the edge p -> t, and k self loops p -> p of type KNOWS.
 * The pattern needs three distinct KNOWS relationships (relationship uniqueness inside one MATCH clause), and a self loop matches an undirected step once, so the expected count is the number of ordered
 * triples of distinct loops: k * (k - 1) * (k - 2), that is 0 for k = 1 and k = 2, and 6 for k = 3. Each text is asked with count(*) and with count(p1) (the same rows), and with a WITH in front of the closing MATCH.
 *
 *   java PartitionedTriangleSelfLoop <empty directory>
 */
public class PartitionedTriangleSelfLoop {
  static final String HEAD = "MATCH (t:Tag) MATCH (p1:P)-[:IN]->(t) MATCH (p2:P)-[:IN]->(t) MATCH (p3:P)-[:IN]->(t) ";
  static final String TAIL = "MATCH (p1)-[:K]-(p2)-[:K]-(p3)-[:K]-(p1) ";

  public static void main(final String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    for (int k = 1; k <= 4; k++) {
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/k" + k);
      if (f.exists())
        f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P");
      db.command("sql", "CREATE VERTEX TYPE Tag");
      db.command("sql", "CREATE EDGE TYPE K");
      db.command("sql", "CREATE EDGE TYPE IN");
      final int loops = k;
      db.transaction(() -> {
        final MutableVertex p = db.newVertex("P").set("id", 1).save(), t = db.newVertex("Tag").set("id", 1).save();
        p.newEdge("IN", t);
        for (int i = 0; i < loops; i++)
          p.newEdge("K", p);
      });
      System.out.println(k + " self loop(s), expected " + k * (k - 1) * (k - 2));
      one(db, "  count(*)                 ", HEAD + TAIL + "RETURN count(*) AS n");
      one(db, "  count(p1)                ", HEAD + TAIL + "RETURN count(p1) AS n");
      one(db, "  WITH before the closing MATCH", HEAD + "WITH t, p1, p2, p3 " + TAIL + "RETURN count(*) AS n");
      db.close();
    }
    System.exit(0);
  }

  static void one(final Database db, final String label, final String q) {
    String r;
    try (ResultSet rs = db.query("opencypher", q)) {
      r = String.valueOf(((Number) rs.next().getProperty("n")).longValue());
    } catch (final Exception e) {
      r = "EXC " + e.getClass().getSimpleName();
    }
    System.out.println(label + " -> " + r);
  }
}
