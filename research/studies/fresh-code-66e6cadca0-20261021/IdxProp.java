// REMOVE WHEN: see run.sh. IdxProp: an index of the super type propagated to a type that already holds committed records (ALTER TYPE ... SUPERTYPE), inside a transaction that wrote to
// that type / to another type / nothing, committed or rolled back; the oracle is a scan.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class IdxProp {
  static Database db;
  static long cnt(String sql) { try (ResultSet rs = db.query("sql", sql)) { long c = 0; while (rs.hasNext()) { rs.next(); c++; } return c; } }
  public static void main(String[] a) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    DatabaseFactory F = new DatabaseFactory(a[0]); if (F.exists()) F.open().drop(); db = F.create(); int n = 0;
    for (String fam : new String[] {"tree", "unique", "vec"}) for (String w : new String[] {"none", "sub", "other", "parent"}) for (String end : new String[] {"commit", "rollback"}) {
      String P = "P" + n, S = "S" + n, U = "U" + n; n++; String res;
      try {
        db.command("sql", "CREATE DOCUMENT TYPE " + P); db.command("sql", "CREATE PROPERTY " + P + ".k INTEGER"); db.command("sql", "CREATE PROPERTY " + P + ".v ARRAY_OF_FLOATS");
        db.command("sql", "CREATE DOCUMENT TYPE " + S); db.command("sql", "CREATE PROPERTY " + S + ".k INTEGER"); db.command("sql", "CREATE PROPERTY " + S + ".v ARRAY_OF_FLOATS"); db.command("sql", "CREATE DOCUMENT TYPE " + U);
        String idx = fam.equals("vec") ? "CREATE INDEX ON " + P + " (v) LSM_VECTOR METADATA {dimensions: 3, similarity: 'COSINE'}" : "CREATE INDEX ON " + P + " (k) " + (fam.equals("unique") ? "UNIQUE" : "NOTUNIQUE");
        db.command("sql", idx);
        db.transaction(() -> { for (int i = 1; i <= 5; i++) { db.command("sql", "INSERT INTO " + S + " SET k = " + (100 + i) + ", v = [0.5, " + i + ", 0.2]"); db.command("sql", "INSERT INTO " + P + " SET k = " + i + ", v = [" + i + ", 0.5, 0.1]"); } });
        db.begin();
        switch (w) { case "sub" -> db.command("sql", "INSERT INTO " + S + " SET k = 200, v = [0.5, 9, 0.2]"); case "other" -> db.command("sql", "INSERT INTO " + U + " SET x = 1"); case "parent" -> db.command("sql", "INSERT INTO " + P + " SET k = 300, v = [9, 0.5, 0.1]"); default -> {} }
        db.command("sql", "ALTER TYPE " + S + " SUPERTYPE +" + P).close();
        if (end.equals("commit")) db.commit(); else db.rollback();
        long total = cnt("SELECT FROM " + P) , viaIdx; String how;
        if (fam.equals("vec")) { viaIdx = cnt("SELECT expand(vectorNeighbors('" + P + "[v]', [3, 0.5, 0.1], 100))"); how = "neighbors"; }
        else { viaIdx = 0; for (int k : new int[] {1, 2, 101, 105, 200, 300}) viaIdx += cnt("SELECT FROM " + P + " WHERE k = " + k); long exp = 0; for (int k : new int[] {1, 2, 101, 105, 200, 300}) { try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM " + P)) {} }
          long scanKeys = 0; Iterator<com.arcadedb.database.Record> it = db.iterateType(P, true); Set<Integer> ks = new HashSet<>(Arrays.asList(1, 2, 101, 105, 200, 300)); while (it.hasNext()) if (ks.contains(((Document) it.next()).getInteger("k"))) scanKeys++; total = scanKeys; how = "keyLookups"; }
        res = (viaIdx == total ? "OK       " : "MISMATCH ") + "scan=" + total + " " + how + "=" + viaIdx;
      } catch (Throwable e) { try { if (db.isTransactionActive()) db.rollback(); } catch (Throwable x) {} res = "ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' '); }
      System.out.println("RESULT " + fam + " | write=" + w + " | " + end + " | " + res);
    }
    db.close();
  }
}
