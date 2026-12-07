// Verification of ArcadeData/arcadedb#10741 (closed by #10793): after a GraphBatch killed before close(), a plain CHECK DATABASE FIX relinks the
// orphan edge records (result: relinkedOrphanEdgeRecords, orphanEdgeRecordsLeftToRelink), FIX DELETE ORPHANS still deletes them.
// Usage: java -cp 'JARS/*:CLASSES' Verify10741 MODE DBDIR   MODE = fix (plain FIX on the killed database) | delete (FIX DELETE ORPHANS on a copy)
// Prints CHECK ok / CHECK FAIL / INFO lines, exits 1 on any FAIL.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class Verify10741 {
  static int fails = 0;
  static final int EDGES = 20_000, VERTICES = 10_000;

  static void check(String what, boolean ok, Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok)
      fails++;
  }

  static long q(Database db, String sql) {
    try (ResultSet rs = db.query("sql", sql)) {
      return ((Number) rs.next().getProperty("c")).longValue();
    }
  }

  static long num(Map<String, Object> r, String name) {
    final Object o = r.get(name);
    return o == null ? -1 : ((Number) o).longValue();
  }

  /** Runs CHECK DATABASE with the suffix and returns the properties of its one result row. */
  static Map<String, Object> check(Database db, String suffix) {
    try (ResultSet rs = db.command("sql", "CHECK DATABASE" + suffix)) {
      final Result r = rs.next();
      final Map<String, Object> m = new HashMap<>();
      for (String k : r.getPropertyNames())
        m.put(k, r.getProperty(k));
      return m;
    }
  }

  public static void main(String[] a) {
    final String mode = a[0];
    final Database db = new DatabaseFactory(a[1]).open();
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version") + " mode " + mode);
    final long records = q(db, "SELECT count(*) AS c FROM E");
    final long reachable0 = q(db, "SELECT sum(outE('E').size()) AS c FROM V");
    check("killed database: 20000 committed edge records, none reachable", records == EDGES && reachable0 == 0, records + " records, " + reachable0 + " reachable");
    final Map<String, Object> report = check(db, "");
    final long orphans = num(report, "unreachableEdgeRecords");
    check("CHECK DATABASE (report) finds the orphans and changes nothing", orphans > 0 && q(db, "SELECT count(*) AS c FROM E") == EDGES,
        "unreachableEdgeRecords " + orphans);

    if (mode.equals("delete")) {
      final Map<String, Object> del = check(db, " FIX DELETE ORPHANS");
      check("FIX DELETE ORPHANS still deletes the orphans (removedRecords == unreachableEdgeRecords, relinked 0, 0 edge records left)",
          num(del, "removedRecords") == orphans && Math.max(0, num(del, "relinkedOrphanEdgeRecords")) == 0 && q(db, "SELECT count(*) AS c FROM E") == 0,
          "removedRecords " + num(del, "removedRecords") + " relinkedOrphanEdgeRecords " + num(del, "relinkedOrphanEdgeRecords"));
      db.close();
      System.out.println("RESULT fails=" + fails);
      System.exit(fails == 0 ? 0 : 1);
    }

    final Map<String, Object> first = check(db, " FIX");
    long relinked = Math.max(0, num(first, "relinkedOrphanEdgeRecords"));
    final long left1 = num(first, "orphanEdgeRecordsLeftToRelink");
    System.out.println("INFO first FIX: relinkedOrphanEdgeRecords " + num(first, "relinkedOrphanEdgeRecords") + " orphanEdgeRecordsLeftToRelink " + left1
        + " reconnectedEdges " + num(first, "reconnectedEdges") + " removedRecords " + num(first, "removedRecords") + " (-1 = property absent)");
    check("plain FIX reports relinkedOrphanEdgeRecords > 0", num(first, "relinkedOrphanEdgeRecords") > 0, num(first, "relinkedOrphanEdgeRecords"));
    check("plain FIX removes nothing", num(first, "removedRecords") == 0, num(first, "removedRecords"));
    long left = left1;
    int runs = 1;
    while (left > 0 && runs < 50) {
      final Map<String, Object> next = check(db, " FIX");
      relinked += Math.max(0, num(next, "relinkedOrphanEdgeRecords"));
      left = num(next, "orphanEdgeRecordsLeftToRelink");
      runs++;
    }
    System.out.println("INFO FIX runs: " + runs + ", relinked in total " + relinked + ", left " + left);
    check("relinked in total equals the orphans reported (" + orphans + ") and nothing is left to relink", relinked == orphans && left <= 0, relinked + " of " + orphans + ", left " + left);

    check("edge records unchanged after FIX (20000)", q(db, "SELECT count(*) AS c FROM E") == EDGES, q(db, "SELECT count(*) AS c FROM E"));
    final long outE = q(db, "SELECT sum(outE('E').size()) AS c FROM V"), inE = q(db, "SELECT sum(inE('E').size()) AS c FROM V"),
        outV = q(db, "SELECT sum(out('E').size()) AS c FROM V");
    check("every edge traversable: sum(outE) == sum(inE) == sum(out) == 20000", outE == EDGES && inE == EDGES && outV == EDGES, outE + "/" + inE + "/" + outV);
    final Set<Integer> eids = new HashSet<>();
    try (ResultSet rs = db.query("sql", "SELECT expand(outE('E')) FROM V")) {
      while (rs.hasNext())
        eids.add(((Number) rs.next().getProperty("eid")).intValue());
    }
    check("expand(outE('E')) returns 20000 distinct eids (each edge exactly once)", eids.size() == EDGES, eids.size());

    final Map<RID, Integer> idOf = new HashMap<>();
    try (ResultSet rs = db.query("sql", "SELECT @rid AS r, id FROM V")) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        idOf.put(((RID) r.getProperty("r")).getIdentity(), ((Number) r.getProperty("id")).intValue());
      }
    }
    int wrong = 0, seen = 0;
    try (ResultSet rs = db.query("sql", "SELECT eid, @out AS s, @in AS d FROM E")) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        final int i = ((Number) r.getProperty("eid")).intValue();
        final Integer s = idOf.get(((RID) r.getProperty("s")).getIdentity()), d = idOf.get(((RID) r.getProperty("d")).getIdentity());
        seen++;
        if (s == null || d == null || s != (i * 7) % VERTICES || d != (i * 13 + 1) % VERTICES)
          wrong++;
      }
    }
    check("the endpoints of each edge record are those the batch created (0 wrong of " + seen + ")", wrong == 0 && seen == EDGES, wrong);
    // a sample traversal from one vertex: vertex with id 0 has the edges i with (i*7)%10000 == 0
    long expectOut0 = 0;
    for (int i = 0; i < EDGES; i++)
      if ((i * 7) % VERTICES == 0)
        expectOut0++;
    final long gotOut0 = q(db, "SELECT outE('E').size() AS c FROM V WHERE id = 0");
    check("vertex id 0 has outE size " + expectOut0 + " as the batch planned", gotOut0 == expectOut0, gotOut0);

    final Map<String, Object> after = check(db, "");
    check("CHECK DATABASE after FIX: unreachableEdgeRecords, edgesMissingOutReference, edgesMissingInReference all 0",
        num(after, "unreachableEdgeRecords") == 0 && num(after, "edgesMissingOutReference") == 0 && num(after, "edgesMissingInReference") == 0,
        num(after, "unreachableEdgeRecords") + "/" + num(after, "edgesMissingOutReference") + "/" + num(after, "edgesMissingInReference"));
    db.close();
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version"));
    System.exit(fails == 0 ? 0 : 1);
  }
}
