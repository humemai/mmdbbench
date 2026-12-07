import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * GEOSPATIAL index answers against a scan and a Java ground truth. Pt(coords STRING WKT 'POINT (x y)', id LONG), a
 * GEOSPATIAL index on coords, N random points in x [-20, 40), y [30, 60), committed every COMMIT. For several axis-aligned
 * boxes: count of geo.within(coords, box) = true and geo.intersects through the index, through coords.trim() (no index),
 * and in Java. Then 10% deleted and 10% moved, checked again; then, in an open transaction, 1,000 points inserted inside
 * one box and checked again before rollback.
 *
 *   java GeoDiff <dbDir> <n> <commit>
 */
public class GeoDiff {
  static int bad = 0;
  static final Map<RID, double[]> truth = new HashMap<>();

  public static void main(String[] a) {
    final int n = Integer.parseInt(a[1]), commit = Integer.parseInt(a[2]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", commit every " + commit);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Pt");
    db.command("sql", "CREATE PROPERTY Pt.coords STRING");
    db.command("sql", "CREATE PROPERTY Pt.id LONG");
    db.command("sql", "CREATE INDEX ON Pt (coords) GEOSPATIAL");
    final Random rnd = new Random(61);
    db.begin();
    for (int i = 0; i < n; i++) {
      final double x = -20 + rnd.nextDouble() * 60, y = 30 + rnd.nextDouble() * 30;
      final var d = db.newDocument("Pt").set("coords", wkt(x, y), "id", (long) i);
      d.save();
      truth.put(d.getIdentity(), new double[] { x, y });
      if ((i + 1) % commit == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final double[][] boxes = { { 0, 40, 10, 50 }, { -20, 30, 40, 60 }, { 12.3, 41.7, 12.6, 42.0 }, { 35, 55, 45, 65 }, { -5, 44, 5, 46 } };
    try (ResultSet rs = db.query("sql", "EXPLAIN SELECT count(*) AS c FROM Pt WHERE geo.within(coords, geo.geomFromText(?)) = true", box(boxes[0]))) {
      final String p = rs.next().getProperty("executionPlanAsString");
      System.out.println("\nRESULT plan uses the index: " + (p != null && p.contains("INDEX")));
    }
    check(db, boxes, "after the load");
    final List<RID> rids = new ArrayList<>(truth.keySet());
    Collections.shuffle(rids, rnd);
    db.begin();
    for (int i = 0; i < rids.size() / 10; i++) {
      rids.get(i).asDocument().delete();
      truth.remove(rids.get(i));
      if ((i + 1) % commit == 0) {
        db.commit();
        db.begin();
      }
    }
    for (int i = rids.size() / 10; i < rids.size() / 5; i++) {
      final double x = -20 + rnd.nextDouble() * 60, y = 30 + rnd.nextDouble() * 30;
      rids.get(i).asDocument().modify().set("coords", wkt(x, y)).save();
      truth.put(rids.get(i), new double[] { x, y });
      if ((i + 1) % commit == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    check(db, boxes, "after deletes and moves");
    db.begin();
    final List<RID> added = new ArrayList<>();
    for (int i = 0; i < 1000; i++) {
      final double x = 0.5 + rnd.nextDouble() * 9, y = 40.5 + rnd.nextDouble() * 9;
      final var d = db.newDocument("Pt").set("coords", wkt(x, y), "id", -1L - i);
      d.save();
      truth.put(d.getIdentity(), new double[] { x, y });
      added.add(d.getIdentity());
    }
    check(db, boxes, "inside a transaction");
    db.rollback();
    added.forEach(truth::remove);
    System.out.println("\nRESULT " + (bad == 0 ? "all agree" : bad + " disagree"));
    db.close();
  }

  static String wkt(double x, double y) {
    return String.format(Locale.ROOT, "POINT (%.6f %.6f)", x, y);
  }

  static String box(double[] b) {
    return String.format(Locale.ROOT, "POLYGON ((%f %f, %f %f, %f %f, %f %f, %f %f))", b[0], b[1], b[2], b[1], b[2], b[3], b[0], b[3], b[0], b[1]);
  }

  static void check(Database db, double[][] boxes, String when) {
    for (double[] b : boxes) {
      long t = 0;
      for (double[] p : truth.values()) {
        final double x = Double.parseDouble(String.format(Locale.ROOT, "%.6f", p[0])), y = Double.parseDouble(String.format(Locale.ROOT, "%.6f", p[1]));
        if (x > b[0] && x < b[2] && y > b[1] && y < b[3])
          t++;
      }
      final long wi = c(db, "SELECT count(*) AS c FROM Pt WHERE geo.within(coords, geo.geomFromText(?)) = true", box(b));
      final long ws = c(db, "SELECT count(*) AS c FROM Pt WHERE geo.within(coords.trim(), geo.geomFromText(?)) = true", box(b));
      final long ii = c(db, "SELECT count(*) AS c FROM Pt WHERE geo.intersects(coords, geo.geomFromText(?)) = true", box(b));
      final long is = c(db, "SELECT count(*) AS c FROM Pt WHERE geo.intersects(coords.trim(), geo.geomFromText(?)) = true", box(b));
      final boolean ok = wi == ws && ws == t && ii == is && is == t;
      if (!ok)
        bad++;
      System.out.printf("%nRESULT %-24s box %-28s within index %6d scan %6d | intersects index %6d scan %6d | java %6d %s%n", when, Arrays.toString(b), wi,
          ws, ii, is, t, ok ? "ok" : "WRONG");
    }
  }

  static long c(Database db, String q, Object... p) {
    try (ResultSet rs = db.query("sql", q, p)) {
      return rs.next().<Number>getProperty("c").longValue();
    } catch (Exception e) {
      System.out.println("\nRESULT ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
      return -1;
    }
  }
}
