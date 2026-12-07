// REMOVE WHEN: the UNIQUE index issue is filed and verified on its fix (2026-10-18).
// The issue's reproduction: a UNIQUE index on T.k; each case starts from a fresh type, optionally with one committed holder X of k = 1, then runs ONE transaction and
// prints whether it committed, which records hold k = 1 afterwards, and what the index returns for 1.
//   java UniqueMin.java <dir> [UNIQUE|UNIQUE_HASH]
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import java.util.*;

public class UniqueMin {
  static Database db; static String TYPE = "UNIQUE";
  public static void main(String[] a) throws Exception {
    if (a.length > 1) TYPE = a[1]; DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    run("A: insert k=1 twice", false, () -> { ins(1); ins(1); });
    run("B: holder X committed; insert k=1", true, () -> ins(1));
    run("C: holder X committed; delete X, insert k=1", true, () -> { del(); ins(1); });
    run("D: holder X committed; delete X, insert k=1 twice", true, () -> { del(); ins(1); ins(1); });
    run("E: holder X committed; update X k 1 -> 2, insert k=1 twice", true, () -> { upd(2); ins(1); ins(1); });
    run("F: holder X committed; delete X, insert k=1, update that record k 1 -> 1, insert k=1", true, () -> { del(); RID n = ins(1); n.asDocument().modify().set("k", 1).save(); ins(1); });
    withY = true;
    run("G: holder X committed, and Y with k=2; insert k=1, update X k 1 -> null, update Y k 2 -> 1, update Y k 1 -> 3", true, () -> {
      ins(1); upd(null); y.asDocument().modify().set("k", 1).save(); y.asDocument().modify().set("k", 3).save(); });
    withY = false;
    run("H: holder X committed; insert Y k=1, update Y k 1 -> 2", true, () -> { RID yy = ins(1); yy.asDocument().modify().set("k", 2).save(); System.out.println("RESULT H inside the transaction, before commit | " + state()); });
    run("I: holder X committed; insert Y k=1, delete Y", true, () -> { RID yy = ins(1); yy.asDocument().delete(); System.out.println("RESULT I inside the transaction, before commit | " + state()); });
    sqlCase();
    db.close();
  }
  static RID x, y; static boolean withY = false;
  static RID ins(int k) { MutableDocument d = db.newDocument("T"); d.set("k", k); d.save(); return d.getIdentity(); }
  static void del() { x.asDocument().delete(); }
  static void upd(Integer k) { x.asDocument().modify().set("k", k).save(); }

  static int n = 0;
  static void fresh(boolean holder) {
    String t = "T"; if (db.getSchema().existsType(t)) db.getSchema().dropType(t);
    db.command("sql", "CREATE DOCUMENT TYPE T").close(); db.command("sql", "CREATE PROPERTY T.k INTEGER").close(); db.command("sql", "CREATE INDEX ON T (k) " + TYPE).close();
    if (holder) db.transaction(() -> { x = ins(1); if (withY) y = ins(2); });
  }
  static void run(String label, boolean holder, Runnable tx) {
    fresh(holder);
    String res;
    try { db.begin(); tx.run(); db.commit(); res = "committed"; }
    catch (Exception e) { if (db.isTransactionActive()) db.rollback(); res = "refused: " + e.getClass().getSimpleName(); }
    System.out.println("RESULT " + label + " | " + res + " | " + state());
  }
  static void sqlCase() {
    fresh(true);
    String res;
    try { db.command("sqlscript", "BEGIN; DELETE FROM T WHERE k = 1; INSERT INTO T SET k = 1; INSERT INTO T SET k = 1; COMMIT;").close(); res = "committed"; }
    catch (Exception e) { if (db.isTransactionActive()) db.rollback(); res = "refused: " + e.getClass().getSimpleName(); }
    System.out.println("RESULT SQL: holder X committed; BEGIN; DELETE FROM T WHERE k = 1; INSERT INTO T SET k = 1; INSERT INTO T SET k = 1; COMMIT; | " + res + " | " + state());
  }
  static String state() { // k=1 holders, index get(1), and the SQL count through the index
    List<RID> holders = new ArrayList<>(); int all = 0;
    for (var it = db.iterateType("T", true); it.hasNext(); ) { Document d = it.next().asDocument(); all++; if (Objects.equals(d.get("k"), 1)) holders.add(d.getIdentity()); }
    List<RID> got = new ArrayList<>(); IndexCursor c = db.getSchema().getIndexByName("T[k]").get(new Object[] { 1 }); while (c.hasNext()) got.add(c.next().getIdentity());
    long q; try (var rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE k = 1")) { q = ((Number) rs.next().getProperty("c")).longValue(); }
    return "records " + all + ", holding k=1: " + holders.size() + ", index get(1): " + got.size() + ", SELECT count(*) WHERE k = 1: " + q;
  }
}
