// REMOVE WHEN: the UNIQUE index finding is filed or dropped (2026-10-18). ONE thread, the agent's operation mix (insert with a
// random key, update a key (1 in 5 to null), delete), and the UNIQUE index held against the records after EVERY commit; the
// first commit that breaks it is printed with its operations and each touched record's key before and after.
//   java UniqueTrace.java <dir> <seedFrom> <seedTo> [keys=16] [commits=800] [nullUpdates=1]
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import java.util.*;

public class UniqueTrace {
  static int KEYS; static boolean NULLS;
  public static void main(String[] a) throws Exception {
    long s0 = Long.parseLong(a[1]), s1 = Long.parseLong(a[2]);
    KEYS = a.length > 3 ? Integer.parseInt(a[3]) : 16; int commits = a.length > 4 ? Integer.parseInt(a[4]) : 800; NULLS = a.length <= 5 || !a[5].equals("0");
    int bad = 0;
    for (long seed = s0; seed <= s1; seed++) bad += run(a[0] + "/u" + seed, seed, commits);
    System.out.println("DONE seeds " + s0 + ".." + s1 + " keys " + KEYS + " nullUpdates " + NULLS + ": " + bad + " broken");
  }

  static int run(String path, long seed, int commits) throws Exception {
    DatabaseFactory f = new DatabaseFactory(path); if (f.exists()) f.open().drop(); Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE T").close();
    db.command("sql", "CREATE PROPERTY T.k INTEGER").close();
    db.command("sql", "CREATE INDEX ON T (k) UNIQUE").close();
    Index idx = db.getSchema().getIndexByName("T[k]");
    List<RID> live = new ArrayList<>(); Random r = new Random(seed); int failed = 0;
    for (int c = 0; c < commits; c++) {
      List<String> ops = new ArrayList<>(); List<RID> made = new ArrayList<>(), gone = new ArrayList<>();
      Map<RID, Object> before = new LinkedHashMap<>();
      try {
        db.begin();
        for (int op = 1 + r.nextInt(5); op > 0; op--) {
          int k = r.nextInt(7);
          if (k < 3) { MutableDocument d = db.newDocument("T"); int key = r.nextInt(KEYS); d.set("k", key); d.save(); made.add(d.getIdentity()); ops.add("insert " + d.getIdentity() + " k=" + key); }
          else {
            if (live.isEmpty()) continue; RID e = live.get(r.nextInt(live.size()));
            if (gone.contains(e)) continue;
            Object old = e.asDocument().get("k"); before.putIfAbsent(e, old);
            if (k < 5) { Object nk = NULLS && r.nextInt(5) == 0 ? null : (Object) r.nextInt(KEYS); MutableDocument d = e.asDocument().modify(); d.set("k", nk); d.save(); ops.add("update " + e + " k " + old + " -> " + nk); }
            else { gone.add(e); e.asDocument().delete(); ops.add("delete " + e + " (k was " + old + ")"); }
          }
        }
        db.commit();
        live.addAll(made); live.removeAll(gone);
      } catch (Exception e) { if (db.isTransactionActive()) db.rollback(); failed++; continue; }
      String broken = check(db, idx);
      if (broken != null) {
        System.out.println("RESULT seed " + seed + " BROKEN at commit " + c + " (" + failed + " commits failed before): " + broken);
        System.out.println("  the transaction: " + String.join("; ", ops));
        for (var en : before.entrySet()) System.out.println("  record " + en.getKey() + ": k before " + en.getValue() + ", after " + (gone.contains(en.getKey()) ? "(deleted)" : en.getKey().asDocument().get("k")));
        db.close(); return 1;
      }
    }
    System.out.println("RESULT seed " + seed + " ok (" + failed + " commits failed)");
    db.close(); return 0;
  }

  // null if the index matches the records: every non-null key maps to exactly the records holding it, and the entry count matches
  static String check(Database db, Index idx) {
    Map<Object, Set<RID>> want = new HashMap<>(); int nonNull = 0;
    for (var it = db.iterateType("T", true); it.hasNext(); ) { Document d = it.next().asDocument(); Object k = d.get("k"); if (k == null) continue; nonNull++; want.computeIfAbsent(k, x -> new TreeSet<>()).add(d.getIdentity()); }
    for (var en : want.entrySet()) if (en.getValue().size() > 1) return "key " + en.getKey() + " held by " + en.getValue();
    for (int i = 0; i < KEYS; i++) {
      Set<RID> got = new TreeSet<>(); IndexCursor cur = idx.get(new Object[] { i }); while (cur.hasNext()) got.add(cur.next().getIdentity());
      Set<RID> w = want.getOrDefault(i, Set.of());
      if (!got.equals(w)) return "index get(" + i + ") = " + got + ", records hold " + w;
    }
    long n = idx.countEntries();
    if (n != nonNull) return "countEntries " + n + ", records with a key " + nonNull;
    return null;
  }
}
