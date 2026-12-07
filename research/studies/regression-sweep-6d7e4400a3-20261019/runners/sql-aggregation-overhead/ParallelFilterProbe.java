import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Does a WHERE clause take a scan off the parallel path? The lineitem-shaped type of TpchAggProfile at B buckets, then
 * the same aggregate with no filter, with a filter every row passes, with a selective filter, and with the selective
 * filter moved outside a subquery.
 *
 *   java -cp 'lib/*:cls' ParallelFilterProbe <dbPath> <rows> <buckets> <reps>
 */
public class ParallelFilterProbe {
  public static void main(final String[] a) throws Exception {
    final int rows = Integer.parseInt(a[1]), buckets = Integer.parseInt(a[2]), reps = Integer.parseInt(a[3]);
    final Map<String, String> q = new LinkedHashMap<>();
    q.put("no WHERE", "SELECT sum(l_extendedprice) AS s, count(*) AS n FROM LineItem");
    q.put("WHERE every row passes", "SELECT sum(l_extendedprice) AS s, count(*) AS n FROM LineItem WHERE l_quantity >= 0");
    q.put("WHERE one year (~1/7)", "SELECT sum(l_extendedprice) AS s, count(*) AS n FROM LineItem WHERE l_shipdate >= '1994-01-01' AND l_shipdate < '1995-01-01'");
    q.put("same, filter outside a subquery", "SELECT sum(l_extendedprice) AS s, count(*) AS n FROM (SELECT l_extendedprice, l_shipdate FROM LineItem) WHERE l_shipdate >= '1994-01-01' AND l_shipdate < '1995-01-01'");
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists())
        f.open().drop();
      try (Database db = f.create()) {
        db.getSchema().createDocumentType("LineItem", buckets);
        TpchAggProfile.load(db, rows);
        System.out.println("buckets " + db.getSchema().getType("LineItem").getBuckets(false).size() + ", cores " + Runtime.getRuntime().availableProcessors());
        for (final Map.Entry<String, String> e : q.entrySet()) {
          final double t = TpchAggProfile.time(() -> TpchAggProfile.answerSql(db, e.getValue()), reps);
          System.out.printf("RESULT buckets %d  %-34s %8.1f ms   answer %s%n", buckets, e.getKey(), t, TpchAggProfile.answerSql(db, e.getValue()));
          try (ResultSet rs = db.query("sql", "EXPLAIN " + e.getValue())) {
            for (final String line : String.valueOf(rs.next().<Object>getProperty("executionPlanAsString")).split("\n"))
              if (line.contains("FETCH") || line.contains("SCAN"))
                System.out.println("    " + line.trim());
          }
        }
      }
      f.open().drop();
    }
  }
}
