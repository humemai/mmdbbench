// REMOVE WHEN: the #10344 fresh-code probe (the automatic sorted UNIQUE build) is read and any finding filed.
// java UniqueBuildDiff.java DBDIR N: the same cases twice per N, once with the default threshold (sorted build at >= 10,000 records)
// and once with -Darcadedb.index.buildSortedUniqueMinRecords set by the caller; prints, per case, the CREATE INDEX outcome, the index
// entry count, lookups, a duplicate insert after the build, and the same after a reopen. The two runs are diffed by the caller.
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.schema.*;
import java.util.*;

public class UniqueBuildDiff {
  static Database db;
  public static void main(String[] a) throws Exception {
    int n = Integer.parseInt(a[1]);
    System.out.println("RESULT engine " + com.arcadedb.Constants.getBuildNumber().substring(0, 10) + " threshold=" + System.getProperty("arcadedb.index.buildSortedUniqueMinRecords", "default") + " n=" + n);
    String[] cases = { "unique", "dup-in-type", "dup-across-subtype", "nulls", "composite-ok", "composite-dup", "dup-only-null-other", "list-values" };
    int c = 0;
    for (String cs : cases) {
      DatabaseFactory f = new DatabaseFactory(a[0] + "/c" + (c++)); if (f.exists()) f.open().drop(); db = f.create();
      db.getSchema().createDocumentType("P"); DocumentType s = db.getSchema().createDocumentType("S"); s.addSuperType("P");
      db.command("sql", "CREATE PROPERTY P.k " + (cs.equals("list-values") ? "LIST" : "STRING"));
      db.command("sql", "CREATE PROPERTY P.j INTEGER");
      db.begin();
      for (int i = 0; i < n; i++) {
        String t = (cs.equals("dup-across-subtype") && i % 2 == 1) ? "S" : "P";
        MutableDocument d = db.newDocument(t);
        Object k = "k" + i;
        if (cs.equals("dup-in-type") && i == n - 1) k = "k0";
        if (cs.equals("dup-across-subtype") && i == n - 1) k = "k0";
        if (cs.equals("nulls") && i % 1000 == 0) k = null;
        if (cs.equals("dup-only-null-other") && i % 1000 == 0) k = null;
        if (cs.equals("list-values")) k = List.of("a" + i, "b" + (i % 3));
        d.set("k", k); d.set("j", cs.startsWith("composite") ? (i % 7) : i);
        if (cs.equals("composite-dup") && i == n - 1) { d.set("k", "k0"); d.set("j", 0); }
        d.save();
      }
      db.commit();
      String idx = cs.startsWith("composite") ? "CREATE INDEX ON P (k, j) UNIQUE" : "CREATE INDEX ON P (k) UNIQUE";
      String out; long t0 = System.nanoTime();
      try { db.command("sql", idx).close(); out = "ok"; } catch (Exception e) { out = "REFUSED " + e.getClass().getSimpleName() + ": " + first(e.getMessage()); }
      System.out.println("RESULT " + cs + " | " + idx + " -> " + out + " | " + state(cs));
      if (out.equals("ok")) {
        String dup; db.begin();
        try { db.newDocument("P").set("k", cs.equals("list-values") ? List.of("a0", "zz") : "k1").set("j", cs.startsWith("composite") ? 1 % 7 : 1).save(); db.commit(); dup = "accepted"; }
        catch (Exception e) { try { db.rollback(); } catch (Exception e2) { } dup = "refused " + e.getClass().getSimpleName(); }
        System.out.println("RESULT " + cs + " | duplicate insert after the build -> " + dup);
      }
      db.close(); db = f.open();
      System.out.println("RESULT " + cs + " | after reopen | " + state(cs));
      db.close();
    }
    System.exit(0);
  }
  static String first(String m) { return m == null ? "null" : m.split("\n")[0].replaceAll("_[0-9]{10,}", "_N"); }
  static String state(String cs) {
    StringBuilder b = new StringBuilder();
    for (Index ix : db.getSchema().getType("P").getAllIndexes(true)) {
      long cnt = -1; try { cnt = ((TypeIndex) ix).countEntries(); } catch (Exception e) { }
      b.append(ix.getName()).append(" entries=").append(cnt).append(" ");
    }
    try (var rs = db.query("sql", "SELECT count(*) AS c FROM P WHERE k = 'k5'")) { b.append("k5=").append(rs.next().<Object>getProperty("c")).append(" "); } catch (Exception e) { b.append("k5=EXC "); }
    try (var rs = db.query("sql", "SELECT count(*) AS c FROM P")) { b.append("rows=").append(rs.next().<Object>getProperty("c")); }
    return b.length() == 0 ? "no index" : b.toString().trim();
  }
}
