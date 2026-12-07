// Targeted check 1 of the 66e6cadca0 sweep: #9790 (grouped vector.neighbors / vector.sparseNeighbors top up past stale candidates),
// with #9633 (BINARY grouped rerank) in the same code. Between 6d7e4400a3 and 66e6cadca0.
// REMOVE WHEN: the 2026-10-13 regression sweep (66e6cadca0 against 6d7e4400a3) is handed back.
//
// Usage: java GroupedNeighborsChurn <dbDir> [seconds per phase, default 30]
// Phases: dense (LSM_VECTOR, euclidean, dim 16), sparse (LSM_SPARSE_VECTOR), both with groupBy 'cat' (k=5 groups x groupSize=3).
// Each phase: (1) QUIET: no writer; every answer must be 15 rows, 5 groups, 3 per group, no duplicates, no row from a null group; dense answers
// are also scored against brute force (exact set of groups). (2) CHURN: one writer deletes the nearest records of a hot query and random
// ones and inserts replacements in 60-record commits while two readers ask grouped probes; a probe is SHORT when it returns fewer than
// 15 rows (the live corpus always has 40 groups of about 500, so a short answer is a stale-candidate loss). Output lines start with RESULT.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class GroupedNeighborsChurn {
  static Database db;
  static final int DIM = 16, CATS = 40, N = 20000, K = 5, GS = 3, SDIMS = 300, TOK = 6;

  static float[] rnd(Random r) {
    final float[] v = new float[DIM];
    for (int i = 0; i < DIM; i++)
      v[i] = r.nextFloat();
    return v;
  }

  static double dist(float[] a, float[] b) {
    double s = 0;
    for (int i = 0; i < a.length; i++) {
      final double d = a[i] - b[i];
      s += d * d;
    }
    return s;
  }

  static final class Rec {
    final RID rid; final float[] v; final int cat;
    Rec(RID rid, float[] v, int cat) { this.rid = rid; this.v = v; this.cat = cat; }
  }

  // returns {rows, groups, maxPerGroup, dup, nullGroupRows, exception(0/1), exactGroupsVsTruth(-1 if not scored)}
  static int[] check(String sql, Object[] args, Map<RID, Integer> catOf, Set<Integer> truthGroups) {
    int rows = 0, dup = 0, nul = 0, exc = 0;
    final Map<Integer, Integer> per = new HashMap<>();
    final Set<RID> seen = new HashSet<>();
    try (ResultSet rs = db.query("sql", sql, args)) {
      while (rs.hasNext()) {
        final Result row = rs.next();
        rows++;
        final Object o = row.getProperty("@rid") != null ? row.getProperty("@rid") : row.getProperty("rid");
        final RID rid = o instanceof Identifiable i ? i.getIdentity() : row.getIdentity().orElse(null);
        if (rid == null || !seen.add(rid))
          dup++;
        final Integer c = catOf == null || rid == null ? null : catOf.get(rid);
        if (catOf != null && c == null)
          nul++;
        else if (c != null)
          per.merge(c, 1, Integer::sum);
      }
    } catch (Exception e) {
      exc = 1;
      if (!e.toString().contains("Concurrent"))
        System.out.println("RESULT threw " + e);
    }
    int max = 0;
    for (int v : per.values())
      max = Math.max(max, v);
    return new int[] { rows, per.size(), max, dup, nul, exc, truthGroups == null ? -1 : (per.keySet().equals(truthGroups) ? 1 : 0) };
  }

  public static void main(String[] args) throws Exception {
    final int secs = args.length > 1 ? Integer.parseInt(args[1]) : 30;
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java "
        + System.getProperty("java.version") + " seconds/phase " + secs);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    dense(secs);
    sparse(secs);
    db.close();
    System.exit(0);
  }

  // ---------------------------------------------------------------- dense
  static void dense(int secs) throws Exception {
    db.command("sql", "CREATE VERTEX TYPE V BUCKETS 2");
    db.command("sql", "CREATE PROPERTY V.id INTEGER");
    db.command("sql", "CREATE PROPERTY V.emb ARRAY_OF_FLOATS");
    db.command("sql", "CREATE PROPERTY V.cat INTEGER");
    final Random r = new Random(41);
    final List<Rec> live = Collections.synchronizedList(new ArrayList<>());
    final Map<RID, Integer> catOf = new ConcurrentHashMap<>();
    db.begin();
    for (int i = 0; i < N; i++) {
      final float[] v = rnd(r);
      final MutableVertex mv = db.newVertex("V").set("id", i, "emb", v, "cat", i % CATS).save();
      live.add(new Rec(mv.getIdentity(), v, i % CATS));
      catOf.put(mv.getIdentity(), i % CATS);
      if ((i + 1) % 5000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.command("sql", "CREATE INDEX ON V (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\" }");
    final String q = "SELECT expand(vectorNeighbors('V[emb]', ?, " + K + ", { efSearch: 200, groupBy: 'cat', groupSize: " + GS + " }))";
    // QUIET
    final Random qr = new Random(7);
    int probes = 0, full = 0, short_ = 0, exc = 0, dups = 0, nuls = 0, over = 0, exactGroups = 0;
    for (int i = 0; i < 300; i++) {
      final float[] v = rnd(qr);
      final List<Rec> snap;
      synchronized (live) { snap = new ArrayList<>(live); }
      final Map<Integer, Double> best = new HashMap<>();
      for (Rec x : snap)
        best.merge(x.cat, dist(v, x.v), Math::min);
      final List<Map.Entry<Integer, Double>> es = new ArrayList<>(best.entrySet());
      es.sort(Map.Entry.comparingByValue());
      final Set<Integer> truth = new HashSet<>();
      for (int j = 0; j < K; j++)
        truth.add(es.get(j).getKey());
      final int[] a = check(q, new Object[] { v }, catOf, truth);
      probes++;
      if (a[0] == K * GS) full++; else short_++;
      exc += a[5]; dups += a[3]; nuls += a[4]; if (a[2] > GS) over++;
      if (a[6] == 1) exactGroups++;
    }
    System.out.println("RESULT dense-quiet probes " + probes + " full " + full + " short " + short_ + " exceptions " + exc + " duplicates " + dups
        + " null-group-rows " + nuls + " over-group-size " + over + " exact-group-set " + (exactGroups >= probes * 0.9 ? ">=90%" : "<90%"));
    // CHURN
    final AtomicBoolean stop = new AtomicBoolean();
    final Map<String, Integer> shortShapes = new ConcurrentHashMap<>();
    final AtomicInteger commits = new AtomicInteger(), nextId = new AtomicInteger(N);
    final AtomicInteger[] cnt = new AtomicInteger[8];
    for (int i = 0; i < cnt.length; i++) cnt[i] = new AtomicInteger();
    final Thread writer = new Thread(() -> {
      final Random wr = new Random(99);
      final List<float[]> hot = new ArrayList<>();
      for (int i = 0; i < 8; i++) hot.add(rnd(wr));
      while (!stop.get()) {
        try {
          final float[] h = hot.get(wr.nextInt(hot.size()));
          final List<Rec> snap;
          synchronized (live) { snap = new ArrayList<>(live); }
          snap.sort(Comparator.comparingDouble(x -> dist(h, x.v)));
          final int nearest = Integer.getInteger("hotdel", 30);
          final List<Rec> victims = new ArrayList<>(snap.subList(0, nearest));
          for (int i = 0; i < 60 - nearest; i++) victims.add(snap.get(wr.nextInt(snap.size())));
          db.begin();
          final List<Rec> removed = new ArrayList<>(), added = new ArrayList<>();
          final Set<RID> done = new HashSet<>();
          for (Rec x : victims) {
            if (!done.add(x.rid)) continue;
            db.lookupByRID(x.rid, true).asVertex().delete();
            removed.add(x);
          }
          for (int i = 0; i < removed.size(); i++) {
            final float[] v = wr.nextInt(3) == 0 ? rnd(wr) : jitter(h, wr);
            final int c = wr.nextInt(CATS);
            final MutableVertex mv = db.newVertex("V").set("id", nextId.getAndIncrement(), "emb", v, "cat", c).save();
            added.add(new Rec(mv.getIdentity(), v, c));
          }
          db.commit();
          live.removeAll(removed);
          live.addAll(added);
          for (Rec x : added) catOf.put(x.rid, x.cat);
          commits.incrementAndGet();
        } catch (Exception e) {
          try { db.rollback(); } catch (Exception ignored) {}
        }
      }
    });
    final List<Thread> readers = new ArrayList<>();
    for (int t = 0; t < 2; t++) {
      final int tt = t;
      final Thread th = new Thread(() -> {
        final Random rr = new Random(1000 + tt);
        final List<float[]> hot = new ArrayList<>();
        final Random wr = new Random(99);
        for (int i = 0; i < 8; i++) hot.add(rnd(wr));
        while (!stop.get()) {
          final float[] v = rr.nextInt(4) == 0 ? rnd(rr) : jitter(hot.get(rr.nextInt(8)), rr);
          if (rr.nextInt(4) == 0) { // control: the same probe without groupBy, k = 15 (K * GS)
            final int[] b = check("SELECT expand(vectorNeighbors('V[emb]', ?, " + (K * GS) + ", { efSearch: 200 }))", new Object[] { v }, null, null);
            cnt[5].incrementAndGet();
            if (b[0] < K * GS && b[5] == 0) cnt[6].incrementAndGet();
            continue;
          }
          final int[] a = check(q, new Object[] { v }, catOf, null);
          cnt[0].incrementAndGet();
          if (a[0] == K * GS) cnt[1].incrementAndGet(); else if (a[5] == 0) {
            cnt[2].incrementAndGet();
            shortShapes.merge("rows " + a[0] + " groups " + a[1] + " max-per-group " + a[2] + " rows-without-known-group " + a[4], 1, Integer::sum);
          }
          cnt[3].addAndGet(a[5]); cnt[4].addAndGet(a[3]);
        }
      });
      readers.add(th);
    }
    writer.start(); readers.forEach(Thread::start);
    Thread.sleep(secs * 1000L);
    stop.set(true); writer.join(); for (Thread t : readers) t.join();
    System.out.println("RESULT dense-churn probes " + cnt[0].get() + " full " + cnt[1].get() + " short " + cnt[2].get() + " exceptions " + cnt[3].get()
        + " duplicates " + cnt[4].get() + " writer-commits " + commits.get() + " short-rate-ppm " + (cnt[0].get() == 0 ? -1 : (long) cnt[2].get() * 1_000_000L / cnt[0].get())
        + " | ungrouped-control probes " + cnt[5].get() + " short " + cnt[6].get());
    System.out.println("RESULT dense-churn short shapes " + new TreeMap<>(shortShapes));
    // after churn, quiet again
    int full2 = 0, short2 = 0;
    for (int i = 0; i < 200; i++) {
      final int[] a = check(q, new Object[] { rnd(qr) }, null, null);
      if (a[0] == K * GS) full2++; else short2++;
    }
    System.out.println("RESULT dense-after-churn probes 200 full " + full2 + " short " + short2);
  }

  static float[] jitter(float[] h, Random r) {
    final float[] v = h.clone();
    for (int i = 0; i < v.length; i++) v[i] += (r.nextFloat() - 0.5f) * 0.05f;
    return v;
  }

  // ---------------------------------------------------------------- sparse
  static void sparse(int secs) throws Exception {
    db.command("sql", "CREATE DOCUMENT TYPE D BUCKETS 2");
    db.command("sql", "CREATE PROPERTY D.id LONG");
    db.command("sql", "CREATE PROPERTY D.cat INTEGER");
    db.command("sql", "CREATE PROPERTY D.tokens ARRAY_OF_INTEGERS");
    db.command("sql", "CREATE PROPERTY D.weights ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON D (tokens, weights) LSM_SPARSE_VECTOR METADATA { \"dimensions\": " + SDIMS + " }");
    final Random r = new Random(43);
    final List<RID> live = Collections.synchronizedList(new ArrayList<>());
    final int SN = 12000;
    db.begin();
    for (int i = 0; i < SN; i++) {
      final MutableDocument d = newDoc(r, i, i % CATS);
      d.save();
      live.add(d.getIdentity());
      if ((i + 1) % 4000 == 0) { db.commit(); db.begin(); }
    }
    db.commit();
    // hot dims 0..9 are in every query so the same few documents are the nearest
    final String q = "SELECT expand(`vector.sparseNeighbors`('D[tokens,weights]', ?, ?, " + K + ", { groupBy: 'cat', groupSize: " + GS + " }))";
    int probes = 0, full = 0, short_ = 0, exc = 0;
    final Random qr = new Random(8);
    for (int i = 0; i < 300; i++) {
      final int[] t = qtokens(qr); final float[] w = qweights(t.length);
      final int[] a = check(q, new Object[] { t, w }, null, null);
      probes++; if (a[0] == K * GS) full++; else short_++; exc += a[5];
    }
    System.out.println("RESULT sparse-quiet probes " + probes + " full " + full + " short " + short_ + " exceptions " + exc);
    final AtomicBoolean stop = new AtomicBoolean();
    final AtomicInteger commits = new AtomicInteger(), nextId = new AtomicInteger(SN);
    final AtomicInteger[] cnt = new AtomicInteger[8];
    for (int i = 0; i < cnt.length; i++) cnt[i] = new AtomicInteger();
    final Thread writer = new Thread(() -> {
      final Random wr = new Random(77);
      while (!stop.get()) {
        try {
          db.begin();
          final List<RID> removed = new ArrayList<>(), added = new ArrayList<>();
          for (int i = 0; i < 60; i++) {
            final RID rid;
            synchronized (live) { rid = live.get(wr.nextInt(live.size())); }
            if (removed.contains(rid)) continue;
            db.lookupByRID(rid, true).delete();
            removed.add(rid);
          }
          for (int i = 0; i < removed.size(); i++) {
            final MutableDocument d = newDoc(wr, nextId.getAndIncrement(), wr.nextInt(CATS));
            d.save();
            added.add(d.getIdentity());
          }
          db.commit();
          live.removeAll(removed);
          live.addAll(added);
          commits.incrementAndGet();
        } catch (Exception e) {
          try { db.rollback(); } catch (Exception ignored) {}
        }
      }
    });
    final List<Thread> readers = new ArrayList<>();
    for (int t = 0; t < 2; t++) {
      final int tt = t;
      readers.add(new Thread(() -> {
        final Random rr = new Random(2000 + tt);
        while (!stop.get()) {
          final int[] tk = qtokens(rr); final float[] w = qweights(tk.length);
          final int[] a = check(q, new Object[] { tk, w }, null, null);
          cnt[0].incrementAndGet();
          if (a[0] == K * GS) cnt[1].incrementAndGet(); else if (a[5] == 0) cnt[2].incrementAndGet();
          cnt[3].addAndGet(a[5]); cnt[4].addAndGet(a[3]);
        }
      }));
    }
    writer.start(); readers.forEach(Thread::start);
    Thread.sleep(secs * 1000L);
    stop.set(true); writer.join(); for (Thread t : readers) t.join();
    System.out.println("RESULT sparse-churn probes " + cnt[0].get() + " full " + cnt[1].get() + " short " + cnt[2].get() + " exceptions " + cnt[3].get()
        + " duplicates " + cnt[4].get() + " writer-commits " + commits.get() + " short-rate-ppm " + (cnt[0].get() == 0 ? -1 : (long) cnt[2].get() * 1_000_000L / cnt[0].get()));
  }

  static MutableDocument newDoc(Random r, int id, int cat) {
    final int[] t = new int[TOK]; final float[] w = new float[TOK];
    final Set<Integer> used = new HashSet<>();
    for (int i = 0; i < TOK; i++) {
      int d;
      do { d = i < 2 ? r.nextInt(10) : r.nextInt(SDIMS); } while (!used.add(d));
      t[i] = d; w[i] = 0.2f + r.nextFloat();
    }
    final int[] ts = t.clone(); Arrays.sort(ts);
    final float[] ws = new float[TOK];
    for (int i = 0; i < TOK; i++) { int p = Arrays.binarySearch(ts, t[i]); ws[p] = w[i]; }
    return db.newDocument("D").set("id", (long) id, "cat", cat, "tokens", ts, "weights", ws);
  }

  static int[] qtokens(Random r) {
    final Set<Integer> s = new TreeSet<>();
    s.add(r.nextInt(10)); s.add(r.nextInt(10));
    while (s.size() < 5) s.add(r.nextInt(SDIMS));
    final int[] t = new int[s.size()]; int i = 0; for (int x : s) t[i++] = x;
    return t;
  }

  static float[] qweights(int n) {
    final float[] w = new float[n]; Arrays.fill(w, 1f); return w;
  }
}
