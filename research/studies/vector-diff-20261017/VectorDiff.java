// REMOVE WHEN: candidates filed or dropped. Differential check of LSM_VECTOR answers against exact brute force: filters, maxDistance, groupBy, rerank, fuse, updates, deletes, reinserts, reopen, compaction.
// usage: java -cp '/alib/*' VectorDiff.java DBPATH SIM DIM N SEED   (SIM = COSINE | EUCLIDEAN | DOT_PRODUCT)
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class VectorDiff {
  static final int CATS = 20;
  static DatabaseFactory factory; static Database db; static String PATH, SIM, META = ""; static int DIM, N, NQ = 30, nextId = 0, BUCKETS = 1; static boolean VERTEX = false; static Random rnd;
  static class Rec { int id, cat, num; float[] v; RID rid; boolean alive = true; }
  static List<Rec> all = new ArrayList<>(); static Map<RID, Rec> byRid = new HashMap<>();
  static float[][] qs; static int badLines = 0;

  // ---------------------------------------------------------------- vectors and exact distances
  static float[] gen() {
    float[] v = new float[DIM]; double n = 0;
    for (int i = 0; i < DIM; i++) { v[i] = (float) rnd.nextGaussian(); n += v[i] * v[i]; }
    if (!SIM.equals("EUCLIDEAN")) { n = Math.sqrt(n); for (int i = 0; i < DIM; i++) v[i] /= (float) n; }
    return v;
  }
  /** the engine's reported value: COSINE 1-cos, EUCLIDEAN squared L2, DOT_PRODUCT -(1+dot)/2; cosMode forces 1-cos (vector.rerank scores cosine) */
  static double dist(float[] a, float[] b, boolean cosMode) {
    double dot = 0, na = 0, nb = 0, l2 = 0;
    for (int i = 0; i < a.length; i++) { dot += (double) a[i] * b[i]; na += (double) a[i] * a[i]; nb += (double) b[i] * b[i]; double d = (double) a[i] - b[i]; l2 += d * d; }
    if (cosMode) return 1 - dot / Math.sqrt(na * nb);
    return switch (SIM) { case "COSINE" -> 1 - dot / Math.sqrt(na * nb); case "EUCLIDEAN" -> l2; default -> -(1 + dot) / 2; };
  }

  // ---------------------------------------------------------------- mutations, mirrored in the model
  static Rec ins(int id, float[] v) {
    Rec r = new Rec(); r.id = id; r.cat = id % CATS; r.num = id % 100; r.v = v;
    MutableDocument d = VERTEX ? db.newVertex("V") : db.newDocument("V"); d.set("id", r.id, "cat", r.cat, "num", r.num, "emb", v); d.save();
    r.rid = d.getIdentity(); all.add(r); byRid.put(r.rid, r); return r;
  }
  static void upd(Rec r, float[] v, Integer cat) {
    MutableDocument m = db.lookupByRID(r.rid, true).asDocument().modify();
    if (v != null) { m.set("emb", v); r.v = v; }
    if (cat != null) { m.set("cat", (int) cat); m.set("num", (int) cat * 5); r.cat = cat; r.num = cat * 5; }
    m.save();
  }
  static void del(Rec r) { db.lookupByRID(r.rid, true).delete(); r.alive = false; }
  static List<Rec> live() { List<Rec> l = new ArrayList<>(); for (Rec r : all) if (r.alive) l.add(r); return l; }
  static List<Rec> pick(int n) { List<Rec> l = live(); Collections.shuffle(l, rnd); return new ArrayList<>(l.subList(0, Math.min(n, l.size()))); }
  static void batched(List<Rec> rs, int size, Consumer<Rec> f) {
    for (int i = 0; i < rs.size(); i += size) { db.begin(); for (Rec r : rs.subList(i, Math.min(rs.size(), i + size))) f.accept(r); db.commit(); }
  }

  // ---------------------------------------------------------------- SQL access
  static class Row { RID rid; double d; Rec rec; }
  static List<Row> rows(String sql, Map<String, Object> p, boolean score) {
    List<Row> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", sql, p)) {
      while (rs.hasNext()) {
        Result r = rs.next(); Row w = new Row(); Object ro = r.getProperty("@rid");
        if (ro instanceof RID x) w.rid = x; else if (r.getIdentity().isPresent()) w.rid = r.getIdentity().get();
        Object dv = r.getProperty(score ? "score" : "distance"); w.d = dv == null ? Double.NaN : ((Number) dv).doubleValue(); if (score) w.d = 1 - w.d;
        w.rec = w.rid == null ? null : byRid.get(w.rid); out.add(w);
      }
    }
    return out;
  }
  static List<Row> nb(float[] q, int k, Map<String, Object> opts) {
    Map<String, Object> p = new HashMap<>(); p.put("q", q); p.put("k", k);
    if (opts == null) return rows("SELECT expand(`vector.neighbors`('V[emb]', :q, :k))", p, false);
    p.put("o", opts); return rows("SELECT expand(`vector.neighbors`('V[emb]', :q, :k, :o))", p, false);
  }

  // ---------------------------------------------------------------- checking
  static class Stat {
    String label; int q, shortN, dup, dead, filt, distOff, unsorted, overMax, threw, unknown, extra, top1miss; long hits, expected; List<String> ex = new ArrayList<>(); String err;
    Stat(String l) { label = l; }
    void ex(String s) { if (ex.size() < 3) ex.add(s); }
    boolean bad() { return shortN + dup + dead + filt + distOff + unsorted + overMax + threw + unknown + extra > 0; }
  }
  static void check(Stat st, List<Row> got, float[] q, Predicate<Rec> pred, int k, Double maxD, boolean cosMode, int qi) {
    List<Rec> truth = new ArrayList<>(); Map<Rec, Double> td = new HashMap<>();
    for (Rec r : all) if (r.alive && pred.test(r)) { double d = dist(q, r.v, cosMode); if (maxD == null || d <= maxD) { td.put(r, d); truth.add(r); } }
    truth.sort(Comparator.comparingDouble(td::get));
    int expected = Math.min(k, truth.size());
    double kth = expected == 0 ? Double.NEGATIVE_INFINITY : td.get(truth.get(expected - 1));
    double tol = 1e-4 * (1 + Math.abs(kth));
    st.q++; st.expected += expected; Set<RID> seen = new HashSet<>(); double prev = Double.NEGATIVE_INFINITY; int hits = 0;
    for (Row w : got) {
      if (w.rec == null) { st.unknown++; st.ex("q" + qi + " unknown rid " + w.rid); continue; }
      Rec rec = w.rec;
      if (!seen.add(w.rid)) { st.dup++; st.ex("q" + qi + " dup id " + rec.id); }
      if (!rec.alive) { st.dead++; st.ex("q" + qi + " deleted id " + rec.id + " returned, d=" + w.d); }
      else if (!pred.test(rec)) { st.filt++; st.ex("q" + qi + " id " + rec.id + " cat " + rec.cat + " num " + rec.num + " fails predicate"); }
      double tdv = dist(q, rec.v, cosMode);
      if (rec.alive && Math.abs(w.d - tdv) > 1e-4 * (1 + Math.abs(tdv))) { st.distOff++; st.ex("q" + qi + " id " + rec.id + " reported " + w.d + " true " + tdv); }
      if (w.d < prev - 1e-6) st.unsorted++; prev = Math.max(prev, w.d);
      if (maxD != null && w.d > maxD + 1e-6) { st.overMax++; st.ex("q" + qi + " id " + rec.id + " d " + w.d + " > maxD " + maxD); }
      if (rec.alive && pred.test(rec) && tdv <= kth + tol) hits++;
    }
    st.hits += hits;
    if (got.size() < expected) { st.shortN++; st.ex("q" + qi + " got " + got.size() + " expected " + expected); }
    if (got.size() > k) { st.extra++; st.ex("q" + qi + " got " + got.size() + " > k " + k); }
    if (expected > 0 && !got.isEmpty() && got.get(0).rec != null && got.get(0).rec.alive && dist(q, got.get(0).rec.v, cosMode) > td.get(truth.get(0)) + 1e-4 * (1 + Math.abs(td.get(truth.get(0))))) st.top1miss++;
  }
  static void report(String phase, Stat s) {
    boolean bad = s.bad() && !s.label.startsWith("INFO");
    if (bad) badLines++;
    // top1miss on approximate search is expected at small rates; only structural counters mark BAD, top1miss is shown
    System.out.printf("RESULT %-22s %-34s %s q=%d recall=%.3f short=%d dup=%d dead=%d filterFail=%d distOff=%d unsorted=%d overMax=%d extra=%d unknown=%d threw=%d top1miss=%d%s%n",
        phase, s.label, bad ? "BAD" : "ok ", s.q, s.expected == 0 ? 1.0 : (double) s.hits / s.expected, s.shortN, s.dup, s.dead, s.filt, s.distOff, s.unsorted, s.overMax, s.extra, s.unknown, s.threw, s.top1miss,
        (s.ex.isEmpty() && s.err == null ? "" : "  e.g. " + s.ex + (s.err == null ? "" : " threw: " + s.err)));
  }
  interface Body { void run(int qi, Stat st) throws Exception; }
  static void run(String phase, String label, int nq, Body b) {
    Stat st = new Stat(label);
    for (int qi = 0; qi < nq; qi++) { try { b.run(qi, st); } catch (Exception e) { st.threw++; String m = String.valueOf(e.getMessage()).replace("\n", " "); if (st.err == null) st.err = e.getClass().getSimpleName() + " " + m.substring(0, Math.min(160, m.length())); } }
    report(phase, st);
  }
  static List<RID> ridsOf(Predicate<Rec> p, boolean aliveOnly) { List<RID> l = new ArrayList<>(); for (Rec r : all) if ((!aliveOnly || r.alive) && p.test(r)) l.add(r.rid); return l; }

  // ---------------------------------------------------------------- one battery of checks over the current state
  static void battery(String phase) {
    final List<Rec> live = live(); final int liveN = live.size();
    run(phase, "plain k=10", NQ, (qi, st) -> check(st, nb(qs[qi], 10, null), qs[qi], r -> true, 10, null, false, qi));
    run(phase, "plain k=100", NQ, (qi, st) -> check(st, nb(qs[qi], 100, null), qs[qi], r -> true, 100, null, false, qi));
    run(phase, "k=live+500 (all live expected)", 3, (qi, st) -> check(st, nb(qs[qi], liveN + 500, null), qs[qi], r -> true, liveN + 500, null, false, qi));
    run(phase, "maxDistance=rank15 k=50", NQ, (qi, st) -> {
      double[] d = live.stream().mapToDouble(r -> dist(qs[qi], r.v, false)).sorted().toArray(); double md = (d[14] + d[15]) / 2;
      check(st, nb(qs[qi], 50, Map.of("maxDistance", md)), qs[qi], r -> true, 50, md, false, qi); });
    run(phase, "maxDistance below nearest", NQ, (qi, st) -> {
      double[] d = live.stream().mapToDouble(r -> dist(qs[qi], r.v, false)).sorted().toArray(); double md = d[0] - 1e-3;
      check(st, nb(qs[qi], 50, Map.of("maxDistance", md)), qs[qi], r -> true, 50, md, false, qi); });
    run(phase, "filter RID list cat=c k=10", NQ, (qi, st) -> { int c = qi % CATS;
      check(st, nb(qs[qi], 10, Map.of("filter", ridsOf(r -> r.cat == c, true))), qs[qi], r -> r.cat == c, 10, null, false, qi); });
    run(phase, "filter subquery cat=c k=10", NQ, (qi, st) -> { int c = qi % CATS;
      Map<String, Object> p = new HashMap<>(); p.put("q", qs[qi]); p.put("c", c);
      check(st, rows("SELECT expand(`vector.neighbors`('V[emb]', :q, 10, { filter: (SELECT @rid FROM V WHERE cat = :c).@rid }))", p, false), qs[qi], r -> r.cat == c, 10, null, false, qi); });
    run(phase, "filter cat=c AND num<10 k=10", NQ, (qi, st) -> { int c = qi % CATS; Predicate<Rec> pr = r -> r.cat == c && r.num < 10;
      check(st, nb(qs[qi], 10, Map.of("filter", ridsOf(pr, true))), qs[qi], pr, 10, null, false, qi); });
    run(phase, "filter 3 random live k=10", NQ, (qi, st) -> { Set<RID> s = new HashSet<>(); for (int i = 0; i < 3; i++) s.add(live.get(rnd.nextInt(liveN)).rid);
      check(st, nb(qs[qi], 10, Map.of("filter", new ArrayList<>(s))), qs[qi], r -> s.contains(r.rid), 10, null, false, qi); });
    run(phase, "filter live+deleted RIDs k=10", NQ, (qi, st) -> { int c = qi % CATS; List<RID> l = ridsOf(r -> r.cat == c, true).stream().limit(30).collect(Collectors.toList());
      Set<RID> liveSet = new HashSet<>(l); int dead = 0; for (Rec r : all) if (!r.alive && byRid.get(r.rid) == r && dead++ < 30) l.add(r.rid);
      check(st, nb(qs[qi], 10, Map.of("filter", l)), qs[qi], r -> liveSet.contains(r.rid), 10, null, false, qi); });
    run(phase, "filter + maxDistance cat=c", NQ, (qi, st) -> { int c = qi % CATS;
      double[] d = live.stream().filter(r -> r.cat == c).mapToDouble(r -> dist(qs[qi], r.v, false)).sorted().toArray(); if (d.length < 5) return; if (d.length < 7) return; double md = (d[4] + d[5]) / 2;
      check(st, nb(qs[qi], 50, Map.of("filter", ridsOf(r -> r.cat == c, true), "maxDistance", md)), qs[qi], r -> r.cat == c, 50, md, false, qi); });
    run(phase, "rerank (SELECT cat=c) k=10 cos", NQ, (qi, st) -> { int c = qi % CATS; Map<String, Object> p = new HashMap<>(); p.put("q", qs[qi]); p.put("c", c);
      check(st, rows("SELECT expand(`vector.rerank`((SELECT FROM V WHERE cat = :c), :q, 'emb', 10))", p, true), qs[qi], r -> r.cat == c, 10, null, true, qi); });
    run(phase, "rerank(neighbors filter cat=c,50)", NQ, (qi, st) -> { int c = qi % CATS; Map<String, Object> p = new HashMap<>(); p.put("q", qs[qi]); p.put("f", ridsOf(r -> r.cat == c, true));
      check(st, rows("SELECT expand(`vector.rerank`(`vector.neighbors`('V[emb]', :q, 50, { filter: :f }), :q, 'emb', 10))", p, true), qs[qi], r -> r.cat == c, 10, null, true, qi); });
    run(phase, "groupBy cat size 2 k=5", NQ, (qi, st) -> { List<Row> g = nb(qs[qi], 5, Map.of("groupBy", "cat", "groupSize", 2));
      Map<Integer, Integer> per = new HashMap<>(); Set<RID> seen = new HashSet<>(); st.q++;
      for (Row w : g) { if (w.rec == null) { st.unknown++; continue; } if (!seen.add(w.rid)) st.dup++; if (!w.rec.alive) { st.dead++; st.ex("dead id " + w.rec.id); } else if (per.merge(w.rec.cat, 1, Integer::sum) > 2) { st.extra++; st.ex("group " + w.rec.cat + " has > 2"); }
        if (w.rec.alive && Math.abs(w.d - dist(qs[qi], w.rec.v, false)) > 1e-4 * (1 + Math.abs(w.d))) st.distOff++; }
      if (per.size() > 5) { st.extra++; st.ex("groups " + per.size() + " > 5"); } if (g.size() < Math.min(10, 5 * 2) && per.size() < 5) { st.shortN++; st.ex("groups " + per.size() + " rows " + g.size()); } });
    run(phase, "fuse RRF of two neighbors (struct)", 10, (qi, st) -> { Map<String, Object> p = new HashMap<>(); p.put("a", qs[qi]); p.put("b", qs[(qi + 1) % NQ]);
      List<Row> A = nb(qs[qi], 20, null), B = nb(qs[(qi + 1) % NQ], 20, null); Set<RID> u = new HashSet<>(); for (Row w : A) u.add(w.rid); for (Row w : B) u.add(w.rid);
      List<Row> f = rows("SELECT expand(`vector.fuse`(`vector.neighbors`('V[emb]', :a, 20), `vector.neighbors`('V[emb]', :b, 20), { fusion: 'RRF' }))", p, false);
      st.q++; Set<RID> seen = new HashSet<>(); for (Row w : f) { if (w.rec == null) { st.unknown++; continue; } if (!seen.add(w.rid)) { st.dup++; st.ex("dup id " + w.rec.id); } if (!w.rec.alive) st.dead++; if (!u.contains(w.rid)) { st.extra++; st.ex("id " + w.rec.id + " not in either source list"); } } });
    run(phase, "query by id-string key k=10", NQ, (qi, st) -> { Rec r = live.get(rnd.nextInt(liveN)); Map<String, Object> p = new HashMap<>(); p.put("id", String.valueOf(r.id));
      check(st, rows("SELECT expand(`vector.neighbors`('V[emb]', :id, 10))", p, false), r.v, x -> true, 10, null, false, qi); });
    run(phase, "maxDistance == plain k=50 cut", NQ, (qi, st) -> { double[] d = live.stream().mapToDouble(r -> dist(qs[qi], r.v, false)).sorted().toArray(); double md = (d[14] + d[15]) / 2;
      Set<RID> m = new HashSet<>(), pl = new HashSet<>(); for (Row w : nb(qs[qi], 50, Map.of("maxDistance", md))) m.add(w.rid); for (Row w : nb(qs[qi], 50, null)) if (w.d <= (float) md) pl.add(w.rid);
      st.q++; if (!m.equals(pl)) { st.extra++; st.ex("q" + qi + " maxDistance rows " + m.size() + " vs plain-50 cut " + pl.size()); } });
    run(phase, "filter RID list == subquery", NQ, (qi, st) -> { int c = qi % CATS; Map<String, Object> p = new HashMap<>(); p.put("q", qs[qi]); p.put("c", c);
      Set<RID> a = new HashSet<>(), b = new HashSet<>(); for (Row w : nb(qs[qi], 10, Map.of("filter", ridsOf(r -> r.cat == c, true)))) a.add(w.rid);
      for (Row w : rows("SELECT expand(`vector.neighbors`('V[emb]', :q, 10, { filter: (SELECT @rid FROM V WHERE cat = :c).@rid }))", p, false)) b.add(w.rid);
      st.q++; if (!a.equals(b)) { st.extra++; st.ex("q" + qi + " list " + a.size() + " vs subquery " + b.size()); } });
    run(phase, "filter num<50 + groupBy cat size 2", NQ, (qi, st) -> { Predicate<Rec> pr = r -> r.num < 50; List<Row> g = nb(qs[qi], 5, Map.of("filter", ridsOf(pr, true), "groupBy", "cat", "groupSize", 2));
      Map<Integer, Integer> per = new HashMap<>(); Set<RID> seen = new HashSet<>(); st.q++;
      for (Row w : g) { if (w.rec == null) { st.unknown++; continue; } if (!seen.add(w.rid)) st.dup++; if (!w.rec.alive) st.dead++; else if (!pr.test(w.rec)) { st.filt++; st.ex("id " + w.rec.id + " num " + w.rec.num); } else if (per.merge(w.rec.cat, 1, Integer::sum) > 2) st.extra++; }
      if (per.size() > 5) st.extra++; });
    int reused = 0; for (Rec r : all) if (!r.alive && byRid.get(r.rid) != r) reused++;
    System.out.println("RESULT " + phase + " live=" + liveN + " all=" + all.size() + " deletedRidsReusedByLiveRecords=" + reused);
  }

  // ---------------------------------------------------------------- driver
  static Map<String, List<List<RID>>> snaps = new HashMap<>();
  static void snap(String key, int k) { List<List<RID>> l = new ArrayList<>(); for (int qi = 0; qi < NQ; qi++) l.add(nb(qs[qi], k, null).stream().map(w -> w.rid).collect(Collectors.toList())); snaps.put(key, l); }
  static void cmpSnap(String phase, String a, String b, int k) { int lists = 0, sets = 0; for (int i = 0; i < NQ; i++) { List<RID> x = snaps.get(a).get(i), y = snaps.get(b).get(i); if (!x.equals(y)) lists++; if (!new HashSet<>(x).equals(new HashSet<>(y))) sets++; }
    System.out.println("RESULT " + phase + " stability " + a + " vs " + b + " k=" + k + ": differing ordered lists " + lists + "/" + NQ + ", differing sets " + sets + "/" + NQ); }
  static void reopen() { db.close(); db = factory.open(); }
  static String idxName() { return db.getSchema().getType("V").getPolymorphicIndexByProperties("emb").getName(); }

  public static void main(String[] a) throws Exception {
    PATH = a[0]; SIM = a[1]; DIM = Integer.parseInt(a[2]); N = Integer.parseInt(a[3]); rnd = new Random(Long.parseLong(a[4])); if (N == 0) { edge(); edgeEf(); edgePre(); return; } if (a.length > 5) BUCKETS = Integer.parseInt(a[5]); if (a.length > 6) META = a[6]; if (a.length > 7) VERTEX = a[7].equals("vertex");
    factory = new DatabaseFactory(PATH); if (factory.exists()) factory.open().drop(); db = factory.create();
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version") + " | " + SIM + " dim=" + DIM + " n=" + N + " seed=" + a[4] + " buckets=" + BUCKETS + " meta=" + META + " vertex=" + VERTEX);
    db.command("sql", "CREATE " + (VERTEX ? "VERTEX" : "DOCUMENT") + " TYPE V BUCKETS " + BUCKETS); db.command("sql", "CREATE PROPERTY V.id INTEGER"); db.command("sql", "CREATE PROPERTY V.cat INTEGER"); db.command("sql", "CREATE PROPERTY V.num INTEGER"); db.command("sql", "CREATE PROPERTY V.emb ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON V (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"" + SIM + "\"" + META + " }");
    qs = new float[NQ][]; for (int i = 0; i < NQ; i++) qs[i] = gen();
    for (int b = 0; b < N; b += 1000) { db.begin(); for (int i = b; i < Math.min(N, b + 1000); i++) ins(nextId++, gen()); db.commit(); }
    battery("1-load");
    for (int b = 0; b < 5; b++) { db.begin(); for (int i = 0; i < N / 20; i++) ins(nextId++, gen()); db.commit(); }
    battery("2-insert-batches");
    batched(all.subList(0, NQ).stream().collect(Collectors.toList()), 10, r -> upd(r, qs[r.id].clone(), null));
    battery("3-plant-at-queries");
    batched(pick(N / 20), 100, r -> upd(r, gen(), null));
    battery("4-update-vectors");
    batched(pick(N / 20), 100, r -> upd(r, null, rnd.nextInt(CATS)));
    battery("5-update-cat");
    List<Rec> dels = pick(N / 20); for (int i = 0; i < 10; i++) if (all.get(i).alive && !dels.contains(all.get(i))) dels.add(all.get(i));
    batched(dels, 100, Main_del);
    battery("6-delete");
    batched(dels.subList(0, dels.size() / 2).stream().collect(Collectors.toList()), 100, r -> ins(r.id, gen()));
    batched(IntStream.range(0, 10).boxed().map(i -> all.get(i)).collect(Collectors.toList()), 10, r -> ins(nextId++, qs[r.id].clone()));
    battery("7-reinsert-same-id+at-query");

    // set-based SQL delete, SQL literal updates addressed by RID, several updates of one record in one transaction, insert+update+delete of one record in one transaction
    List<Rec> victims = new ArrayList<>(); for (Rec r : all) if (r.alive && r.cat == 3 && r.num < 60) victims.add(r);
    db.begin(); try (ResultSet rs = db.command("sql", "DELETE FROM V WHERE cat = 3 AND num < 60")) { while (rs.hasNext()) rs.next(); } db.commit(); for (Rec r : victims) r.alive = false;
    db.begin(); for (Rec r : pick(200)) { float[] v = gen(); StringBuilder sb = new StringBuilder("["); for (int i = 0; i < DIM; i++) sb.append(i == 0 ? "" : ",").append(v[i]);
      db.command("sql", "UPDATE " + r.rid + " SET emb = " + sb + "]").close(); r.v = v; } db.commit();
    db.begin(); for (Rec r : pick(100)) { upd(r, gen(), null); upd(r, gen(), null); upd(r, gen(), null); } Rec tmp = ins(nextId++, gen()); upd(tmp, gen(), null); del(tmp); db.commit();
    battery("7b-sql-delete+sql-update+multi-update-tx");
    // async API: inserts, then updates, then deletes
    com.arcadedb.database.async.DatabaseAsyncExecutor as = db.async(); as.setParallelLevel(2); as.setCommitEvery(200); List<Rec> news = new ArrayList<>(); List<MutableDocument> docs = new ArrayList<>();
    for (int i = 0; i < N / 10; i++) { Rec r = new Rec(); r.id = nextId++; r.cat = r.id % CATS; r.num = r.id % 100; r.v = gen(); MutableDocument d = VERTEX ? db.newVertex("V") : db.newDocument("V"); d.set("id", r.id, "cat", r.cat, "num", r.num, "emb", r.v);
      as.createRecord(d, rec -> { }); news.add(r); docs.add(d); }
    as.waitCompletion(); for (int i = 0; i < news.size(); i++) { news.get(i).rid = docs.get(i).getIdentity(); all.add(news.get(i)); byRid.put(news.get(i).rid, news.get(i)); }
    battery("7c-async-insert");
    for (int i = 0; i < news.size() / 2; i++) { Rec r = news.get(i); r.v = gen(); MutableDocument m = docs.get(i).modify(); m.set("emb", r.v); as.updateRecord(m, null); }
    as.waitCompletion(); battery("7d-async-update");
    for (int i = news.size() / 2; i < news.size() * 3 / 4; i++) { as.deleteRecord(docs.get(i), null); news.get(i).alive = false; }
    as.waitCompletion(); battery("7e-async-delete");
    // in a transaction: delete, update, insert, query inside, then roll back
    int sz = all.size(); List<float[]> sv = new ArrayList<>(); List<boolean[]> sa = new ArrayList<>(); List<int[]> sc = new ArrayList<>(); for (Rec r : all) { sv.add(r.v); sa.add(new boolean[] {r.alive}); sc.add(new int[] {r.cat, r.num}); }
    db.begin(); for (Rec r : pick(N / 30)) del(r); for (Rec r : pick(N / 30)) upd(r, gen(), null); for (Rec r : pick(N / 30)) upd(r, null, rnd.nextInt(CATS));
    List<Rec> txIns = new ArrayList<>(); for (int i = 0; i < 5; i++) txIns.add(ins(nextId++, qs[i].clone()));
    battery("8-in-tx-uncommitted");
    db.rollback();
    for (int i = all.size() - 1; i >= sz; i--) { byRid.remove(all.get(i).rid); all.remove(i); }
    for (int i = 0; i < sz; i++) { Rec r = all.get(i); r.v = sv.get(i); r.alive = sa.get(i)[0]; r.cat = sc.get(i)[0]; r.num = sc.get(i)[1]; }
    battery("9-after-rollback");
    snap("pre-reopen-1", 10); snap("pre-reopen-2", 10); cmpSnap("control", "pre-reopen-1", "pre-reopen-2", 10); snap("pre-reopen-100", 100);
    reopen(); snap("post-reopen-1", 10); cmpSnap("10-reopen", "pre-reopen-1", "post-reopen-1", 10); snap("post-reopen-100", 100); cmpSnap("10-reopen", "pre-reopen-100", "post-reopen-100", 100); battery("10-reopen");
    snap("pre-compact", 10);
    try (ResultSet rs = db.command("sql", "COMPACT INDEX `" + idxName() + "`")) { System.out.println("RESULT COMPACT INDEX -> " + (rs.hasNext() ? rs.next().toJSON() : "no row")); }
    snap("post-compact", 10); cmpSnap("11-compact (INFO, graph changes)", "pre-compact", "post-compact", 10);
    battery("11-compact-index");
    batched(pick(N / 30), 100, r -> upd(r, gen(), null)); batched(pick(N / 30), 100, Main_del);
    battery("12-mutate-after-compact");
    snap("pre-reopen2", 10); reopen(); snap("post-reopen2", 10); cmpSnap("13-reopen-2", "pre-reopen2", "post-reopen2", 10); battery("13-reopen-2");
    try (ResultSet rs = db.command("sql", "REBUILD INDEX `" + idxName() + "`")) { System.out.println("RESULT REBUILD INDEX -> " + (rs.hasNext() ? rs.next().toJSON() : "no row")); }
    battery("14-rebuild");
    db.close();
    System.out.println("RESULT total BAD lines (structural): " + badLines);
    edge(); edgeEf(); edgePre();
  }
  static final Consumer<Rec> Main_del = VectorDiff::del;

  // ---------------------------------------------------------------- edge cases, one fresh database
  static Database e;
  static String vstr(float[] v) { return Arrays.toString(v); }
  static List<String> eq(String sql, Map<String, Object> p) {
    List<String> l = new ArrayList<>();
    try (ResultSet rs = p == null ? e.query("sql", sql) : e.query("sql", sql, p)) { while (rs.hasNext()) { Result r = rs.next(); Object id = r.getProperty("id"); Object d = r.hasProperty("distance") ? r.getProperty("distance") : null; l.add(id + (d instanceof Number n && (Double.isNaN(n.doubleValue()) || Double.isInfinite(n.doubleValue())) ? "(d=" + d + ")" : "")); } }
    catch (Exception x) { String m = String.valueOf(x.getMessage()).replace("\n", " "); l.add("EXC " + x.getClass().getSimpleName() + " " + m.substring(0, Math.min(110, m.length()))); }
    return l;
  }
  static void ec(String name, Object got, Object expected) { boolean ok = expected == null || String.valueOf(got).equals(String.valueOf(expected)); if (!ok) badLines++; System.out.println("EDGE " + (ok ? "ok " : "BAD") + " " + name + " | got=" + got + (expected == null ? " (INFO)" : " | expected=" + expected)); }
  static List<String> sorted(List<String> l) { List<String> c = new ArrayList<>(l); Collections.sort(c); return c; }
  static void ex(String sql) {
    boolean dml = sql.startsWith("INSERT") || sql.startsWith("UPDATE") || sql.startsWith("DELETE");
    if (dml) e.begin();
    try (ResultSet rs = e.command("sql", sql)) { if (dml) e.commit(); } catch (RuntimeException x) { if (dml && e.isTransactionActive()) e.rollback(); throw x; }
  }
  static String tryEx(String sql) { try { ex(sql); return "accepted"; } catch (Exception x) { String m = String.valueOf(x.getMessage()).replace("\n", " "); return "EXC " + x.getClass().getSimpleName() + " " + m.substring(0, Math.min(100, m.length())); } }
  static String NB(String q, String k, String opts) { return "SELECT expand(`vector.neighbors`('W[emb]', " + q + ", " + k + (opts == null ? "" : ", " + opts) + "))"; }

  /** efSearch variants: k results asked, enough records exist */
  static void edgeEf() {
    DatabaseFactory f3 = new DatabaseFactory(PATH + "-ef"); if (f3.exists()) f3.open().drop(); e = f3.create(); Random rr = new Random(9);
    e.command("sql", "CREATE DOCUMENT TYPE W").close(); e.command("sql", "CREATE PROPERTY W.id INTEGER").close(); e.command("sql", "CREATE PROPERTY W.emb ARRAY_OF_FLOATS").close();
    e.command("sql", "CREATE INDEX ON W (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"" + SIM + "\" }").close();
    float[][] vs = new float[400][]; e.begin(); for (int i = 0; i < 400; i++) { float[] v = new float[DIM]; double n = 0; for (int j = 0; j < DIM; j++) { v[j] = (float) rr.nextGaussian(); n += v[j] * v[j]; } if (!SIM.equals("EUCLIDEAN")) for (int j = 0; j < DIM; j++) v[j] /= (float) Math.sqrt(n);
      vs[i] = v; MutableDocument d = e.newDocument("W"); d.set("id", i, "emb", v); d.save(); } e.commit();
    String[][] cases = {{"k=10 default", ""}, {"efSearch=1 positional", ", 1"}, {"efSearch=3 positional", ", 3"}, {"efSearch=10 positional", ", 10"}, {"efSearch=0 positional", ", 0"}, {"efSearch=-5 positional", ", -5"},
      {"efSearch=3 map", ", { efSearch: 3 }"}, {"efSearch=1 map", ", { efSearch: 1 }"}, {"efSearch=100000 map", ", { efSearch: 100000 }"}, {"efSearch=3 + maxDistance=1e9", ", { efSearch: 3, maxDistance: 1e9 }"}};
    for (String[] c : cases) { int shortQ = 0, badQ = 0, minSize = 99; String err = null;
      for (int qi = 0; qi < 10; qi++) { Map<String, Object> p = new HashMap<>(); p.put("q", vs[qi * 7]);
        try (ResultSet rs = e.query("sql", "SELECT expand(`vector.neighbors`('W[emb]', :q, 10" + c[1] + "))", p)) { int n = 0; Set<Object> ids = new HashSet<>(); while (rs.hasNext()) { n++; ids.add(rs.next().getProperty("id")); } if (n < 10) shortQ++; if (ids.size() != n) badQ++; minSize = Math.min(minSize, n); }
        catch (Exception x) { err = x.getClass().getSimpleName() + " " + String.valueOf(x.getMessage()).replace("\n", " "); } }
      boolean bad = shortQ > 0 || badQ > 0 || err != null; if (bad) badLines++;
      System.out.println("EDGE " + (bad ? "BAD" : "ok ") + " 400 records, k=10, " + c[0] + " | queries returning fewer than 10: " + shortQ + "/10, with duplicates: " + badQ + ", min rows " + minSize + (err == null ? "" : " threw " + err.substring(0, Math.min(120, err.length())))); }

    // vector.fuse numeric oracle: RRF over two neighbors lists, LINEAR and DBSF over two rerank lists (rerank rows carry a cosine score)
    String nbA = "`vector.neighbors`('W[emb]', :a, 20)", nbB = "`vector.neighbors`('W[emb]', :b, 20)";
    String rrA = "`vector.rerank`(`vector.neighbors`('W[emb]', :a, 50), :a, 'emb', 20)", rrB = "`vector.rerank`(`vector.neighbors`('W[emb]', :b, 50), :b, 'emb', 20)";
    Object[][] fuseCases = {{"RRF", nbA, nbB, 60L, new double[] {1, 1}, -1}, {"RRF", nbA, nbB, 10L, new double[] {2, 1}, 15}, {"RRF", nbA, nbB, 1000L, new double[] {1, 3}, 5},
      {"LINEAR", rrA, rrB, 60L, new double[] {1, 1}, -1}, {"LINEAR", rrA, rrB, 60L, new double[] {3, 1}, 8}, {"DBSF", rrA, rrB, 60L, new double[] {1, 1}, -1}, {"DBSF", rrA, rrB, 60L, new double[] {1, 2}, 10}};
    for (Object[] fc : fuseCases) { String strat = (String) fc[0]; long kk = (Long) fc[3]; double[] w = (double[]) fc[4]; int lim = (Integer) fc[5]; int sizeBad = 0, scoreOff = 0, unsorted = 0, dup = 0, wrongSel = 0, threw = 0; String err = null;
      for (int qi = 0; qi < 10; qi++) { Map<String, Object> p = new HashMap<>(); p.put("a", vs[qi * 7]); p.put("b", vs[qi * 7 + 3]);
        try { List<List<Object[]>> srcs = new ArrayList<>(); for (String sub : new String[] {(String) fc[1], (String) fc[2]}) { List<Object[]> l = new ArrayList<>(); try (ResultSet rs = e.query("sql", "SELECT expand(" + sub + ")", p)) { while (rs.hasNext()) { Result r = rs.next(); Object sc = r.getProperty("score"); l.add(new Object[] {r.getProperty("@rid"), sc == null ? Double.NaN : ((Number) sc).doubleValue()}); } } srcs.add(l); }
          Map<Object, Double> o = new HashMap<>();
          for (int sIdx = 0; sIdx < 2; sIdx++) { List<Object[]> l = srcs.get(sIdx); double mn = Double.POSITIVE_INFINITY, mx = Double.NEGATIVE_INFINITY, sum = 0; for (Object[] x : l) { double v = (Double) x[1]; mn = Math.min(mn, v); mx = Math.max(mx, v); sum += v; }
            double mean = sum / l.size(), sq = 0; for (Object[] x : l) sq += ((Double) x[1] - mean) * ((Double) x[1] - mean); double sd = Math.sqrt(sq / l.size());
            for (int i = 0; i < l.size(); i++) { double v = (Double) l.get(i)[1], c;
              if (strat.equals("RRF")) c = w[sIdx] / (kk + i + 1); else if (strat.equals("LINEAR")) c = w[sIdx] * (mx - mn == 0 ? 1 : (v - mn) / (mx - mn));
              else { double lo = mean - 3 * sd, hi = mean + 3 * sd; c = w[sIdx] * (hi - lo == 0 ? 1 : (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)); }
              o.merge(l.get(i)[0], c, Double::sum); } }
          String opts = "{ fusion: '" + strat + "', k: " + kk + ", weights: [" + w[0] + ", " + w[1] + "]" + (lim > 0 ? ", limit: " + lim : "") + " }";
          List<Object[]> fused = new ArrayList<>(); try (ResultSet rs = e.query("sql", "SELECT expand(`vector.fuse`(" + fc[1] + ", " + fc[2] + ", " + opts + "))", p)) { while (rs.hasNext()) { Result r = rs.next(); fused.add(new Object[] {r.getProperty("@rid"), ((Number) r.getProperty("score")).doubleValue()}); } }
          int want = lim > 0 ? Math.min(lim, o.size()) : o.size(); if (fused.size() != want) sizeBad++;
          List<Double> sortedO = new ArrayList<>(o.values()); sortedO.sort(Comparator.reverseOrder()); double kth = want == 0 ? 0 : sortedO.get(want - 1); Set<Object> seen = new HashSet<>(); double prev = Double.POSITIVE_INFINITY;
          for (Object[] x : fused) { if (!seen.add(x[0])) dup++; Double ov = o.get(x[0]); if (ov == null || Math.abs(ov - (Double) x[1]) > 2e-5) scoreOff++; if (ov != null && ov < kth - 2e-5) wrongSel++; if ((Double) x[1] > prev + 1e-6) unsorted++; prev = (Double) x[1]; }
        } catch (Exception x) { threw++; err = x.getClass().getSimpleName() + " " + String.valueOf(x.getMessage()).replace("\n", " "); } }
      boolean bad = sizeBad + scoreOff + unsorted + dup + wrongSel + threw > 0; if (bad) badLines++;
      System.out.println("EDGE " + (bad ? "BAD" : "ok ") + " vector.fuse " + strat + " k=" + kk + " weights=" + Arrays.toString(w) + " limit=" + lim + " vs oracle | 10 queries: wrong size " + sizeBad + ", score off " + scoreOff + ", unsorted " + unsorted + ", duplicate " + dup + ", outside top-limit " + wrongSel + ", threw " + threw + (err == null ? "" : " " + err.substring(0, Math.min(140, err.length())))); }
    e.close();
  }

  /** records with a wrong-dimension array, a null and an empty array already stored when the vector index is created */
  static void edgePre() {
    DatabaseFactory f4 = new DatabaseFactory(PATH + "-pre"); if (f4.exists()) f4.open().drop(); e = f4.create(); Random rr = new Random(11); Set<Integer> wrong = new HashSet<>();
    ex("CREATE DOCUMENT TYPE W"); ex("CREATE PROPERTY W.id INTEGER"); ex("CREATE PROPERTY W.emb ARRAY_OF_FLOATS");
    Function<Integer, float[]> mk = n -> { float[] v = new float[n]; double s2 = 0; for (int j = 0; j < n; j++) { v[j] = (float) rr.nextGaussian(); s2 += v[j] * v[j]; } if (!SIM.equals("EUCLIDEAN")) for (int j = 0; j < n; j++) v[j] /= (float) Math.sqrt(s2); return v; };
    e.begin(); for (int i = 0; i < 300; i++) { MutableDocument d = e.newDocument("W"); d.set("id", i);
      if (i >= 100 && i <= 104) { d.set("emb", mk.apply(DIM + 2)); wrong.add(i); } else if (i >= 200 && i <= 204) { wrong.add(i); } else if (i >= 250 && i <= 252) { d.set("emb", new float[0]); wrong.add(i); } else d.set("emb", mk.apply(DIM)); d.save(); } e.commit();
    String created = tryEx("CREATE INDEX ON W (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"" + SIM + "\" }");
    System.out.println("EDGE ok  CREATE INDEX over 300 records, 13 of them wrong-dimension, null or empty (INFO) | " + created);
    if (created.startsWith("accepted")) {
      for (int phase = 0; phase < 3; phase++) {
        if (phase == 1) { e.begin(); for (int i = 1000; i < 1050; i++) { MutableDocument d = e.newDocument("W"); d.set("id", i, "emb", mk.apply(DIM)); d.save(); } e.commit(); }
        if (phase == 2) { ex("REBUILD INDEX *"); }
        int wrongRet = 0, threw = 0; String err = null; Set<String> all = new HashSet<>();
        for (int qi = 0; qi < 5; qi++) { Map<String, Object> p = new HashMap<>(); p.put("q", mk.apply(DIM)); List<String> got = eq(NB(":q", "1000", null), p);
          if (!got.isEmpty() && got.get(0).startsWith("EXC")) { threw++; err = got.get(0); continue; } for (String g : got) { if (wrong.contains(Integer.parseInt(g.replaceAll("\\(.*", "")))) wrongRet++; all.add(g.replaceAll("\\(.*", "")); } if (qi == 0) all.clear(); if (qi == 0) all.addAll(got); }
        int validExpected = 287 + (phase >= 1 ? 50 : 0); boolean bad = wrongRet > 0 || threw > 0 || all.size() != validExpected; if (bad) badLines++;
        System.out.println("EDGE " + (bad ? "BAD" : "ok ") + " after " + new String[] {"CREATE INDEX", "50 more valid inserts", "REBUILD INDEX"}[phase] + ": k=1000 returns " + all.size() + " distinct rows (valid records " + validExpected + "), wrong-dimension/null/empty records returned " + wrongRet + ", queries that threw " + threw + (err == null ? "" : " " + err.substring(0, Math.min(140, err.length())))); }
    }
    e.close();
  }
  static void edge() {
    DatabaseFactory f2 = new DatabaseFactory(PATH + "-edge"); if (f2.exists()) f2.open().drop(); e = f2.create(); Random r = new Random(7);
    Function<Integer, float[]> vec = i -> { Random x = new Random(1000 + i); float[] v = new float[DIM]; double n = 0; for (int j = 0; j < DIM; j++) { v[j] = (float) x.nextGaussian(); n += v[j] * v[j]; } if (!SIM.equals("EUCLIDEAN")) for (int j = 0; j < DIM; j++) v[j] /= (float) Math.sqrt(n); return v; };
    ex("CREATE DOCUMENT TYPE W"); ex("CREATE PROPERTY W.id INTEGER"); ex("CREATE PROPERTY W.emb ARRAY_OF_FLOATS");
    ex("CREATE INDEX ON W (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"" + SIM + "\" }");
    String q1 = vstr(vec.apply(1));
    ec("empty indexed type, k=5", eq(NB(q1, "5", null), null), "[]");
    for (int i = 1; i <= 5; i++) ex("INSERT INTO W SET id = " + i + ", emb = " + vstr(vec.apply(i)));
    ec("5 records, k=10 returns all 5", sorted(eq(NB(q1, "10", null), null)), "[1, 2, 3, 4, 5]");
    ec("k=0", eq(NB(q1, "0", null), null), "[]");
    ec("k=-1", eq(NB(q1, "-1", null), null), null);
    ec("k=2147483647 returns all 5", sorted(eq(NB(q1, "2147483647", null), null)), "[1, 2, 3, 4, 5]");
    ec("k as string '3' ", eq(NB(q1, "'3'", null), null).size(), 3);
    ex("UPDATE W SET emb = null WHERE id = 1"); ec("after UPDATE emb = null on id 1", sorted(eq(NB(q1, "10", null), null)), "[2, 3, 4, 5]");
    ex("UPDATE W REMOVE emb WHERE id = 2"); ec("after UPDATE REMOVE emb on id 2", sorted(eq(NB(q1, "10", null), null)), "[3, 4, 5]");
    ex("DELETE FROM W WHERE id = 3"); ec("after DELETE id 3", sorted(eq(NB(q1, "10", null), null)), "[4, 5]");
    ex("UPDATE W SET emb = " + vstr(vec.apply(1)) + " WHERE id = 1"); ec("after UPDATE id 1 back to a vector", sorted(eq(NB(q1, "10", null), null)), "[1, 4, 5]");
    String pad = "[" + String.join(",", Collections.nCopies(DIM + 1, "0.1")) + "]", shortv = "[" + String.join(",", Collections.nCopies(DIM - 1, "0.1")) + "]";
    ec("INSERT wrong dimension DIM+1", tryEx("INSERT INTO W SET id = 70, emb = " + pad), null);
    ec("INSERT wrong dimension DIM-1", tryEx("INSERT INTO W SET id = 71, emb = " + shortv), null);
    ec("neighbors after wrong-dim inserts (INFO; 70/71 returned would be BAD)", sorted(eq(NB(q1, "20", null), null)), null);
    ec("UPDATE existing id 4 to wrong dimension", tryEx("UPDATE W SET emb = " + shortv + " WHERE id = 4"), null);
    ec("neighbors after wrong-dim update", sorted(eq(NB(q1, "20", null), null)), null);
    ec("query vector wrong dimension", eq(NB(pad, "5", null), null), null);
    ec("query vector with NaN", eq(NB("[" + String.join(",", Collections.nCopies(DIM, "0.5")).replaceFirst("0.5", "NaN") + "]", "5", null), null), null);
    ec("query vector all zero", eq(NB("[" + String.join(",", Collections.nCopies(DIM, "0.0")) + "]", "5", null), null), null);
    for (String nm : new String[] {"NaN", "Infinity"}) { float[] bad = vec.apply(1).clone(); bad[0] = nm.equals("NaN") ? Float.NaN : Float.POSITIVE_INFINITY; Map<String, Object> p = new HashMap<>(); p.put("q", bad);
      ec("query vector param with " + nm + " (INFO; rows with NaN distance would be BAD)", eq(NB(":q", "5", null), p), null); }
    { Map<String, Object> p = new HashMap<>(); p.put("id", "4"); ec("query by id-string '4' (INFO)", eq(NB(":id", "3", null), p), null); p.put("id", "999"); ec("query by id-string of a missing id (INFO)", eq(NB(":id", "3", null), p), null); }
    // filter argument forms; live ids are 1, 4, 5 here
    List<String> r45 = new ArrayList<>(); try (ResultSet qq = e.query("sql", "SELECT @rid AS r FROM W WHERE id IN [4,5] ORDER BY id")) { while (qq.hasNext()) r45.add(String.valueOf((Object) qq.next().getProperty("r"))); }
    String r4 = r45.get(0), r5 = r45.get(1);
    String[][] forms = {{"['" + r4 + "','" + r5 + "']", "[4, 5]"}, {"[" + r4 + "," + r5 + "]", "[4, 5]"}, {"(SELECT FROM W WHERE id IN [4,5])", "[4, 5]"}, {"(SELECT @rid FROM W WHERE id IN [4,5])", "[4, 5]"},
      {"(SELECT @rid FROM W WHERE id IN [4,5]).@rid", "[4, 5]"}, {"(SELECT list(@rid) AS l FROM W WHERE id IN [4,5]).l", "[4, 5]"}, {"[" + r4 + "]", "[4]"}, {"[]", "[]"},
      {"(SELECT @rid FROM W WHERE id = -1)", "[]"}, {"(SELECT FROM W WHERE id = -1)", "[]"}, {"(SELECT @rid FROM W WHERE id = -1).@rid", "[]"},
      {r4, null}, {"'" + r4 + "'", null}, {"(SELECT @rid, id FROM W WHERE id IN [4,5])", null}, {"null", null}, {"[null, " + r5 + "]", "[5]"}, {"{}", null}, {"5", null}};
    for (String[] fm : forms) ec("filter: " + fm[0].replace("'", ""), sorted(eq(NB(q1, "10", "{ filter: " + fm[0] + " }"), null)), fm[1]);
    { Map<String, Object> p = new HashMap<>(); p.put("q", vec.apply(1)); p.put("f", new HashSet<>(List.of(e.newRID(r4), e.newRID(r5)))); ec("filter param: Set<RID>", sorted(eq(NB(":q", "10", "{ filter: :f }"), p)), null);
      p.put("f", List.of(e.lookupByRID(e.newRID(r4), true), e.lookupByRID(e.newRID(r5), true))); ec("filter param: List<Document>", sorted(eq(NB(":q", "10", "{ filter: :f }"), p)), "[4, 5]");
      p.put("f", new String[] {r4, r5}); ec("filter param: String[]", sorted(eq(NB(":q", "10", "{ filter: :f }"), p)), null);
      p.put("f", new RID[] {e.newRID(r4), e.newRID(r5)}); ec("filter param: RID[]", sorted(eq(NB(":q", "10", "{ filter: :f }"), p)), null); }
    ec("filter with nonexistent RID #99:99 only", eq(NB(q1, "5", "{ filter: [#99:99] }"), null), null);
    ex("CREATE DOCUMENT TYPE W2"); ex("CREATE PROPERTY W2.id INTEGER"); ex("INSERT INTO W2 SET id = 900");
    ec("filter with a W2 RID + one W RID", eq(NB(q1, "5", "{ filter: [(SELECT @rid FROM W2 LIMIT 1).@rid[0], (SELECT @rid FROM W WHERE id = 5).@rid[0]] }"), null), "[5]");
    ec("maxDistance NaN", eq(NB(q1, "5", "{ maxDistance: 'NaN' }"), null), null);
    ec("maxDistance as string '1.5'", eq(NB(q1, "5", "{ maxDistance: '1.5' }"), null), null);
    ec("maxDistance -1000 (nothing within)", eq(NB(q1, "5", "{ maxDistance: -1000 }"), null), "[]");
    ec("unknown option name", eq(NB(q1, "5", "{ maxDist: 0.1 }"), null), null);
    for (int i = 0; i < 6; i++) ex("INSERT INTO W SET id = " + (200 + i) + ", emb = " + vstr(vec.apply(77)));
    List<String> same = eq(NB(vstr(vec.apply(77)), "3", null), null);
    ec("6 identical vectors, k=3 returns 3 distinct", same.stream().distinct().count() + "/" + same.size(), "3/3");
    ex("DELETE FROM W"); ec("after DELETE FROM W (all)", eq(NB(q1, "10", null), null), "[]");
    for (int i = 1; i <= 3; i++) ex("INSERT INTO W SET id = " + (500 + i) + ", emb = " + vstr(vec.apply(i)));
    ec("reinsert 3 after DELETE FROM W", sorted(eq(NB(q1, "10", null), null)), "[501, 502, 503]");
    ex("TRUNCATE TYPE W"); ec("after TRUNCATE TYPE W", eq(NB(q1, "10", null), null), "[]");
    for (int i = 1; i <= 3; i++) ex("INSERT INTO W SET id = " + (600 + i) + ", emb = " + vstr(vec.apply(i)));
    ec("reinsert 3 after TRUNCATE", sorted(eq(NB(q1, "10", null), null)), "[601, 602, 603]");
    ex("DROP INDEX `W[emb]`"); ec("neighbors after DROP INDEX (INFO)", eq(NB(q1, "3", null), null), null);
    e.close();
  }
}
