// Check.java: java -cp 'lib/*' Check.java /path/to/db   (reopens the killed database and looks)
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

public class Check {
  static long q(final Database db, final String sql) {
    try (final ResultSet rs = db.query("sql", sql)) {
      return ((Number) rs.next().getProperty("c")).longValue();
    }
  }

  public static void main(final String[] args) {
    final Database db = new DatabaseFactory(args[0]).open();
    System.out.println("edge records " + q(db, "SELECT count(*) AS c FROM E"));
    System.out.println("reachable " + q(db, "SELECT sum(outE('E').size()) AS c FROM V"));
    for (final String sfx : new String[] { "", " FIX", " FIX DELETE ORPHANS" }) {
      try (final ResultSet rs = db.command("sql", "CHECK DATABASE" + sfx)) {
        final Result r = rs.next();
        System.out.println((sfx.isEmpty() ? "(report)" : sfx) + " unreachableEdgeRecords "
            + r.getProperty("unreachableEdgeRecords") + " reconnectedEdges " + r.getProperty("reconnectedEdges")
            + " removedRecords " + r.getProperty("removedRecords") + " records "
            + q(db, "SELECT count(*) AS c FROM E"));
      }
    }
    db.close();
  }
}
