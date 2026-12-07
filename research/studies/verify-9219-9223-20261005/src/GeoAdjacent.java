import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// #9094 adjacent cases (PR #9223: geo.lineString()/geo.polygon() accept the WKT a point() call returns, alongside [x, y]
// pairs): the docs' polygon() example with unprefixed point(), a mixed list, points from LET variables and from a stored
// property, the built polygon used by geo.within(), and an element that is neither (the error message).
public class GeoAdjacent {
  static Database db;

  static void run(String lang, String q) {
    String out;
    try {
      out = exec(lang, q);
    } catch (com.arcadedb.exception.TransactionException e) {
      db.begin();
      try { out = exec(lang, q); db.commit(); } catch (Throwable t) { if (db.isTransactionActive()) db.rollback(); out = describe(t); }
    } catch (Throwable t) {
      out = describe(t);
    }
    System.out.println(lang + " | " + q.replace("\n", " ") + "\n      -> " + out);
  }

  static String exec(String lang, String q) {
    try (ResultSet rs = db.command(lang, q)) {
      StringBuilder sb = new StringBuilder();
      int n = 0;
      while (rs.hasNext()) { Result r = rs.next(); if (n++ < 3) sb.append(r.toJSON()).append(' '); }
      return "rows=" + n + " " + sb;
    }
  }

  static String describe(Throwable t) {
    return t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0];
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    run("sql", "SELECT polygon([point(10, 10), point(20, 10), point(20, 20), point(10, 20), point(10, 10)]) AS polygon");
    run("sql", "SELECT geo.lineString([geo.point(0, 0), [10, 10], geo.point(20, 0)]) AS line");
    run("sql", "SELECT geo.lineString([$a, $b]) AS line LET $a = geo.point(1, 2), $b = geo.point(3, 4)");
    run("sql", "SELECT geo.within(geo.point(5, 5), geo.polygon([geo.point(0, 0), geo.point(10, 0), geo.point(10, 10), geo.point(0, 10), geo.point(0, 0)])) AS inside");
    run("sql", "SELECT geo.within(geo.point(15, 5), geo.polygon([geo.point(0, 0), geo.point(10, 0), geo.point(10, 10), geo.point(0, 10), geo.point(0, 0)])) AS inside");
    run("sql", "CREATE DOCUMENT TYPE P");
    run("sql", "INSERT INTO P SET k = 1, p = geo.point(1, 1)");
    run("sql", "INSERT INTO P SET k = 2, p = geo.point(2, 3)");
    run("sql", "SELECT geo.lineString(list(p)) AS line FROM (SELECT p FROM P ORDER BY k)");
    run("sql", "SELECT geo.lineString(['abc', geo.point(1, 1)]) AS line");
    run("sql", "SELECT geo.polygon([geo.point(0, 0), 'POINT (1 x)', geo.point(1, 1), geo.point(0, 0)]) AS poly");
    db.close();
  }
}
