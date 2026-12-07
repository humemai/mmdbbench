// REMOVE WHEN: the draft issue-index-build-rollback.md is filed or dropped. IdxRollback: three committed records, then
//   begin; INSERT (into the indexed type, or into another type); CREATE INDEX; rollback
// for every index family. Prints, per case, how many records the index finds for key 1 / word 'w' / item 'b' next to what a scan of the type holds, the index entry count,
// and whether a second record with the committed key 1 is accepted by the UNIQUE index.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class IdxRollback {
  static Database db;
  static long cnt(String sql) { try (ResultSet rs = db.query("sql", sql)) { long c = 0; while (rs.hasNext()) { rs.next(); c++; } return c; } }
  public static void main(String[] a) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    DatabaseFactory F = new DatabaseFactory(a[0]); if (F.exists()) F.open().drop(); db = F.create(); int n = 0;
    String[][] fam = {{"LSM_TREE", "CREATE INDEX ON %s (k) NOTUNIQUE", "SELECT FROM %s WHERE k = 1"}, {"UNIQUE", "CREATE INDEX ON %s (k) UNIQUE", "SELECT FROM %s WHERE k = 1"},
      {"FULL_TEXT", "CREATE INDEX ON %s (s) FULL_TEXT", "SELECT FROM %s WHERE SEARCH_INDEX('%s[s]', 'w') = true"}, {"LSM_TREE BY ITEM", "CREATE INDEX ON %s (tags BY ITEM) NOTUNIQUE", "SELECT FROM %s WHERE tags CONTAINS 'b'"}};
    for (String[] fm : fam) for (String w : new String[] {"the indexed type", "another type"}) {
      String T = "T" + n, U = "U" + n; n++;
      db.command("sql", "CREATE DOCUMENT TYPE " + T); db.command("sql", "CREATE PROPERTY " + T + ".k INTEGER"); db.command("sql", "CREATE PROPERTY " + T + ".s STRING"); db.command("sql", "CREATE PROPERTY " + T + ".tags LIST"); db.command("sql", "CREATE DOCUMENT TYPE " + U);
      db.transaction(() -> { for (int i = 1; i <= 3; i++) db.command("sql", "INSERT INTO " + T + " SET k = " + i + ", s = 'w" + i + " w', tags = ['a" + i + "', 'b']"); });
      db.begin(); db.command("sql", w.startsWith("the") ? "INSERT INTO " + T + " SET k = 9, s = 'x', tags = ['z']" : "INSERT INTO " + U + " SET x = 1");
      db.command("sql", String.format(fm[1], T)); db.rollback();
      long found = cnt(String.format(fm[2], T, T)); long scan = 0; Iterator<com.arcadedb.database.Record> it = db.iterateType(T, true);
      while (it.hasNext()) { Document d = (Document) it.next(); boolean m = switch (fm[0]) { case "LSM_TREE", "UNIQUE" -> d.getInteger("k") == 1; case "FULL_TEXT" -> String.valueOf(d.get("s")).contains("w"); default -> ((List<?>) d.get("tags")).contains("b"); }; if (m) scan++; }
      long entries = 0; for (var ix : db.getSchema().getType(T).getAllIndexes(true)) entries = ix.countEntries();
      String dup = "-"; if (fm[0].equals("UNIQUE")) { try { db.transaction(() -> db.command("sql", "INSERT INTO " + T + " SET k = 1").close()); long two = 0; Iterator<com.arcadedb.database.Record> it2 = db.iterateType(T, true); while (it2.hasNext()) if (((Document) it2.next()).getInteger("k") == 1) two++; dup = "second k=1 ACCEPTED (a scan now holds " + two + " records with k=1)"; } catch (Throwable e) { dup = "second k=1 refused (" + e.getClass().getSimpleName() + ")"; } }
      System.out.println("RESULT " + fm[0] + " | " + w + " | index finds " + found + " | scan holds " + scan + " | index entries " + entries + " | " + dup);
    }
    db.close();
  }
}
