import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.nio.file.*;
import java.util.*;
/** Geo <dbDir> <inDir> <outFile> [noindex]: phases load / update+delete / reopen; per predicate x shape id lists via index and via scan. */
public class Geo {
  static PrintWriter_ o;
  static class PrintWriter_ { java.io.PrintWriter p; PrintWriter_(String f) throws Exception { p = new java.io.PrintWriter(f); } void l(String s){ p.println(s); p.flush(); } }
  public static void main(String[] a) throws Exception {
    o = new PrintWriter_(a[2]);
    o.l("ENGINE " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Pt"); db.command("sql", "CREATE PROPERTY Pt.coords STRING"); db.command("sql", "CREATE PROPERTY Pt.id LONG");
    db.command("sql", "CREATE INDEX ON Pt (coords) GEOSPATIAL");
    List<String[]> shapes = rd(a[1] + "/shapes.tsv");
    db.begin();
    for (String[] r : rd(a[1] + "/pts.tsv")) db.newDocument("Pt").set("coords", r[1], "id", Long.parseLong(r[0])).save();
    db.commit();
    for (String[] r : rd(a[1] + "/pairs.tsv")) {
      for (String u : new String[] { "m", "km" }) {
        try (ResultSet rs = db.query("sql", "SELECT geo.distance(geo.geomFromText(?), geo.geomFromText(?), '" + u + "') AS d", r[0], r[1])) { o.l("DIST " + u + "\t" + r[0] + "\t" + r[1] + "\t" + rs.next().getProperty("d")); }
        catch (Throwable e) { o.l("DIST_ERR " + r[0] + " " + r[1] + " " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]); }
      }
    }
    for (String[] s : shapes) {
      try (ResultSet rs = db.query("sql", "SELECT geo.area(geo.geomFromText(?)) AS d", s[1])) { o.l("AREA\t" + s[0] + "\t" + rs.next().getProperty("d")); } catch (Throwable e) { o.l("AREA_ERR " + s[0] + " " + e); }
    }
    phase(db, shapes, "load");
    db.begin();
    for (String[] r : rd(a[1] + "/del.txt")) { try (ResultSet rs = db.command("sql", "DELETE FROM Pt WHERE id = " + r[0])) { rs.close(); } }
    for (String[] r : rd(a[1] + "/upd.tsv")) { try (ResultSet rs = db.command("sql", "UPDATE Pt SET coords = ? WHERE id = " + r[0], r[1])) { rs.close(); } }
    db.commit();
    phase(db, shapes, "mutated");
    db.close();
    db = f.open();
    phase(db, shapes, "reopen");
    for (String[] r : rd(a[1] + "/invalid.tsv")) {
      final Database fdb = db; try { fdb.transaction(() -> fdb.newDocument("Pt").set("coords", r[1], "id", Long.parseLong(r[0])).save()); o.l("INVALID_OK " + r[0] + " " + r[1]); }
      catch (Throwable e) { o.l("INVALID_ERR " + r[0] + " " + r[1] + " " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]); }
    }
    for (String[] s : shapes.subList(0, 1)) {
      o.l("INVQ within box_mid idx=" + ids(db, "SELECT id FROM Pt WHERE geo.within(coords, geo.geomFromText(?)) = true", s[1]).length() + " scan=" + ids(db, "SELECT id FROM Pt WHERE geo.within(coords.trim(), geo.geomFromText(?)) = true", s[1]));
    }
    db.close();
    o.l("DONE");
  }
  static void phase(Database db, List<String[]> shapes, String ph) {
    for (String fn : new String[] { "within", "intersects", "disjoint", "touches", "overlaps", "crosses", "equals" }) {
      for (String[] s : shapes) {
        String idx = ids(db, "SELECT id FROM Pt WHERE geo." + fn + "(coords, geo.geomFromText(?)) = true", s[1]);
        String scn = ids(db, "SELECT id FROM Pt WHERE geo." + fn + "(coords.trim(), geo.geomFromText(?)) = true", s[1]);
        o.l("Q\t" + ph + "\t" + fn + "\t" + s[0] + "\tidx=" + idx + "\tscan=" + scn);
      }
    }
    for (String[] s : shapes) {
      String c = ids(db, "SELECT id FROM Pt WHERE geo.contains(geo.geomFromText(?), coords) = true", s[1]);
      o.l("Q\t" + ph + "\tcontainsRev\t" + s[0] + "\tidx=" + c + "\tscan=" + c);
    }
    for (String[] s : shapes) {
      String c = ids(db, "SELECT id FROM Pt WHERE geo.dWithin(coords.trim(), geo.geomFromText(?), 3.0) = true", s[1].startsWith("POLYGON") ? "POINT (5 45)" : "POINT (5 45)");
      o.l("Q\t" + ph + "\tdWithin3_5_45\t" + s[0] + "\tidx=" + c + "\tscan=" + c); break;
    }
  }
  static String ids(Database db, String q, Object... p) {
    try (ResultSet rs = db.query("sql", q, p)) {
      TreeSet<Long> t = new TreeSet<>();
      while (rs.hasNext()) t.add(rs.next().<Number>getProperty("id").longValue());
      return t.toString().replace(" ", "");
    } catch (Throwable e) { return "ERR:" + e.getClass().getSimpleName() + ":" + String.valueOf(e.getMessage()).split("\n")[0]; }
  }
  static List<String[]> rd(String f) throws Exception {
    List<String[]> r = new ArrayList<>();
    for (String l : Files.readAllLines(Path.of(f))) if (!l.isBlank()) r.add(l.split("\t"));
    return r;
  }
}
