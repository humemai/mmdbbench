// REMOVE WHEN: the index-invariant findings are filed or dropped (or 2026-11-15).
// Follow-up to ../concurrency-index-20261018/IndexInvariant.java for kinds: fulltext, vector, list (NOTUNIQUE on LIST BY ITEM), composite.
// THREADS threads commit 1..5 random insert/update/delete ops per tx on a shared RID pool; failed commits retried. Then the index is held
// against the records, the DB is closed, reopened, and held again.
//   java IndexInvariant2.java <dir> <kind> <seedFrom> <seedTo> <threads> <commitsPerThread> <keys>
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;

public class IndexInvariant2 {
  static String kind; static int KEYS;
  static final String[] WORDS = { "alpha", "bravo", "charlie", "delta", "echo", "foxtrot" };

  public static void main(String[] a) throws Exception {
    kind = a[1]; long from = Long.parseLong(a[2]), to = Long.parseLong(a[3]); int th = Integer.parseInt(a[4]), commits = Integer.parseInt(a[5]); KEYS = Integer.parseInt(a[6]);
    int bad = 0;
    for (long s = from; s <= to; s++) {
      try { bad += run(a[0] + "/s" + s, s, th, commits); } catch (Throwable t) { System.out.println("RESULT seed " + s + ": CRASH WRONG " + t); t.printStackTrace(System.out); bad++; }
    }
    System.out.println("DONE " + kind + " " + th + "t seeds " + from + ".." + to + ": " + bad + " of " + (to - from + 1) + " WRONG");
  }

  static void fill(MutableDocument d, Random r) {
    switch (kind) {
      case "composite" -> { d.set("a", r.nextInt(KEYS)); d.set("b", r.nextInt(KEYS)); }
      case "list" -> { List<Integer> l = new ArrayList<>(); for (int i = r.nextInt(4); i > 0; i--) l.add(r.nextInt(KEYS)); d.set("l", l); }
      case "fulltext" -> { StringBuilder sb = new StringBuilder(); for (int i = 1 + r.nextInt(3); i > 0; i--) sb.append(WORDS[r.nextInt(WORDS.length)]).append(' '); d.set("txt", sb.toString().trim()); }
      default -> d.set("v", new float[] { r.nextFloat(), r.nextFloat(), r.nextFloat(), r.nextFloat() });
    }
  }

  static int run(String path, long seed, int THREADS, int COMMITS) throws Exception {
    DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE T").close();
    String in;
    switch (kind) {
      case "composite" -> { db.command("sql", "CREATE PROPERTY T.a INTEGER").close(); db.command("sql", "CREATE PROPERTY T.b INTEGER").close(); db.command("sql", "CREATE INDEX ON T (a, b) NOTUNIQUE").close(); in = "T[a,b]"; }
      case "list" -> { db.command("sql", "CREATE PROPERTY T.l LIST OF INTEGER").close(); db.command("sql", "CREATE INDEX ON T (l BY ITEM) NOTUNIQUE").close(); in = "T[l by item]"; }
      case "fulltext" -> { db.command("sql", "CREATE PROPERTY T.txt STRING").close(); db.command("sql", "CREATE INDEX ON T (txt) FULL_TEXT").close(); in = "T[txt]"; }
      default -> { db.command("sql", "CREATE PROPERTY T.v ARRAY_OF_FLOATS").close(); db.command("sql", "CREATE INDEX ON T (v) LSM_VECTOR METADATA {dimensions: 4, similarity: 'EUCLIDEAN'}").close(); in = "T[v]"; }
    }
    List<RID> committed = Collections.synchronizedList(new ArrayList<>());
    ExecutorService pool = Executors.newFixedThreadPool(THREADS); List<Future<?>> fs = new ArrayList<>();
    final Database fdb = db;
    for (int t = 0; t < THREADS; t++) {
      Random r = new Random(seed * 7 + t);
      fs.add(pool.submit(() -> {
        for (int c = 0; c < COMMITS; c++) {
          for (int attempt = 0; attempt < 30; attempt++) {
            List<RID> made = new ArrayList<>(), gone = new ArrayList<>();
            try {
              fdb.begin();
              for (int op = 1 + r.nextInt(5); op > 0; op--) {
                int k = r.nextInt(7);
                if (k < 3) { MutableDocument d = fdb.newDocument("T"); fill(d, r); d.save(); made.add(d.getIdentity()); }
                else {
                  RID e; synchronized (committed) { e = committed.isEmpty() ? null : committed.get(r.nextInt(committed.size())); }
                  if (e == null || gone.contains(e)) continue;
                  if (k < 5) { MutableDocument d = e.asDocument().modify(); fill(d, r); d.save(); }
                  else { gone.add(e); e.asDocument().delete(); }
                }
              }
              fdb.commit();
              synchronized (committed) { committed.addAll(made); committed.removeAll(gone); }
              break;
            } catch (Exception e) { if (fdb.isTransactionActive()) fdb.rollback(); }
          }
        }
        return null;
      }));
    }
    for (Future<?> x : fs) x.get(10, TimeUnit.MINUTES);
    pool.shutdown();

    List<String> w1 = verify(db, in, seed, "live");
    db.close();
    db = f.open();
    List<String> w2 = verify(db, in, seed, "reopen");
    long n = db.countType("T", true);
    System.out.println("RESULT seed " + seed + ": records " + n + ((w1.isEmpty() && w2.isEmpty()) ? " ok" : " WRONG"));
    for (String w : w1.subList(0, Math.min(w1.size(), 6))) System.out.println("  " + w);
    for (String w : w2.subList(0, Math.min(w2.size(), 6))) System.out.println("  " + w);
    db.drop();
    return (w1.isEmpty() && w2.isEmpty()) ? 0 : 1;
  }

  static Set<RID> ids(IndexCursor c) { Set<RID> s = new HashSet<>(); while (c.hasNext()) s.add(c.next().getIdentity()); return s; }
  static Set<RID> q(Database db, String sql, Object... p) { Set<RID> s = new HashSet<>(); try (ResultSet rs = db.query("sql", sql, p)) { while (rs.hasNext()) s.add(rs.next().getIdentity().get()); } return s; }

  static List<String> verify(Database db, String in, long seed, String ph) {
    String P = "[" + ph + "] ";
    Map<RID, Document> recs = new HashMap<>();
    for (var it = db.iterateType("T", true); it.hasNext(); ) { Document d = it.next().asDocument(); recs.put(d.getIdentity(), d); }
    List<String> wrong = new ArrayList<>();
    Index idx = db.getSchema().getType("T").getAllIndexes(true).iterator().next();
    long entries = idx.countEntries(); if (seed == 1 && ph.equals("live")) System.out.println("IDX " + idx.getName() + " " + idx.getClass().getSimpleName() + " all=" + db.getSchema().getType("T").getAllIndexes(true).size());
    switch (kind) {
      case "composite" -> {
        if (entries != recs.size()) wrong.add(P + "countEntries " + entries + " but " + recs.size() + " records");
        for (int i = 0; i < KEYS; i++) for (int j = 0; j < KEYS; j++) {
          Set<RID> want = new HashSet<>();
          for (var en : recs.entrySet()) if (Integer.valueOf(i).equals(en.getValue().get("a")) && Integer.valueOf(j).equals(en.getValue().get("b"))) want.add(en.getKey());
          Set<RID> got = ids(idx.get(new Object[] { i, j }));
          if (!got.equals(want)) wrong.add(P + "index.get(" + i + "," + j + ") returns " + got + " but records imply " + want);
          Set<RID> sq = q(db, "SELECT FROM T WHERE a = ? AND b = ?", i, j);
          if (!sq.equals(want)) wrong.add(P + "SELECT WHERE a=" + i + " AND b=" + j + " returns " + sq + " but records imply " + want);
          long cnt = 0; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE a = ? AND b = ?", i, j)) { Object o = rs.next().getProperty("c"); cnt = ((Number) o).longValue(); }
          if (cnt != want.size()) wrong.add(P + "count(*) WHERE a=" + i + " AND b=" + j + " = " + cnt + " but records imply " + want.size());
        }
      }
      case "list" -> {
        for (int i = 0; i < KEYS; i++) {
          Set<RID> want = new HashSet<>();
          for (var en : recs.entrySet()) { Object o = en.getValue().get("l"); if (o instanceof Collection<?> c) for (Object x : c) if (x instanceof Number n && n.intValue() == i) want.add(en.getKey()); }
          Set<RID> got = ids(idx.get(new Object[] { i }));
          if (!got.equals(want)) wrong.add(P + "index.get(" + i + ") returns " + got + " but records imply " + want);
          Set<RID> sq = q(db, "SELECT FROM T WHERE l CONTAINS ?", i);
          if (!sq.equals(want)) wrong.add(P + "SELECT WHERE l CONTAINS " + i + " returns " + sq + " but records imply " + want);
          long cnt = 0; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE l CONTAINS ?", i)) { Object o = rs.next().getProperty("c"); cnt = ((Number) o).longValue(); }
          if (cnt != want.size()) wrong.add(P + "count(*) WHERE l CONTAINS " + i + " = " + cnt + " but records imply " + want.size());
        }
      }
      case "fulltext" -> {
        for (String w : WORDS) {
          Set<RID> want = new HashSet<>();
          for (var en : recs.entrySet()) if (Arrays.asList(en.getValue().getString("txt").split(" ")).contains(w)) want.add(en.getKey());
          Set<RID> got = q(db, "SELECT FROM T WHERE SEARCH_INDEX(?, ?) = true", in, w);
          if (!got.equals(want)) wrong.add(P + "SEARCH_INDEX '" + w + "' returns " + got + " but records with the word are " + want);
          Set<RID> g2 = ids(idx.get(new Object[] { w }));
          if (!g2.equals(want)) wrong.add(P + "index.get('" + w + "') returns " + g2 + " but records with the word are " + want);
        }
        for (var en : recs.entrySet()) for (String w : en.getValue().getString("txt").split(" "))
          if (!ids(idx.get(new Object[] { w })).contains(en.getKey())) wrong.add(P + "record " + en.getKey() + " word '" + w + "' not found by index.get");
      }
      default -> {
        if (entries != recs.size()) wrong.add(P + "countEntries " + entries + " but " + recs.size() + " records");
        int bad = 0;
        for (var en : recs.entrySet()) {
          Object o = en.getValue().get("v"); float[] v = (float[]) (o instanceof float[] ? o : toF(o));
          try (ResultSet rs = db.query("sql", "SELECT FROM (SELECT expand(vectorNeighbors(?, ?, 3)))", in, v)) {
            RID first = rs.hasNext() ? rs.next().getIdentity().orElse(null) : null;
            if (!en.getKey().equals(first) && bad++ < 4) wrong.add(P + "kNN of own vector of " + en.getKey() + " returns first " + first);
          } catch (Exception e) { wrong.add(P + "kNN throws " + e); break; }
        }
        Random r = new Random(seed);
        for (int qn = 0; qn < 5; qn++) {
          float[] p = { r.nextFloat(), r.nextFloat(), r.nextFloat(), r.nextFloat() };
          try (ResultSet rs = db.query("sql", "SELECT FROM (SELECT expand(vectorNeighbors(?, ?, ?)))", in, p, recs.size() + 20)) {
            while (rs.hasNext()) { RID id = rs.next().getIdentity().orElse(null); if (id == null || !recs.containsKey(id)) wrong.add(P + "kNN query " + qn + " returns " + id + ", not a record (deleted)"); }
          } catch (Exception e) { wrong.add(P + "kNN throws " + e); }
        }
      }
    }
    return wrong;
  }
  static float[] toF(Object o) { if (o instanceof float[] f) return f; List<?> l = (List<?>) o; float[] f = new float[l.size()]; for (int i = 0; i < f.length; i++) f[i] = ((Number) l.get(i)).floatValue(); return f; }
}
