import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * LSM_VECTOR invariants against a brute-force ground truth held in Java: N random 32-d vectors (COSINE). Phases:
 * after the build; after deleting 20%; after updating 10% to new random vectors; after a close and reopen. Each phase
 * runs Q queries of k=10 and checks: recall@10 against exact cosine over the live set; no returned record is deleted
 * (or missing); every updated record is found as the top hit when queried with its new vector; and no record is returned
 * for its old vector at distance 0.
 *
 *   java VectorDiff <dbDir> <n> <queries>
 */
public class VectorDiff {
  static final int DIM = 32;
  static final int DEL_FRACTION_PCT = Integer.getInteger("delpct", 20);
  static Database db;
  static final Map<Integer, float[]> live = new HashMap<>();
  static final Set<Integer> deleted = new HashSet<>();

  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]), q = Integer.parseInt(args[2]);
    final String quant = System.getProperty("quant");
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", queries " + q + ", quantization " + (quant == null ? "none" : quant));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.id INTEGER");
    db.command("sql", "CREATE PROPERTY V.emb ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    final Random r = new Random(5);
    db.begin();
    for (int i = 0; i < n; i++) {
      final float[] v = rnd(r);
      live.put(i, v);
      db.newVertex("V").set("id", i, "emb", v).save();
      if ((i + 1) % 5000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.command("sql", "CREATE INDEX ON V (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"COSINE\""
        + (quant != null ? ", \"quantization\": \"" + quant + "\"" : "")
        // -Dmbr=N: mutationsBeforeRebuild, to hold the deletes in the old graph without a rebuild
        + (System.getProperty("mbr") != null ? ", \"mutationsBeforeRebuild\": " + System.getProperty("mbr") : "") + " }");
    check("after build", q, new Random(11), Map.of());

    // delete 20%
    final List<Integer> ids = new ArrayList<>(live.keySet());
    Collections.shuffle(ids, new Random(13));
    final List<Integer> toDelete = ids.subList(0, n * DEL_FRACTION_PCT / 100);
    db.begin();
    int c = 0;
    for (int id : toDelete) {
      db.command("sql", "DELETE FROM V WHERE id = ?", id);
      live.remove(id);
      deleted.add(id);
      if (++c % 2000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    // -Dtrace=true: right after the deletes commit, sample recall@10 every 0.5 s for 12 s (20 queries per sample)
    if (Boolean.getBoolean("trace")) {
      final long t0 = System.nanoTime();
      final Random tr = new Random(31);
      while (System.nanoTime() - t0 < 12_000_000_000L) {
        final double rec = recall(20, tr);
        System.out.printf("RESULT trace t=%5.1f s recall@10 %.3f, mean cosine of the hits %.3f, of the true top 10 %.3f (a random record ~0)%n",
            (System.nanoTime() - t0) / 1e9, rec, lastGotCos, lastTruthCos);
        try {
          Thread.sleep(500);
        } catch (InterruptedException e) {
          break;
        }
      }
    }
    check("after deleting " + (100 * DEL_FRACTION_PCT / 100) + "%", q, new Random(17), Map.of());
    // -Dwait=5,30,60: re-check after waiting, to tell an asynchronous rebuild window from a lasting state
    for (String w : System.getProperty("wait", "").split(",")) {
      if (w.isBlank())
        continue;
      try {
        Thread.sleep(1000L * Integer.parseInt(w.trim()));
      } catch (InterruptedException e) {
        break;
      }
      check("deletes + " + w.trim() + " s idle", q, new Random(17), Map.of());
    }

    // update 10% of the remaining to new vectors
    final List<Integer> rest = new ArrayList<>(live.keySet());
    Collections.shuffle(rest, new Random(19));
    final Map<Integer, float[]> old = new HashMap<>();
    db.begin();
    c = 0;
    for (int id : rest.subList(0, n / 10)) {
      final float[] v = rnd(r);
      old.put(id, live.get(id));
      live.put(id, v);
      db.command("sql", "UPDATE V SET emb = ? WHERE id = ?", v, id);
      if (++c % 2000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    check("after updating 10%", q, new Random(23), old);

    db.close();
    db = f.open();
    check("after reopen", q, new Random(29), old);
    db.close();
  }

  static float[] rnd(Random r) {
    final float[] v = new float[DIM];
    for (int d = 0; d < DIM; d++)
      v[d] = r.nextFloat() * 2 - 1;
    return v;
  }

  static double cos(float[] a, float[] b) {
    double dot = 0, na = 0, nb = 0;
    for (int i = 0; i < DIM; i++) {
      dot += a[i] * b[i];
      na += a[i] * a[i];
      nb += b[i] * b[i];
    }
    return dot / Math.sqrt(na * nb);
  }

  static List<Integer> search(float[] v, int k) {
    final StringBuilder s = new StringBuilder();
    for (int d = 0; d < DIM; d++)
      s.append(d == 0 ? "" : ", ").append(v[d]);
    final List<Integer> out = new ArrayList<>();
    // -Def=N: an explicit search beam (vectorNeighbors' fourth argument); default: the index's adaptive beam
    final String ef = System.getProperty("ef");
    try (ResultSet rs = db.query("sql", "SELECT id FROM (SELECT expand(vectorNeighbors('V[emb]', [" + s + "], " + k + (ef != null ? ", " + ef : "") + ")))")) {
      while (rs.hasNext()) {
        final Object id = rs.next().getProperty("id");
        out.add(id == null ? null : ((Number) id).intValue());
      }
    }
    return out;
  }

  static double lastGotCos, lastTruthCos;

  static double recall(int q, Random r) {
    double sum = 0, gotCos = 0, truthCos = 0;
    int gotN = 0;
    for (int i = 0; i < q; i++) {
      final float[] v = rnd(r);
      final List<Integer> got = search(v, 10);
      final List<Map.Entry<Integer, float[]>> all = new ArrayList<>(live.entrySet());
      all.sort((a, b) -> Double.compare(cos(v, b.getValue()), cos(v, a.getValue())));
      final Set<Integer> truth = new HashSet<>();
      for (int j = 0; j < 10 && j < all.size(); j++)
        truth.add(all.get(j).getKey());
      int hit = 0;
      for (Integer id : got)
        if (id != null) {
          if (truth.contains(id))
            hit++;
          final float[] gv = live.get(id);
          if (gv != null) {
            gotCos += cos(v, gv);
            gotN++;
          }
        }
      for (Integer id : truth)
        truthCos += cos(v, live.get(id)) / 10.0;
      sum += hit / 10.0;
    }
    lastGotCos = gotN == 0 ? Double.NaN : gotCos / gotN;
    lastTruthCos = truthCos / q;
    return sum / q;
  }

  static void check(String phase, int q, Random r, Map<Integer, float[]> updatedOld) {
    double recallSum = 0;
    int deadHits = 0, nullHits = 0, shortAnswers = 0;
    for (int i = 0; i < q; i++) {
      final float[] v = rnd(r);
      final List<Integer> got = search(v, 10);
      if (got.size() < 10)
        shortAnswers++;
      final List<Map.Entry<Integer, float[]>> all = new ArrayList<>(live.entrySet());
      all.sort((a, b) -> Double.compare(cos(v, b.getValue()), cos(v, a.getValue())));
      final Set<Integer> truth = new HashSet<>();
      for (int j = 0; j < 10 && j < all.size(); j++)
        truth.add(all.get(j).getKey());
      int hit = 0;
      for (Integer id : got) {
        if (id == null)
          nullHits++;
        else if (deleted.contains(id))
          deadHits++;
        else if (truth.contains(id))
          hit++;
      }
      recallSum += hit / 10.0;
    }
    int updFound = 0, oldStillTop = 0;
    for (Map.Entry<Integer, float[]> e : updatedOld.entrySet()) {
      final List<Integer> byNew = search(live.get(e.getKey()), 1);
      if (!byNew.isEmpty() && Objects.equals(byNew.getFirst(), e.getKey()))
        updFound++;
      final List<Integer> byOld = search(e.getValue(), 1);
      if (!byOld.isEmpty() && Objects.equals(byOld.getFirst(), e.getKey()) && cos(e.getValue(), live.get(e.getKey())) < 0.999)
        oldStillTop++;
    }
    final boolean ok = deadHits == 0 && nullHits == 0 && shortAnswers == 0 && updFound == updatedOld.size() && oldStillTop == 0;
    System.out.printf("RESULT %-20s %s recall@10 %.3f, deleted returned %d, null ids %d, short answers %d%s%n", phase, ok ? "ok   " : "CHECK",
        recallSum / q, deadHits, nullHits, shortAnswers,
        updatedOld.isEmpty() ? "" :
            String.format(", updated found by new vector %d of %d, still top for its old vector %d", updFound, updatedOld.size(), oldStillTop));
  }
}
