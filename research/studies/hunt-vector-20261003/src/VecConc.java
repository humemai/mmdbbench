import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.utility.Pair;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * Concurrent writers (disjoint id ranges) and readers on one LSM_VECTOR index, then a brute-force check of the final state.
 * java VecConc <db> <sim> <dim> <nPerWriter> <writers> <txPerWriter>
 */
public class VecConc {
  static Database db;
  static String SIM;
  static int DIM;
  static final ConcurrentHashMap<RID, float[]> live = new ConcurrentHashMap<>();

  public static void main(String[] args) throws Exception {
    SIM = args[1];
    DIM = Integer.parseInt(args[2]);
    final int per = Integer.parseInt(args[3]), writers = Integer.parseInt(args[4]), txs = Integer.parseInt(args[5]);
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " java " + System.getProperty("java.version") + " | " + SIM + " dim=" + DIM
        + " writers=" + writers + " x " + per + " records, " + txs + " tx each");
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V BUCKETS " + writers);
    db.command("sql", "CREATE PROPERTY V.emb ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON V (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"" + SIM + "\" }");
    final Random r0 = new Random(1);
    db.transaction(() -> {
      for (int i = 0; i < per * writers; i++) {
        final float[] v = rnd(r0);
        live.put(db.newVertex("V").set("emb", v).save().getIdentity(), v);
      }
    });
    check("after load");

    final List<RID> all = new ArrayList<>(live.keySet());
    Collections.sort(all);
    final AtomicBoolean stop = new AtomicBoolean();
    final AtomicLong readerErrors = new AtomicLong(), readerQueries = new AtomicLong(), readerBad = new AtomicLong(), retries = new AtomicLong();
    final List<String> examples = Collections.synchronizedList(new ArrayList<>());
    final ExecutorService pool = Executors.newFixedThreadPool(writers + 2);
    final List<Future<?>> fs = new ArrayList<>();
    for (int w = 0; w < writers; w++) {
      final int wid = w;
      fs.add(pool.submit(() -> {
        final Random r = new Random(100 + wid);
        final List<RID> mine = new ArrayList<>();
        for (int i = wid; i < all.size(); i += writers)
          mine.add(all.get(i));
        for (int t = 0; t < txs; t++) {
          final int op = r.nextInt(3);
          final RID target = mine.get(r.nextInt(mine.size()));
          final float[] nv = rnd(r);
          final RID[] created = new RID[1];
          for (int attempt = 0; ; attempt++) {
            try {
              db.begin();
              switch (op) {
              case 0 -> db.lookupByRID(target, true).asVertex().modify().set("emb", nv).save();
              case 1 -> db.lookupByRID(target, true).asVertex().delete();
              default -> created[0] = db.newVertex("V").set("emb", nv).save().getIdentity();
              }
              db.commit();
              break;
            } catch (Exception e) {
              if (db.isTransactionActive())
                db.rollback();
              retries.incrementAndGet();
              if (attempt > 20)
                throw e;
            }
          }
          switch (op) {
          case 0 -> live.put(target, nv);
          case 1 -> {
            live.remove(target);
            mine.remove(target);
          }
          default -> {
            live.put(created[0], nv);
            mine.add(created[0]);
          }
          }
        }
        return null;
      }));
    }
    for (int rd = 0; rd < 2; rd++) {
      final int rid0 = rd;
      pool.submit(() -> {
        final Random r = new Random(500 + rid0);
        while (!stop.get()) {
          try {
            final List<Pair<RID, Float>> got = search(rnd(r), 10, 100);
            readerQueries.incrementAndGet();
            final Set<RID> seen = new HashSet<>();
            for (Pair<RID, Float> p : got)
              if (p.getFirst() == null || !seen.add(p.getFirst())) {
                readerBad.incrementAndGet();
                if (examples.size() < 5)
                  examples.add("null or duplicate in " + got);
              }
            if (got.size() < 10) {
              readerBad.incrementAndGet();
              if (examples.size() < 5)
                examples.add("short answer " + got.size());
            }
          } catch (Exception e) {
            readerErrors.incrementAndGet();
            if (examples.size() < 5)
              examples.add(e.toString());
          }
        }
      });
    }
    for (Future<?> fu : fs)
      fu.get();
    stop.set(true);
    pool.shutdown();
    pool.awaitTermination(60, TimeUnit.SECONDS);
    System.out.println("RESULT writers done (" + retries.get() + " retried attempts); readers: " + readerQueries.get() + " queries, " + readerErrors.get()
        + " exceptions, " + readerBad.get() + " null/duplicate/short answers " + examples);
    check("after concurrent writes");
    for (int i = 0; i < 100 && stat("asyncRebuildInProgress") > 0; i++)
      Thread.sleep(100);
    check("settled");
    db.close();
    db = f.open();
    check("after reopen");
    db.close();
  }

  static long stat(String key) {
    long s = 0;
    for (IndexInternal ii : db.getSchema().getType("V").getPolymorphicIndexByProperties("emb").getIndexesOnBuckets())
      if (((LSMVectorIndex) ii).getStats().get(key) instanceof Number n)
        s += n.longValue();
    return s;
  }

  static List<Pair<RID, Float>> search(float[] q, int k, int ef) {
    final List<Pair<RID, Float>> out = new ArrayList<>();
    for (IndexInternal ii : db.getSchema().getType("V").getPolymorphicIndexByProperties("emb").getIndexesOnBuckets())
      out.addAll(((LSMVectorIndex) ii).findNeighborsFromVector(q, k, ef, null));
    out.sort(Comparator.comparing(Pair::getSecond));
    return out.size() > k ? new ArrayList<>(out.subList(0, k)) : out;
  }

  static void check(String label) {
    final Random r = new Random(7);
    int dead = 0, wrongDist = 0, shortA = 0, dups = 0;
    double recall = 0;
    for (int i = 0; i < 100; i++) {
      final float[] q = rnd(r);
      final List<Pair<RID, Float>> got = search(q, 10, 200);
      final List<Double> d = new ArrayList<>();
      for (float[] v : live.values())
        d.add(dist(q, v));
      Collections.sort(d);
      final double kth = d.get(9);
      int hit = 0;
      final Set<RID> seen = new HashSet<>();
      if (got.size() < 10)
        shortA++;
      for (Pair<RID, Float> p : got) {
        if (!seen.add(p.getFirst()))
          dups++;
        final float[] v = live.get(p.getFirst());
        if (v == null) {
          dead++;
          continue;
        }
        final double td = dist(q, v);
        if (Math.abs(td - p.getSecond()) > 1e-4 + 1e-4 * Math.abs(td))
          wrongDist++;
        if (td <= kth + 1e-6)
          hit++;
      }
      recall += hit / 10.0;
    }
    System.out.printf("RESULT %-24s live=%d recall@10 %.3f, deleted/unknown returned %d, wrong distance %d, short %d, dup %d%n", label, live.size(),
        recall / 100, dead, wrongDist, shortA, dups);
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
