// REMOVE WHEN: the in-transaction index visibility probe is filed or dropped (2026-10-18). ONE thread. Inside each transaction,
// after EVERY operation (insert with a key, update a key, delete), every key is looked up through the index (index.get and
// SELECT ... WHERE k = ?) and held against a model of what the transaction has done so far (read your own writes). The same
// on a type without an index is the control. After commit the committed state is checked too.
//   java TxVisibility.java <dir> <NOTUNIQUE|UNIQUE|NONE> <seedFrom> <seedTo> [keys=8] [commits=300]
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import java.util.*;

public class TxVisibility {
  static String KIND; static int KEYS; static boolean ONCE = System.getenv("ONCE") != null;   // ONCE: a transaction touches each record at most once (rules out #10265/#10269's shapes)
  public static void main(String[] a) throws Exception {
    KIND = a[1]; long s0 = Long.parseLong(a[2]), s1 = Long.parseLong(a[3]);
    KEYS = a.length > 4 ? Integer.parseInt(a[4]) : 8; int commits = a.length > 5 ? Integer.parseInt(a[5]) : 300;
    int bad = 0;
    for (long seed = s0; seed <= s1; seed++) bad += run(a[0] + "/v" + seed, seed, commits);
    System.out.println("DONE " + KIND + " seeds " + s0 + ".." + s1 + " keys " + KEYS + ": " + bad + " wrong");
  }

  static int run(String path, long seed, int commits) throws Exception {
    DatabaseFactory f = new DatabaseFactory(path); if (f.exists()) f.open().drop(); Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE T").close(); db.command("sql", "CREATE PROPERTY T.k INTEGER").close();
    if (!KIND.equals("NONE")) db.command("sql", "CREATE INDEX ON T (k) " + KIND).close();
    Index idx = KIND.equals("NONE") ? null : db.getSchema().getIndexByName("T[k]");
    Map<RID, Integer> committed = new HashMap<>(); Random r = new Random(seed); List<String> history = new ArrayList<>();
    for (int c = 0; c < commits; c++) {
      Map<RID, Integer> model = new HashMap<>(committed); List<String> ops = new ArrayList<>(); Set<RID> touched = new HashSet<>();
      try {
        db.begin();
        for (int op = 1 + r.nextInt(6); op > 0; op--) {
          int kind = r.nextInt(7); List<RID> live = new ArrayList<>(model.keySet()); if (ONCE) live.removeAll(touched); Collections.sort(live);
          if (kind < 3 || live.isEmpty()) { int key = r.nextInt(KEYS); MutableDocument d = db.newDocument("T"); d.set("k", key); d.save(); model.put(d.getIdentity(), key); touched.add(d.getIdentity()); ops.add("insert " + d.getIdentity() + " k=" + key); }
          else {
            RID e = live.get(r.nextInt(live.size())); touched.add(e);
            if (kind < 5) { int key = r.nextInt(KEYS); e.asDocument().modify().set("k", key).save(); ops.add("update " + e + " k " + model.get(e) + " -> " + key); model.put(e, key); }
            else { e.asDocument().delete(); ops.add("delete " + e + " (k was " + model.get(e) + ")"); model.remove(e); }
          }
          String w = check(db, idx, model);
          if (w != null) { report(seed, c, "inside the transaction, after: " + String.join("; ", ops), w); db.rollback(); db.close(); return 1; }
        }
        db.commit(); committed = model; history.add("commit " + c + ": " + String.join("; ", ops));
      } catch (Exception e) {
        if (db.isTransactionActive()) db.rollback();
        if (!(KIND.equals("UNIQUE") && e.getClass().getSimpleName().contains("DuplicatedKey"))) { report(seed, c, String.join("; ", ops), "unexpected " + e); db.close(); return 1; }
        history.add("refused " + c + ": " + String.join("; ", ops)); continue;   // a UNIQUE refusal: the transaction is dropped, committed stays as it was
      }
      String w = check(db, idx, committed);
      if (w != null) { report(seed, c, "after commit: " + String.join("; ", ops), w); if (System.getenv("HISTORY") != null) for (String h : history) System.out.println("  HIST " + h); db.close(); return 1; }
    }
    System.out.println("RESULT seed " + seed + " ok"); db.close(); return 0;
  }

  static void report(long seed, int c, String where, String w) { System.out.println("RESULT seed " + seed + " WRONG at commit " + c + ": " + w); System.out.println("  " + where); }

  static String check(Database db, Index idx, Map<RID, Integer> model) {
    for (int k = 0; k < KEYS; k++) {
      Set<RID> want = new TreeSet<>(); for (var en : model.entrySet()) if (en.getValue() == k) want.add(en.getKey());
      // UNIQUE checks at commit: mid-transaction a key may be held twice, and the index holds one entry per key; that state
      // must be refused at commit, so only the valid keys are compared (the after-commit check covers the rest, see #10265)
      if (KIND.equals("UNIQUE") && want.size() > 1) continue;
      if (idx != null) {
        Set<RID> got = new TreeSet<>(); IndexCursor cur = idx.get(new Object[] { k }); while (cur.hasNext()) got.add(cur.next().getIdentity());
        if (!got.equals(want)) return "index get(" + k + ") = " + got + ", the transaction's own state holds " + want;
      }
      Set<RID> sq = new TreeSet<>();
      try (var rs = db.query("sql", "SELECT FROM T WHERE k = ?", k)) { while (rs.hasNext()) sq.add(rs.next().getIdentity().get()); }
      if (!sq.equals(want)) return "SELECT FROM T WHERE k = " + k + " = " + sq + ", the transaction's own state holds " + want;
    }
    return null;
  }
}
