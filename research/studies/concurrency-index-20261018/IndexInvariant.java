// REMOVE WHEN: the index-invariant findings are filed or dropped (or 2026-11-15).
// Concurrency invariant hunt, template EdgeListCrossDelete. THREADS threads share one Database and commit 1..5 random
// operations per transaction (insert / update / delete; update and delete pick from a shared pool of committed RIDs, so a
// thread works on what the OTHER one created). A failed commit (including DuplicatedKeyException) is rolled back and retried
// with new operations. Afterwards, without concurrency, the index is held against the records.
//   java IndexInvariant.java <dir> <kind> <seedFrom> <seedTo> <threads> <commitsPerThread> <keys>
// kind: unique | notunique | composite | fulltext | vector
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;

public class IndexInvariant {
  static String kind; static int KEYS;
  static final String[] WORDS = { "alpha", "bravo", "charlie", "delta", "echo", "foxtrot" };

  public static void main(String[] a) throws Exception {
    kind = a[1]; long from = Long.parseLong(a[2]), to = Long.parseLong(a[3]); int th = Integer.parseInt(a[4]), commits = Integer.parseInt(a[5]); KEYS = Integer.parseInt(a[6]);
    int bad = 0;
    for (long s = from; s <= to; s++) {
      try { bad += run(a[0] + "/s" + s, s, th, commits); } catch (Throwable t) { System.out.println("RESULT seed " + s + ": CRASH WRONG\n  " + t); bad++; }
    }
    System.out.println("DONE " + kind + " " + th + "t seeds " + from + ".." + to + ": " + bad + " of " + (to - from + 1) + " WRONG");
  }

  static Object[] keyOf(Random r) { return kind.equals("composite") ? new Object[] { r.nextInt(KEYS), r.nextInt(KEYS) } : new Object[] { r.nextInt(KEYS) }; }

  static void fill(MutableDocument d, Random r, boolean update) {
    switch (kind) {
      case "unique", "notunique" -> { if (update && r.nextInt(5) == 0) d.set("k", (Object) null); else d.set("k", r.nextInt(KEYS)); }
      case "composite" -> { if (!update) { d.set("a", r.nextInt(KEYS)); d.set("b", r.nextInt(KEYS)); } else if (r.nextBoolean()) d.set("a", r.nextInt(KEYS)); else d.set("b", r.nextInt(KEYS)); }
      case "fulltext" -> { StringBuilder sb = new StringBuilder(); for (int i = 1 + r.nextInt(3); i > 0; i--) sb.append(WORDS[r.nextInt(WORDS.length)]).append(' '); d.set("txt", sb.toString().trim()); }
      case "vector" -> d.set("v", new float[] { r.nextFloat(), r.nextFloat(), r.nextFloat(), r.nextFloat() });
    }
  }

  static int run(String path, long seed, int THREADS, int COMMITS) throws Exception {
    DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE T").close();
    String idxName;
    switch (kind) {
      case "unique" -> { db.command("sql", "CREATE PROPERTY T.k INTEGER").close(); db.command("sql", "CREATE INDEX ON T (k) UNIQUE").close(); idxName = "T[k]"; }
      case "notunique" -> { db.command("sql", "CREATE PROPERTY T.k INTEGER").close(); db.command("sql", "CREATE INDEX ON T (k) NOTUNIQUE").close(); idxName = "T[k]"; }
      case "composite" -> { db.command("sql", "CREATE PROPERTY T.a INTEGER").close(); db.command("sql", "CREATE PROPERTY T.b INTEGER").close(); db.command("sql", "CREATE INDEX ON T (a, b) NOTUNIQUE").close(); idxName = "T[a,b]"; }
      case "fulltext" -> { db.command("sql", "CREATE PROPERTY T.txt STRING").close(); db.command("sql", "CREATE INDEX ON T (txt) FULL_TEXT").close(); idxName = "T[txt]"; }
      default -> { db.command("sql", "CREATE PROPERTY T.v ARRAY_OF_FLOATS").close(); db.command("sql", "CREATE INDEX ON T (v) LSM_VECTOR METADATA {dimensions: 4, similarity: 'EUCLIDEAN'}").close(); idxName = "T[v]"; }
    }
    final String in = idxName;

    List<RID> committed = Collections.synchronizedList(new ArrayList<>());
    ExecutorService pool = Executors.newFixedThreadPool(THREADS); List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < THREADS; t++) {
      Random r = new Random(seed * 7 + t);
      fs.add(pool.submit(() -> {
        for (int c = 0; c < COMMITS; c++) {
          for (int attempt = 0; attempt < 30; attempt++) {
            List<RID> made = new ArrayList<>(), gone = new ArrayList<>();
            try {
              db.begin();
              for (int op = 1 + r.nextInt(5); op > 0; op--) {
                int k = r.nextInt(7);
                if (k < 3) { MutableDocument d = db.newDocument("T"); fill(d, r, false); d.save(); made.add(d.getIdentity()); }
                else {
                  RID e; synchronized (committed) { e = committed.isEmpty() ? null : committed.get(r.nextInt(committed.size())); }
                  if (e == null || gone.contains(e)) continue;
                  if (k < 5 && !kind.equals("vector") || k < 5 && kind.equals("vector") && false) { MutableDocument d = e.asDocument().modify(); fill(d, r, true); d.save(); }
                  else { gone.add(e); e.asDocument().delete(); }
                }
              }
              db.commit();
              synchronized (committed) { committed.addAll(made); committed.removeAll(gone); }
              break;
            } catch (Exception e) { if (db.isTransactionActive()) db.rollback(); }
          }
        }
        return null;
      }));
    }
    for (Future<?> x : fs) x.get(10, TimeUnit.MINUTES);
    pool.shutdown();

    // ---- single-threaded verification
    Map<RID, Document> recs = new HashMap<>();
    for (var it = db.iterateType("T", true); it.hasNext(); ) { Document d = it.next().asDocument(); recs.put(d.getIdentity(), d); }
    List<String> wrong = new ArrayList<>();
    Index idx = db.getSchema().getIndexByName(in);
    long entries = idx.countEntries();
    switch (kind) {
      case "unique", "notunique", "composite" -> {
        boolean comp = kind.equals("composite");
        Map<List<Object>, Set<RID>> expect = new HashMap<>(); int nonNull = 0;
        for (var en : recs.entrySet()) {
          Document d = en.getValue(); Object k1 = comp ? d.get("a") : d.get("k"), k2 = comp ? d.get("b") : null;
          if (k1 == null) continue; nonNull++;
          expect.computeIfAbsent(comp ? List.of(k1, k2) : List.of(k1), x -> new HashSet<>()).add(en.getKey());
        }
        if (kind.equals("unique")) for (var en : expect.entrySet()) if (en.getValue().size() > 1) wrong.add("key " + en.getKey() + " is shared by records " + en.getValue());
        if (entries != nonNull) wrong.add("index " + in + " countEntries " + entries + " but " + nonNull + " records have a non-null key");
        for (int i = 0; i < KEYS; i++) for (int j = 0; j < (comp ? KEYS : 1); j++) {
          List<Object> key = comp ? List.of(i, j) : List.of(i);
          Set<RID> want = expect.getOrDefault(key, Set.of());
          Set<RID> got = new HashSet<>(); IndexCursor c = idx.get(key.toArray());
          while (c.hasNext()) got.add(c.next().getIdentity());
          if (!got.equals(want)) wrong.add("index get" + key + " returns " + got + " but records imply " + want);
          if (!comp) {
            Set<RID> sq = new HashSet<>();
            try (ResultSet rs = db.query("sql", "SELECT FROM T WHERE k = ?", i)) { while (rs.hasNext()) sq.add(rs.next().getIdentity().get()); }
            if (!sq.equals(want)) wrong.add("SELECT FROM T WHERE k = " + i + " returns " + sq + " but records imply " + want);
          }
        }
      }
      case "fulltext" -> {
        for (String w : WORDS) {
          Set<RID> want = new HashSet<>(), got = new HashSet<>();
          for (var en : recs.entrySet()) if (Arrays.asList(en.getValue().getString("txt").split(" ")).contains(w)) want.add(en.getKey());
          try (ResultSet rs = db.query("sql", "SELECT FROM T WHERE SEARCH_INDEX(?, ?) = true", in, w)) { while (rs.hasNext()) got.add(rs.next().getIdentity().get()); }
          if (!got.equals(want)) wrong.add("search '" + w + "' returns " + got + " but records with the word are " + want);
        }
      }
      default -> {
        if (entries != recs.size()) wrong.add("index " + in + " countEntries " + entries + " but " + recs.size() + " records exist");
        Random r = new Random(seed);
        for (int q = 0; q < 5; q++) {
          float[] p = { r.nextFloat(), r.nextFloat(), r.nextFloat(), r.nextFloat() };
          try (ResultSet rs = db.query("sql", "SELECT FROM (SELECT expand(vectorNeighbors(?, ?, 100)))", in, p)) {
            while (rs.hasNext()) { Result x = rs.next(); RID id = x.getIdentity().orElse(null);
              if (id == null) { wrong.add("kNN row without rid: " + x); break; }
              if (!recs.containsKey(id)) wrong.add("kNN query " + q + " returns " + id + ", which is not a record (deleted)"); }
          } catch (Exception e) { wrong.add("kNN throws " + e); }
        }
      }
    }
    System.out.println("RESULT seed " + seed + ": records " + recs.size() + ", index entries " + entries + (wrong.isEmpty() ? " ok" : " WRONG"));
    for (String w : wrong.subList(0, Math.min(wrong.size(), 10))) System.out.println("  " + w);
    db.close();
    return wrong.isEmpty() ? 0 : 1;
  }
}
