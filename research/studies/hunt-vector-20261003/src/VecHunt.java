import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import com.arcadedb.utility.Pair;
import java.util.*;

/**
 * Differential hunt on LSM_VECTOR: every answer is checked against a brute-force top-k over the true state, kept in Java.
 *
 * java VecHunt <dbDir> <sim> <dim> <n> <queries> [key=value ...]
 *   quant=NONE|INT8|BINARY  before=true (index created before the load)  buckets=N  ef=N  k=N  mut=true  sub=true
 */
public class VecHunt {
  static Database db;
  static String SIM, QUANT;
  static int DIM, K, EF, CATS = 20;
  static final Map<Integer, float[]> live = new HashMap<>(); // id -> vector, records that HAVE a vector
  static final Map<Integer, RID> idRid = new HashMap<>();    // id -> rid, every live record (with or without vector)
  static final Map<RID, Integer> ridId = new HashMap<>();
  static final Map<Integer, Integer> cat = new HashMap<>();
  static int nextId;
  static Random r;
  static long totalBad;
  static Map<String, String> opt = new HashMap<>();

  public static void main(String[] args) throws Exception {
    dbPath = args[0];
    SIM = args[1];
    DIM = Integer.parseInt(args[2]);
    final int n = Integer.parseInt(args[3]), q = Integer.parseInt(args[4]);
    for (int i = 5; i < args.length; i++) {
      final String[] kv = args[i].split("=", 2);
      opt.put(kv[0], kv[1]);
    }
    QUANT = opt.getOrDefault("quant", "NONE");
    K = Integer.parseInt(opt.getOrDefault("k", "10"));
    EF = Integer.parseInt(opt.getOrDefault("ef", "200"));
    final boolean before = Boolean.parseBoolean(opt.getOrDefault("before", "false"));
    final int buckets = Integer.parseInt(opt.getOrDefault("buckets", "1"));
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber()
        + " java " + System.getProperty("java.version") + " | " + SIM + " dim=" + DIM + " n=" + n + " q=" + q + " " + opt + " loaded from "
        + LSMVectorIndex.class.getProtectionDomain().getCodeSource().getLocation());
    r = new Random(Long.parseLong(opt.getOrDefault("seed", "7")));

    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V BUCKETS " + buckets);
    db.command("sql", "CREATE PROPERTY V.id INTEGER");
    db.command("sql", "CREATE PROPERTY V.emb ARRAY_OF_FLOATS");
    db.command("sql", "CREATE PROPERTY V.cat INTEGER");
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    if (before)
      createIndex();
    db.begin();
    for (int i = 0; i < n; i++) {
      insert(rnd());
      if ((i + 1) % 5000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    if (!before)
      createIndex();
    phase("after load", q, 11);

    if (Boolean.parseBoolean(opt.getOrDefault("mut", "false")))
      mutations(n, q);
    if (opt.containsKey("churn"))
      churn(Integer.parseInt(opt.get("churn")), Integer.parseInt(opt.getOrDefault("batch", "500")), q);
    System.out.println("RESULT total BAD lines: " + totalBad);
    db.close();
  }

  static void createIndex() {
    db.command("sql", "CREATE INDEX ON V (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"" + SIM + "\""
        + (QUANT.equals("NONE") ? "" : ", \"quantization\": \"" + QUANT + "\"")
        + (opt.containsKey("mbr") ? ", \"mutationsBeforeRebuild\": " + opt.get("mbr") : "")
        + (opt.containsKey("sig") ? ", \"storeVectorsInGraph\": " + opt.get("sig") : "")
        + (opt.containsKey("hier") ? ", \"addHierarchy\": " + opt.get("hier") : "") + " }");
  }

  // ---------------------------------------------------------------------------------------------------------------
  // mutations, modelled on the truth map as they are applied

  static RID insert(float[] v) {
    final int id = nextId++;
    final MutableVertex mv = db.newVertex("V").set("id", id, "cat", id % CATS);
    if (v != null)
      mv.set("emb", v);
    mv.save();
    idRid.put(id, mv.getIdentity());
    ridId.put(mv.getIdentity(), id);
    cat.put(id, id % CATS);
    if (v != null)
      live.put(id, v);
    return mv.getIdentity();
  }

  static RID insertWithId(int id, float[] v) {
    final MutableVertex mv = db.newVertex("V").set("id", id, "cat", id % CATS, "emb", v);
    mv.save();
    idRid.put(id, mv.getIdentity());
    ridId.put(mv.getIdentity(), id);
    cat.put(id, id % CATS);
    live.put(id, v);
    return mv.getIdentity();
  }

  static void delete(int id) {
    final RID rid = idRid.remove(id);
    db.lookupByRID(rid, true).asVertex().delete();
    ridId.remove(rid);
    live.remove(id);
    cat.remove(id);
  }

  static void update(int id, float[] v) {
    db.lookupByRID(idRid.get(id), true).asVertex().modify().set("emb", v).save();
    live.put(id, v);
  }

  static void removeVector(int id) {
    final MutableVertex mv = db.lookupByRID(idRid.get(id), true).asVertex().modify();
    mv.remove("emb");
    mv.save();
    live.remove(id);
  }

  static void setCat(int id, int c) {
    db.lookupByRID(idRid.get(id), true).asVertex().modify().set("cat", c).save();
    cat.put(id, c);
  }

  static int pickLive() {
    final List<Integer> ids = new ArrayList<>(live.keySet());
    Collections.sort(ids);
    return ids.get(r.nextInt(ids.size()));
  }

  static void mutations(int n, int q) throws Exception {
    // snapshot to restore the model on rollback
    // ---- one transaction, every kind of change, queried while open
    db.begin();
    final int m = Math.max(10, n / 100);
    final Set<Integer> touched = new HashSet<>();
    for (int i = 0; i < m; i++) { // delete
      final int id = pickUntouched(touched);
      delete(id);
    }
    for (int i = 0; i < m; i++) { // update vector
      final int id = pickUntouched(touched);
      update(id, rnd());
    }
    for (int i = 0; i < m; i++) // insert new
      touched.add(ridId.get(insert(rnd())));
    for (int i = 0; i < m; i++) { // delete and re-insert the same key with a new vector
      final int id = pickUntouched(touched);
      delete(id);
      insertWithId(id, rnd());
    }
    for (int i = 0; i < m; i++) { // update twice
      final int id = pickUntouched(touched);
      update(id, rnd());
      update(id, rnd());
    }
    for (int i = 0; i < m; i++) { // insert then delete
      final RID rid = insert(rnd());
      delete(ridId.get(rid) == null ? -1 : ridId.get(rid));
    }
    for (int i = 0; i < m; i++) { // insert then update
      final RID rid = insert(rnd());
      update(ridId.get(rid), rnd());
      touched.add(ridId.get(rid));
    }
    for (int i = 0; i < m; i++) { // update then delete
      final int id = pickUntouched(touched);
      update(id, rnd());
      delete(id);
    }
    for (int i = 0; i < m; i++) { // remove the vector property
      final int id = pickUntouched(touched);
      removeVector(id);
    }
    for (int i = 0; i < m; i++) { // change a non-vector property only
      final int id = pickUntouched(touched);
      setCat(id, (cat.get(id) + 1) % CATS);
    }
    for (int i = 0; i < m; i++) { // a record that had no vector gets one
      final RID rid = insert(null);
      update(ridId.get(rid), rnd());
      touched.add(ridId.get(rid));
    }
    phase("inside tx (all kinds)", q, 13);
    db.commit();
    phase("after commit", q, 13);

    // ---- a transaction that is rolled back
    final Map<Integer, float[]> liveSnap = new HashMap<>(live);
    final Map<Integer, RID> idRidSnap = new HashMap<>(idRid);
    final Map<RID, Integer> ridIdSnap = new HashMap<>(ridId);
    final Map<Integer, Integer> catSnap = new HashMap<>(cat);
    final int nextIdSnap = nextId;
    db.begin();
    final Set<Integer> touched3 = new HashSet<>();
    for (int i = 0; i < m; i++) {
      delete(pickUntouched(touched3));
      update(pickUntouched(touched3), rnd());
      insert(rnd());
    }
    phase("inside tx to roll back", q, 17);
    db.rollback();
    live.clear();
    live.putAll(liveSnap);
    idRid.clear();
    idRid.putAll(idRidSnap);
    ridId.clear();
    ridId.putAll(ridIdSnap);
    cat.clear();
    cat.putAll(catSnap);
    nextId = nextIdSnap;
    phase("after rollback", q, 17);

    // ---- many small transactions
    for (int t = 0; t < 300; t++) {
      db.begin();
      switch (r.nextInt(5)) {
      case 0 -> delete(pickLive());
      case 1 -> update(pickLive(), rnd());
      case 2 -> insert(rnd());
      case 3 -> {
        final int id = pickLive();
        delete(id);
        insertWithId(id, rnd());
      }
      default -> removeVector(pickLive());
      }
      db.commit();
    }
    phase("after 300 small tx", q, 19);

    if (Boolean.parseBoolean(opt.getOrDefault("compact", "true"))) {
      try (ResultSet rs = db.command("sql", "COMPACT INDEX `" + vIndex().getName() + "`")) {
        System.out.println("RESULT COMPACT INDEX -> " + (rs.hasNext() ? rs.next().toJSON() : "no row"));
      }
      phase("after COMPACT INDEX", q, 21);
      db.begin();
      final Set<Integer> tc = new HashSet<>();
      for (int i = 0; i < m; i++) {
        update(pickUntouched(tc), rnd());
        delete(pickUntouched(tc));
        insert(rnd());
      }
      db.commit();
      phase("after compact + changes", q, 22);
    }

    reopen();
    phase("after reopen", q, 23);

    db.command("sql", "REBUILD INDEX `" + vIndex().getName() + "`");
    phase("after REBUILD INDEX", q, 29);

    // updates after rebuild, then reopen again
    db.begin();
    final Set<Integer> touched2 = new HashSet<>();
    for (int i = 0; i < m; i++) {
      update(pickUntouched(touched2), rnd());
      final int id = pickUntouched(touched2);
      delete(id);
      insertWithId(id, rnd());
    }
    db.commit();
    phase("after rebuild + changes", q, 31);
    reopen();
    phase("after reopen 2", q, 37);
  }

  static String dbPath;

  static long stat(String key) {
    long sum = 0;
    for (IndexInternal ii : vIndex().getIndexesOnBuckets()) {
      final Object v = ((LSMVectorIndex) ii).getStats().get(key);
      if (v instanceof Number nn)
        sum += nn.longValue();
    }
    return sum;
  }

  /** Rounds of mixed changes, each committed and then searched, while asynchronous rebuilds come and go. */
  static void churn(int rounds, int batch, int q) throws Exception {
    int roundsDuringRebuild = 0, badRounds = 0;
    for (int round = 0; round < rounds; round++) {
      db.begin();
      final Set<Integer> t = new HashSet<>();
      for (int i = 0; i < batch; i++) {
        switch (r.nextInt(4)) {
        case 0 -> delete(pickUntouched(t));
        case 1 -> update(pickUntouched(t), rnd());
        case 2 -> t.add(ridId.get(insert(rnd())));
        default -> {
          final int id = pickUntouched(t);
          delete(id);
          insertWithId(id, rnd());
        }
        }
      }
      db.commit();
      final boolean during = stat("asyncRebuildInProgress") > 0;
      if (during)
        roundsDuringRebuild++;
      quiet = true;
      final boolean ok = phase("churn round " + round + (during ? " (rebuild running)" : ""), q, 1000 + round);
      quiet = false;
      if (!ok)
        badRounds++;
    }
    System.out.println("RESULT churn: " + rounds + " rounds of " + batch + " changes, " + roundsDuringRebuild + " checked while an async rebuild ran, "
        + badRounds + " rounds BAD");
    if (opt.containsKey("rc")) {
      // close while a rebuild is running: one more batch to start one, then close at once
      db.begin();
      final Set<Integer> t = new HashSet<>();
      for (int i = 0; i < batch * 4; i++)
        update(pickUntouched(t), rnd());
      db.commit();
      javaSearch(rnd(), 10, EF); // a search is what starts the rebuild
      System.out.println("RESULT closing with asyncRebuildInProgress=" + stat("asyncRebuildInProgress"));
      reopen();
      phase("reopened after close mid-rebuild", q, 79);
      return;
    }
    for (int w = 0; w < 600 && stat("asyncRebuildInProgress") > 0; w++)
      Thread.sleep(100);
    phase("churn settled", q, 77);
    reopen();
    phase("churn reopened", q, 78);
  }

  static boolean quiet;

  /** Close and reopen; the RIDs kept by the harness are re-made as bare RIDs so none points at the closed instance. */
  static void reopen() {
    db.close();
    db = new DatabaseFactory(dbPath).open();
    idRid.replaceAll((k, v) -> new RID(v.getBucketId(), v.getPosition()));
    ridId.clear();
    idRid.forEach((k, v) -> ridId.put(v, k));
  }

  static int pickUntouched(Set<Integer> touched) {
    for (int a = 0; a < 1000; a++) {
      final int id = pickLive();
      if (touched.add(id))
        return id;
    }
    throw new IllegalStateException("no untouched id");
  }

  // ---------------------------------------------------------------------------------------------------------------

  static float[] rnd() {
    final float[] v = new float[DIM];
    for (int d = 0; d < DIM; d++)
      v[d] = r.nextFloat() * 2 - 1;
    if (SIM.equals("DOT_PRODUCT")) { // unit length, JVector's precondition for DOT_PRODUCT
      double s = 0;
      for (float x : v)
        s += x * x;
      final double inv = 1 / Math.sqrt(s);
      for (int d = 0; d < DIM; d++)
        v[d] = (float) (v[d] * inv);
    }
    return v;
  }

  /** The engine's distance: COSINE 1 - cos, EUCLIDEAN squared L2, DOT_PRODUCT -(1 + dot) / 2. */
  static double dist(float[] a, float[] b) {
    double dot = 0, na = 0, nb = 0, l2 = 0;
    for (int i = 0; i < DIM; i++) {
      dot += (double) a[i] * b[i];
      na += (double) a[i] * a[i];
      nb += (double) b[i] * b[i];
      final double d = (double) a[i] - b[i];
      l2 += d * d;
    }
    return switch (SIM) {
      case "COSINE" -> 1 - dot / Math.sqrt(na * nb);
      case "EUCLIDEAN" -> l2;
      default -> -(1 + dot) / 2;
    };
  }

  static TypeIndex vIndex() {
    return db.getSchema().getType("V").getPolymorphicIndexByProperties("emb");
  }

  static List<Pair<RID, Float>> javaSearch(float[] q, int k, int ef) {
    final List<Pair<RID, Float>> all = new ArrayList<>();
    for (IndexInternal ii : vIndex().getIndexesOnBuckets())
      all.addAll(((LSMVectorIndex) ii).findNeighborsFromVector(q, k, ef, null));
    all.sort(Comparator.comparing(Pair::getSecond));
    return all.size() > k ? new ArrayList<>(all.subList(0, k)) : all;
  }

  static List<Pair<RID, Float>> sqlSearch(float[] q, int k, int ef) {
    final List<Pair<RID, Float>> out = new ArrayList<>();
    try (ResultSet rs = ef > 0 ?
        db.query("sql", "SELECT expand(vectorNeighbors('V[emb]', ?, ?, ?))", q, k, ef) :
        db.query("sql", "SELECT expand(vectorNeighbors('V[emb]', ?, ?))", q, k)) {
      while (rs.hasNext()) {
        final Result row = rs.next();
        Object rid = row.getProperty("@rid");
        if (rid == null && row.getIdentity().isPresent())
          rid = row.getIdentity().get();
        final Object d = row.getProperty("distance");
        out.add(new Pair<>(rid instanceof Identifiable i ? i.getIdentity() : null, d == null ? Float.NaN : ((Number) d).floatValue()));
      }
    }
    return out;
  }

  static List<Pair<RID, Float>> cypherSearch(float[] q, int k) {
    final List<Pair<RID, Float>> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", "CALL db.index.vector.queryNodes('V[emb]', $k, $v) YIELD node, score RETURN node, score",
        Map.of("k", k, "v", q))) {
      while (rs.hasNext()) {
        final Result row = rs.next();
        final Object node = row.getProperty("node");
        RID rid = null;
        if (node instanceof Identifiable i)
          rid = i.getIdentity();
        else if (node instanceof Result rr && rr.getIdentity().isPresent())
          rid = rr.getIdentity().get();
        final float s = ((Number) row.getProperty("score")).floatValue();
        final float d = SIM.equals("EUCLIDEAN") ? 1f / s - 1f : 1f - s;
        out.add(new Pair<>(rid, d));
      }
    }
    return out;
  }

  static class Stats {
    int queries, shortA, nulls, dups, dead, unsorted, distBad, mismatchSql, mismatchCypher;
    double recall, maxDistErr;
    final List<String> examples = new ArrayList<>();

    void ex(String s) {
      if (examples.size() < 6)
        examples.add(s);
    }
  }

  static boolean phase(String label, int q, long seed) {
    final Random qr = new Random(seed);
    final Stats st = new Stats();
    final int liveN = live.size();
    for (int i = 0; i < q; i++) {
      final float[] v = rndFrom(qr);
      final List<Pair<RID, Float>> got = javaSearch(v, K, EF);
      checkOne(st, v, got, K, "java");
      // SQL at the same beam must give the same list
      final List<Pair<RID, Float>> sql = sqlSearch(v, K, EF);
      if (!sameRids(got, sql)) {
        st.mismatchSql++;
        st.ex("sql!=java q" + i + " java=" + brief(got) + " sql=" + brief(sql));
      }
      // Cypher has no beam argument: compare with the Java API at the default beam
      if (i < Math.min(q, 30)) {
        final List<Pair<RID, Float>> jdef = javaSearch(v, K, -1);
        final List<Pair<RID, Float>> cy = cypherSearch(v, K);
        checkOne(st, v, cy, K, "cypher");
        if (!sameRids(jdef, cy)) {
          st.mismatchCypher++;
          st.ex("cypher!=java(default beam) q" + i + " java=" + brief(jdef) + " cypher=" + brief(cy));
        }
      }
    }
    final boolean ok = st.shortA == 0 && st.nulls == 0 && st.dups == 0 && st.dead == 0 && st.unsorted == 0 && st.distBad == 0
        && st.mismatchSql == 0 && st.mismatchCypher == 0;
    if (quiet && ok)
      return true;
    System.out.printf("RESULT %-28s %s live=%d recall@%d %.3f | short %d, null %d, dup %d, dead/wrong %d, unsorted %d, distance off %d (max err %.2e), sql!=java %d, cypher!=java %d%n",
        label, ok ? "ok " : "BAD", liveN, K, st.recall / st.queries, st.shortA, st.nulls, st.dups, st.dead, st.unsorted, st.distBad,
        st.maxDistErr, st.mismatchSql, st.mismatchCypher);
    if (!ok)
      totalBad++;
    for (String e : st.examples)
      System.out.println("    " + e);
    return ok;
  }

  static float[] rndFrom(Random qr) {
    final Random save = r;
    r = qr;
    final float[] v = rnd();
    r = save;
    return v;
  }

  static boolean sameRids(List<Pair<RID, Float>> a, List<Pair<RID, Float>> b) {
    if (a.size() != b.size())
      return false;
    final Set<RID> sa = new HashSet<>(), sb = new HashSet<>();
    for (Pair<RID, Float> p : a)
      sa.add(p.getFirst());
    for (Pair<RID, Float> p : b)
      sb.add(p.getFirst());
    return sa.equals(sb);
  }

  static String brief(List<Pair<RID, Float>> l) {
    final StringBuilder s = new StringBuilder("[");
    for (int i = 0; i < Math.min(4, l.size()); i++)
      s.append(i == 0 ? "" : " ").append(l.get(i).getFirst()).append("=").append(ridId.get(l.get(i).getFirst())).append(String.format("@%.4f", l.get(i).getSecond()));
    return s.append(l.size() > 4 ? " ...]" : "]").append("(").append(l.size()).append(")").toString();
  }

  static void checkOne(Stats st, float[] v, List<Pair<RID, Float>> got, int k, String api) {
    st.queries++;
    final int expect = Math.min(k, live.size());
    if (got.size() < expect) {
      st.shortA++;
      st.ex(api + " short: " + got.size() + " of " + expect);
    }
    final Set<RID> seen = new HashSet<>();
    double prev = -Double.MAX_VALUE;
    final List<Double> truthD = new ArrayList<>(live.size());
    for (float[] x : live.values())
      truthD.add(dist(v, x));
    Collections.sort(truthD);
    final double kth = truthD.isEmpty() ? 0 : truthD.get(Math.min(k, truthD.size()) - 1);
    int hit = 0;
    for (Pair<RID, Float> p : got) {
      final RID rid = p.getFirst();
      if (rid == null) {
        st.nulls++;
        st.ex(api + " null rid");
        continue;
      }
      if (!seen.add(rid)) {
        st.dups++;
        st.ex(api + " duplicate " + rid);
      }
      final Integer id = ridId.get(rid);
      if (id == null || !live.containsKey(id)) {
        st.dead++;
        st.ex(api + " returned " + rid + " which is " + (id == null ? "not a live record" : "id " + id + " with no vector"));
        continue;
      }
      final double td = dist(v, live.get(id));
      final double err = Math.abs(td - p.getSecond());
      if (QUANT.equals("NONE")) {
        if (err > 1e-4 + 1e-4 * Math.abs(td)) {
          st.distBad++;
          st.ex(api + " distance of id " + id + " reported " + p.getSecond() + " recomputed " + td);
        }
      }
      st.maxDistErr = Math.max(st.maxDistErr, err);
      if (p.getSecond() < prev - 1e-6) {
        st.unsorted++;
        st.ex(api + " not sorted at id " + id);
      }
      prev = p.getSecond();
      if (td <= kth + 1e-6)
        hit++;
    }
    if (api.equals("java"))
      st.recall += expect == 0 ? 1 : Math.min(1.0, hit / (double) expect);
    else
      st.queries--;
  }
}
