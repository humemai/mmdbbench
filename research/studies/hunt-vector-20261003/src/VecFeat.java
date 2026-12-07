import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import com.arcadedb.utility.Pair;
import java.util.*;

/**
 * Filtered, grouped, range, and sub-type vector search against brute force.
 * java VecFeat <dbDir> <sim> <dim> <n> <queries> [buckets=N] [ef=N]
 */
public class VecFeat {
  static Database db;
  static String SIM;
  static int DIM, EF;
  static final Map<RID, float[]> vec = new HashMap<>();
  static final Map<RID, Integer> cat = new HashMap<>();
  static final Map<RID, String> type = new HashMap<>();
  static Random r = new Random(3);
  static int bad;
  static Map<String, String> opt;

  public static void main(String[] args) {
    SIM = args[1];
    DIM = Integer.parseInt(args[2]);
    final int n = Integer.parseInt(args[3]), q = Integer.parseInt(args[4]);
    opt = new HashMap<>();
    for (int i = 5; i < args.length; i++)
      opt.put(args[i].split("=")[0], args[i].split("=")[1]);
    EF = Integer.parseInt(opt.getOrDefault("ef", "400"));
    final int buckets = Integer.parseInt(opt.getOrDefault("buckets", "1"));
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber()
        + " java " + System.getProperty("java.version") + " | " + SIM + " dim=" + DIM + " n=" + n + " " + opt);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V BUCKETS " + buckets);
    db.command("sql", "CREATE VERTEX TYPE C EXTENDS V BUCKETS " + buckets);
    db.command("sql", "CREATE PROPERTY V.id INTEGER");
    db.command("sql", "CREATE PROPERTY V.emb ARRAY_OF_FLOATS");
    db.command("sql", "CREATE PROPERTY V.cat INTEGER");
    db.begin();
    for (int i = 0; i < n; i++) {
      final String t = i % 4 == 3 ? "C" : "V"; // a quarter in the sub-type
      final float[] v = rnd(r);
      final MutableVertex mv = db.newVertex(t).set("id", i, "emb", v, "cat", i % 50).save();
      vec.put(mv.getIdentity(), v);
      cat.put(mv.getIdentity(), i % 50);
      type.put(mv.getIdentity(), t);
      if ((i + 1) % 5000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.command("sql", "CREATE INDEX ON V (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"" + SIM + "\" }");
    System.out.println("RESULT indexes: V " + db.getSchema().getType("V").getAllIndexes(false).size() + " own, C " + db.getSchema().getType("C").getAllIndexes(false).size()
        + " own / " + db.getSchema().getType("C").getAllIndexes(true).size() + " polymorphic; V[emb] sub-indexes "
        + db.getSchema().getType("V").getPolymorphicIndexByProperties("emb").getIndexesOnBuckets().length);

    runChecks("committed", q, 99);
    if (opt.containsKey("tx")) {
      // one transaction that deletes, re-embeds, re-categorises, and inserts, checked while open, then committed
      final Random mr = new Random(5);
      db.begin();
      final List<RID> vs = new ArrayList<>();
      for (RID rid : vec.keySet())
        if (type.get(rid).equals("V"))
          vs.add(rid);
      Collections.sort(vs);
      Collections.shuffle(vs, mr);
      int p = 0;
      for (int i = 0; i < n / 50; i++) { // delete
        final RID rid = vs.get(p++);
        db.lookupByRID(rid, true).asVertex().delete();
        vec.remove(rid);
        cat.remove(rid);
        type.remove(rid);
      }
      for (int i = 0; i < n / 50; i++) { // re-embed
        final RID rid = vs.get(p++);
        final float[] v = rnd(mr);
        db.lookupByRID(rid, true).asVertex().modify().set("emb", v).save();
        vec.put(rid, v);
      }
      for (int i = 0; i < n / 50; i++) { // re-categorise
        final RID rid = vs.get(p++);
        final int c = (cat.get(rid) + 1) % 50;
        db.lookupByRID(rid, true).asVertex().modify().set("cat", c).save();
        cat.put(rid, c);
      }
      for (int i = 0; i < n / 50; i++) { // insert
        final float[] v = rnd(mr);
        final MutableVertex mv = db.newVertex("V").set("id", n + i, "emb", v, "cat", i % 50).save();
        vec.put(mv.getIdentity(), v);
        cat.put(mv.getIdentity(), i % 50);
        type.put(mv.getIdentity(), "V");
      }
      runChecks("inside tx", q, 98);
      db.commit();
      runChecks("after commit", q, 98);
    }
    db.close();
  }

  static void runChecks(String phase, int q, long seed) {
    System.out.println("RESULT ---- " + phase);
    final Random qr = new Random(seed);
    final Stats sub = new Stats("subtype"), filt = new Stats("filter"), grp = new Stats("groupBy"), rng = new Stats("maxDistance");
    for (int i = 0; i < q; i++) {
      final float[] v = rnd(qr);
      // ---- sub-type: V[emb] vs SELECT FROM V (polymorphic) and C[emb] vs SELECT FROM C
      compare(sub, "V[emb] vs all of V and C", sql(v, "V[emb]", 10, ""), truth(v, rid -> true), 10);
      compare(sub, "V[emb] vs V's own records", sql(v, "V[emb]", 10, ""), truth(v, rid -> type.get(rid).equals("V")), 10);
      compare(sub, "C[emb] vs C", sql(v, "C[emb]", 10, ""), truth(v, rid -> type.get(rid).equals("C")), 10);
      compare(sub, "cypher V[emb] vs all of V and C", cypher(v, "V[emb]", 10), truth(v, rid -> true), 10);
      compare(sub, "cypher C[emb] vs C", cypher(v, "C[emb]", 10), truth(v, rid -> type.get(rid).equals("C")), 10);

      // ---- filter by subquery on cat (V only, so the type question does not enter)
      for (int nc : new int[] { 0, 1, 5, 25 }) {
        final Set<Integer> cats = new HashSet<>();
        for (int c = 0; c < nc; c++)
          cats.add(100 + c); // none exist for nc ... replaced below
        cats.clear();
        for (int c = 0; c < nc; c++)
          cats.add((i * 7 + c * 3) % 50);
        final String clause = nc == 0 ? "cat = -1" : "cat IN " + cats;
        final List<Pair<RID, Float>> got = sql(v, "V[emb]", 10, ", { efSearch: " + EF + ", filter: (SELECT @rid FROM V WHERE " + clause + ") }");
        compare(filt, "filter on " + nc + " categories", got, truth(v, rid -> type.get(rid).equals("V") && cats.contains(cat.get(rid))), 10);
      }

      // ---- groupBy cat, limit 5 groups x 3
      final List<Pair<RID, Float>> g = sql(v, "V[emb]", 5, ", { efSearch: " + EF + ", groupBy: 'cat', groupSize: 3 }");
      compare(grp, "groupBy cat 5x3", g, groupTruth(v, 5, 3, rid -> type.get(rid).equals("V")), 15);

      // ---- maxDistance: the 20th true distance among V's own
      final List<Pair<RID, Float>> all = truth(v, rid -> type.get(rid).equals("V"));
      final float md = all.get(19).getSecond() + 1e-5f;
      final List<Pair<RID, Float>> within = new ArrayList<>(all.subList(0, 20));
      compare(rng, "maxDistance=20th", sql(v, "V[emb]", 50, ", { efSearch: " + EF + ", maxDistance: " + md + " }"), within, 20);
    }
    for (Stats s : List.of(sub, filt, grp, rng))
      s.print();
  }

  interface P {
    boolean ok(RID r);
  }

  static class Stats {
    final String name;
    final Map<String, int[]> perLabel = new LinkedHashMap<>(); // label -> [queries, exactMatch, wrongRecord, short, dup, recallSum*1000]
    final List<String> ex = new ArrayList<>();

    Stats(String n) {
      name = n;
    }

    void print() {
      for (Map.Entry<String, int[]> e : perLabel.entrySet()) {
        final int[] a = e.getValue();
        System.out.printf("RESULT %-10s %-40s %s queries %d, exact %d, wrong records %d, short %d, dups %d, recall %.3f%n", name, e.getKey(),
            a[2] + a[3] + a[4] > 0 ? "BAD" : "ok ", a[0], a[1], a[2], a[3], a[4], a[5] / 1000.0 / a[0]);
      }
      for (String s : ex)
        System.out.println("    " + s);
    }
  }

  static void compare(Stats st, String label, List<Pair<RID, Float>> got, List<Pair<RID, Float>> truth, int k) {
    final int[] a = st.perLabel.computeIfAbsent(label, x -> new int[6]);
    a[0]++;
    final List<Pair<RID, Float>> top = truth.size() > k ? truth.subList(0, k) : truth;
    final Set<RID> allowed = new HashSet<>();
    for (Pair<RID, Float> p : truth)
      allowed.add(p.getFirst());
    final Set<RID> topSet = new HashSet<>();
    for (Pair<RID, Float> p : top)
      topSet.add(p.getFirst());
    final Set<RID> seen = new HashSet<>();
    int wrong = 0, hit = 0, dup = 0;
    for (Pair<RID, Float> p : got) {
      if (!seen.add(p.getFirst()))
        dup++;
      if (!allowed.contains(p.getFirst()))
        wrong++;
      if (topSet.contains(p.getFirst()))
        hit++;
    }
    if (got.size() == top.size() && hit == top.size())
      a[1]++;
    if (wrong > 0) {
      a[2]++;
      if (st.ex.size() < 8)
        st.ex.add(label + ": " + wrong + " of " + got.size() + " returned records are outside the expected set (expected " + top.size() + ")");
    }
    if (got.size() < Math.min(k, truth.size())) {
      a[3]++;
      if (st.ex.size() < 8)
        st.ex.add(label + ": short " + got.size() + " of " + Math.min(k, truth.size()));
    }
    if (dup > 0)
      a[4]++;
    a[5] += top.isEmpty() ? 1000 : (int) Math.round(1000.0 * hit / top.size());
  }

  static List<Pair<RID, Float>> truth(float[] v, P p) {
    final List<Pair<RID, Float>> l = new ArrayList<>();
    for (Map.Entry<RID, float[]> e : vec.entrySet())
      if (p.ok(e.getKey()))
        l.add(new Pair<>(e.getKey(), (float) dist(v, e.getValue())));
    l.sort(Comparator.comparing(Pair::getSecond));
    return l;
  }

  static List<Pair<RID, Float>> groupTruth(float[] v, int limit, int size, P p) {
    final List<Pair<RID, Float>> all = truth(v, p), out = new ArrayList<>();
    final Map<Integer, Integer> per = new HashMap<>();
    for (Pair<RID, Float> e : all) {
      final int c = cat.get(e.getFirst());
      final int have = per.getOrDefault(c, 0);
      if (have == 0 && per.size() >= limit)
        continue;
      if (have >= size)
        continue;
      per.put(c, have + 1);
      out.add(e);
    }
    return out;
  }

  static List<Pair<RID, Float>> sql(float[] v, String idx, int k, String opts) {
    final List<Pair<RID, Float>> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "SELECT expand(vectorNeighbors('" + idx + "', ?, " + k + opts + "))", v)) {
      while (rs.hasNext()) {
        final Result row = rs.next();
        final Object rid = row.getProperty("@rid");
        out.add(new Pair<>(((Identifiable) rid).getIdentity(), ((Number) row.getProperty("distance")).floatValue()));
      }
    } catch (Exception e) {
      System.out.println("RESULT sql " + idx + opts + " threw " + e);
    }
    return out;
  }

  static List<Pair<RID, Float>> cypher(float[] v, String idx, int k) {
    final List<Pair<RID, Float>> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", "CALL db.index.vector.queryNodes('" + idx + "', " + k + ", $v) YIELD node, score RETURN node, score",
        Map.of("v", v))) {
      while (rs.hasNext()) {
        final Result row = rs.next();
        final Object node = row.getProperty("node");
        final RID rid = node instanceof Identifiable i ? i.getIdentity() : ((Result) node).getIdentity().get();
        out.add(new Pair<>(rid, ((Number) row.getProperty("score")).floatValue()));
      }
    } catch (Exception e) {
      System.out.println("RESULT cypher " + idx + " threw " + e);
    }
    return out;
  }

  static float[] rnd(Random r) {
    final float[] v = new float[DIM];
    double s = 0;
    for (int d = 0; d < DIM; d++) {
      v[d] = r.nextFloat() * 2 - 1;
      s += v[d] * v[d];
    }
    if (SIM.equals("DOT_PRODUCT"))
      for (int d = 0; d < DIM; d++)
        v[d] = (float) (v[d] / Math.sqrt(s));
    return v;
  }

  static double dist(float[] a, float[] b) {
    double dot = 0, na = 0, nb = 0, l2 = 0;
    for (int i = 0; i < DIM; i++) {
      dot += (double) a[i] * b[i];
      na += (double) a[i] * a[i];
      nb += (double) b[i] * b[i];
      l2 += ((double) a[i] - b[i]) * ((double) a[i] - b[i]);
    }
    return switch (SIM) {
      case "COSINE" -> 1 - dot / Math.sqrt(na * nb);
      case "EUCLIDEAN" -> l2;
      default -> -(1 + dot) / 2;
    };
  }
}
