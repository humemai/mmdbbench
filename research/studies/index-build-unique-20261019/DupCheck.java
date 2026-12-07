// REMOVE WHEN: the UNIQUE index build issue is filed and the SORTED workaround is answered in Discussion #9559 (2026-10-19).
// Does the SORTED build of a UNIQUE index on a populated type refuse a duplicate key the way the DEFAULT build does, and
// how long do both take? N vertices with unique random string ids, optionally one duplicated id; then
// CREATE INDEX ON WORK (id) UNIQUE [METADATA {buildMode: 'SORTED'}], the outcome, whether the index exists afterwards,
// its entry count, and an index lookup of the duplicated id.   java DupCheck.java <dir> <n> <DEFAULT|SORTED> <dup 0|1>
import com.arcadedb.database.*;
import java.util.*;

public class DupCheck {
  public static void main(String[] a) throws Exception {
    String dir = a[0]; int n = Integer.parseInt(a[1]); String mode = a[2]; boolean dup = a[3].equals("1");
    DatabaseFactory f = new DatabaseFactory(dir); if (f.exists()) f.open().drop(); Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE WORK").close(); db.command("sql", "CREATE PROPERTY WORK.id STRING").close();
    Random r = new Random(7); List<Integer> ids = new ArrayList<>(); for (int i = 0; i < n; i++) ids.add(i); Collections.shuffle(ids, r);
    String dupId = "https://openalex.org/W" + (1_000_000_000L + ids.get(n / 2));
    for (int i = 0; i < n; ) {
      db.begin();
      for (int b = 0; b < 20_000 && i < n; b++, i++) db.newVertex("WORK").set("id", "https://openalex.org/W" + (1_000_000_000L + ids.get(i))).save();
      db.commit();
    }
    if (dup) db.transaction(() -> db.newVertex("WORK").set("id", dupId).save());
    long t0 = System.nanoTime(); String out;
    try { db.command("sql", "CREATE INDEX ON WORK (id) UNIQUE" + (mode.equals("SORTED") ? " METADATA {buildMode: 'SORTED'}" : "")).close(); out = "built"; }
    catch (Exception e) { out = "refused " + e.getClass().getSimpleName(); }
    double ms = (System.nanoTime() - t0) / 1e6;
    boolean exists = db.getSchema().existsIndex("WORK[id]");
    String detail = "";
    if (exists) {
      long entries = db.getSchema().getIndexByName("WORK[id]").countEntries();
      int hits = 0; var c = db.getSchema().getIndexByName("WORK[id]").get(new Object[] { dupId }); while (c.hasNext()) { c.next(); hits++; }
      detail = ", entries " + entries + ", lookups of the duplicated id " + hits;
    }
    long rows; try (var rs = db.query("sql", "SELECT count(*) AS c FROM WORK")) { Object c = rs.next().getProperty("c"); rows = ((Number) c).longValue(); }
    System.out.printf("RESULT n %d mode %s duplicate %s -> %s in %.0f ms; index exists %s%s; records %d%n", n, mode, dup, out, ms, exists, detail, rows);
    db.close();
  }
}
