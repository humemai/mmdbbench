import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
/** Min <dbDir>: minimal cases, scan and GEOSPATIAL index. */
public class Min {
  static Database db;
  static String q(String sql, Object... p) {
    try (ResultSet rs = db.query("sql", sql, p)) { StringBuilder b = new StringBuilder(); while (rs.hasNext()) b.append(rs.next().toMap()).append(' '); return b.toString().trim(); }
    catch (Throwable e) { return "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
  }
  static void t(String label, String sql, Object... p) { System.out.println("MIN " + label + " -> " + q(sql, p)); }
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    System.out.println("MIN engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE DOCUMENT TYPE Pt"); db.command("sql", "CREATE PROPERTY Pt.coords STRING"); db.command("sql", "CREATE INDEX ON Pt (coords) GEOSPATIAL");
    String[] pts = { "POINT (0 0)", "POINT (0 89)", "POINT (-179.5 0)", "POINT (100 50)", "POINT (0 -89)" };
    db.transaction(() -> { for (String p : pts) db.newDocument("Pt").set("coords", p).save(); });
    String cap = "POLYGON ((-180 80, 180 80, 180 90, -180 90, -180 80))";
    t("polar cap lon -180..180: POINT(0 89) within", "SELECT geo.within(geo.geomFromText('POINT (0 89)'), geo.geomFromText(?)) AS r", cap);
    t("polar cap: POINT(0 89) intersects", "SELECT geo.intersects(geo.geomFromText('POINT (0 89)'), geo.geomFromText(?)) AS r", cap);
    t("polar cap: area", "SELECT geo.area(geo.geomFromText(?)) AS r", cap);
    t("polar cap index within", "SELECT coords FROM Pt WHERE geo.within(coords, geo.geomFromText(?)) = true", cap);
    t("polar cap scan within", "SELECT coords FROM Pt WHERE geo.within(coords.trim(), geo.geomFromText(?)) = true", cap);
    for (int w : new int[] { 90, 100, 150, 170, 179, 180 }) {
      String poly = String.format("POLYGON ((-%d -10, %d -10, %d 10, -%d 10, -%d -10))", w, w, w, w, w);
      t("lon -" + w + "..." + w + ": POINT(0 0) within (expect true)", "SELECT geo.within(geo.geomFromText('POINT (0 0)'), geo.geomFromText(?)) AS r", poly);
    }
    String hg = "POLYGON ((-179 -85, 179 -85, 179 85, -179 85, -179 -85))";
    t("huge -179..179: POINT(0 0) within (expect true)", "SELECT geo.within(geo.geomFromText('POINT (0 0)'), geo.geomFromText(?)) AS r", hg);
    t("huge: POINT(-179.5 0) within (expect false)", "SELECT geo.within(geo.geomFromText('POINT (-179.5 0)'), geo.geomFromText(?)) AS r", hg);
    t("huge index within", "SELECT coords FROM Pt WHERE geo.within(coords, geo.geomFromText(?)) = true", hg);
    t("huge scan within", "SELECT coords FROM Pt WHERE geo.within(coords.trim(), geo.geomFromText(?)) = true", hg);
    t("huge scan disjoint", "SELECT coords FROM Pt WHERE geo.disjoint(coords.trim(), geo.geomFromText(?)) = true", hg);
    t("huge area", "SELECT geo.area(geo.geomFromText(?)) AS r", hg);
    String box = "POLYGON ((0 0, 20 0, 20 20, 0 20, 0 0))";
    t("dWithin(POINT(1 1), box 0..20, 0.5 deg) (distance 0, expect true)", "SELECT geo.dWithin(geo.geomFromText('POINT (1 1)'), geo.geomFromText(?), 0.5) AS r", box);
    t("dWithin(POINT(10 10) (center), box, 0.5) ", "SELECT geo.dWithin(geo.geomFromText('POINT (10 10)'), geo.geomFromText(?), 0.5) AS r", box);
    t("dWithin(POINT(21 10), box, 2) (edge distance 1, expect true)", "SELECT geo.dWithin(geo.geomFromText('POINT (21 10)'), geo.geomFromText(?), 2) AS r", box);
    t("dWithin(POINT(179.5 0), POINT(-179.5 0), 2) (1 deg across antimeridian)", "SELECT geo.dWithin(geo.geomFromText('POINT (179.5 0)'), geo.geomFromText('POINT (-179.5 0)'), 2) AS r");
    t("distance(179.5 0, -179.5 0) m", "SELECT geo.distance(geo.geomFromText('POINT (179.5 0)'), geo.geomFromText('POINT (-179.5 0)')) AS r");
    t("distance polygon vs point (bbox center?)", "SELECT geo.distance(geo.geomFromText(?), geo.geomFromText('POINT (10 10)')) AS r", box);
    t("distance(POINT(0 90), POINT(120 90)) m (expect 0)", "SELECT geo.distance(geo.geomFromText('POINT (0 90)'), geo.geomFromText('POINT (120 90)')) AS r");
    db.transaction(() -> db.newDocument("Pt").set("coords", "POINT (10 95)").save());
    t("after inserting 'POINT (10 95)': index within box (0..20)", "SELECT coords FROM Pt WHERE geo.within(coords, geo.geomFromText(?)) = true", box);
    t("after inserting 'POINT (10 95)': scan within box", "SELECT coords FROM Pt WHERE geo.within(coords.trim(), geo.geomFromText(?)) = true", box);
    db.close();
  }
}
