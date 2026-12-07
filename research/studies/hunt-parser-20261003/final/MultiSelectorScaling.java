import com.arcadedb.database.*;
import java.util.*;

/**
 * SQL: parse time of a statement with a multi-value array selector, tags[0,1,2,...,N-1], against N, next to the same N numbers in an array literal and in an IN list.
 * Times are laptop numbers, compared within one run (ms, parse only, every statement distinct so that the statement cache is not hit).
 */
public class MultiSelectorScaling {
  static String nums(int n, int offset) { StringBuilder sb = new StringBuilder(); for (int i = 0; i < n; i++) { if (i > 0) sb.append(','); sb.append(i + offset); } return sb.toString(); }

  static long parse(Database db, String sql) {
    long t0 = System.nanoTime();
    db.getQueryEngine("sql").analyze(sql);
    return (System.nanoTime() - t0) / 1_000_000;
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    try (Database db = f.create()) {
      System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
      db.command("sql", "CREATE DOCUMENT TYPE T");
      for (int i = 0; i < 20; i++) parse(db, "SELECT tags[" + nums(500, i) + "] AS x FROM T"); // warm-up
      System.out.println("N        chars   tags[0..N-1] ms   [0..N-1] literal ms   id IN [0..N-1] ms");
      for (int n : new int[] {2500, 5000, 10000, 20000}) {
        long m = parse(db, "SELECT tags[" + nums(n, 0) + "] AS x FROM T");
        long l = parse(db, "SELECT [" + nums(n, 1) + "] AS x FROM T");
        long in = parse(db, "SELECT FROM T WHERE id IN [" + nums(n, 2) + "]");
        System.out.printf("%-8d %-7d %12d %20d %20d%n", n, nums(n, 0).length() + 22, m, l, in);
      }
    }
  }
}
