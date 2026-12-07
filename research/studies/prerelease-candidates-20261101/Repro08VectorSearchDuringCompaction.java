// Copy of ../vector-under-load-20261005/src/VectorSearchDuringCompaction.java (the repro filed in #9241), class renamed, one RESULT/verdict line added at the end (marked in the code). REMOVE WHEN: README.md here is read.
import com.arcadedb.database.*;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * An LSM_VECTOR index (32 dimensions, COSINE, engine defaults) holds N records and a built graph (one COMPACT INDEX).
 * Then M more records are inserted, one per transaction, so their vectors wait in the delta buffer for the next graph
 * build (M is below the rebuild threshold, and the compaction starts well within the 15 s inactivity timeout). With
 * "delete", D of the first records are deleted before those inserts, so the compaction renumbers the vector ids.
 * Then COMPACT INDEX runs on a second thread while this thread searches, pass after pass, with each record's own vector:
 * every one of the M recent records, and 500 of the first N picked at random. A record is "found" when
 * vectorNeighbors('V[emb]', its own vector, 10) returns its RID. Nothing else writes during the compaction.
 *
 *   java -cp 'lib/*:.' Repro08VectorSearchDuringCompaction <dbDir> [insert|delete] [N] [M] [D]
 */
public class Repro08VectorSearchDuringCompaction {
  static final int DIM = 32;
  static Database db;

  static float[] vec(final long id) {
    final SplittableRandom r = new SplittableRandom(id * 0x9E3779B97F4A7C15L + 0x632BE59BD9B4E019L);
    final float[] v = new float[DIM];
    for (int i = 0; i < DIM; i++)
      v[i] = (float) (r.nextDouble() * 2 - 1);
    return v;
  }

  static long wrongDistance; // hits whose reported distance is not 1 - cos(query, the returned record's own vector)

  static boolean found(final long id, final RID rid) {
    final float[] q = vec(id);
    boolean found = false;
    try (ResultSet rs = db.query("sql", "SELECT expand(vectorNeighbors('V[emb]', ?, 10))", q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        if (r.getIdentity().isPresent() && r.getIdentity().get().getIdentity().equals(rid))
          found = true;
        final float[] e = r.getProperty("emb");
        double dot = 0, nq = 0, ne = 0;
        for (int i = 0; i < DIM; i++) {
          dot += q[i] * e[i];
          nq += q[i] * q[i];
          ne += e[i] * e[i];
        }
        if (Math.abs(((Number) r.getProperty("distance")).doubleValue() - (1 - dot / Math.sqrt(nq * ne))) > 1e-3)
          wrongDistance++;
      }
    }
    return found;
  }

  static String stats() {
    final Map<String, Long> s = ((IndexInternal) ((TypeIndex) db.getSchema().getIndexByName("V[emb]")).getIndexesOnBuckets()[0]).getStats();
    return "graphNodeCount=" + s.get("graphNodeCount") + " deltaVectorsCount=" + s.get("deltaVectorsCount") + " activeVectors=" + s.get("activeVectors")
        + " asyncRebuildInProgress=" + s.get("asyncRebuildInProgress") + " compactionCount=" + s.get("compactionCount");
  }

  public static void main(final String[] a) throws Exception {
    final String mode = a.length > 1 ? a[1] : "insert";
    final int n = a.length > 2 ? Integer.parseInt(a[2]) : 50_000;
    final int m = a.length > 3 ? Integer.parseInt(a[3]) : 500;
    final int d = mode.equals("delete") ? (a.length > 4 ? Integer.parseInt(a[4]) : 1_000) : 0;
    System.out.println("Repro08VectorSearchDuringCompaction v3: ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version") + ", mode " + mode + ", N " + n + ", M " + m + ", D " + d);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE V BUCKETS 1");
    db.command("sql", "CREATE PROPERTY V.id LONG");
    db.command("sql", "CREATE PROPERTY V.emb ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON V (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"COSINE\" }");
    final RID[] rids = new RID[n + m];
    for (int b = 0; b < n; b += 2000) {
      final int fb = b;
      db.transaction(() -> {
        for (int j = fb; j < Math.min(n, fb + 2000); j++)
          rids[j] = db.newDocument("V").set("id", (long) j).set("emb", vec(j)).save().getIdentity();
      });
    }
    db.command("sql", "COMPACT INDEX `V[emb]`").close();
    found(0, rids[0]);
    System.out.println("loaded " + n + " and built the graph: " + stats());

    // the 500 older records searched in every pass; with "delete", records 0, 7, 14, ... (D of them) are deleted
    // and none of those is among the 500
    final SplittableRandom r = new SplittableRandom(42);
    final Set<Integer> deleted = new HashSet<>();
    for (int i = 0; i < d; i++)
      deleted.add(i * 7);
    final int[] old = new int[500];
    for (int i = 0; i < old.length; i++) {
      int j;
      do
        j = r.nextInt(n);
      while (deleted.contains(j));
      old[i] = j;
    }
    for (final int j : deleted)
      db.transaction(() -> db.lookupByRID(rids[j], true).delete());
    for (int j = n; j < n + m; j++) {
      final int fj = j;
      db.transaction(() -> rids[fj] = db.newDocument("V").set("id", (long) fj).set("emb", vec(fj)).save().getIdentity());
    }
    System.out.println((d > 0 ? "deleted " + d + " older records, then " : "") + "inserted " + m + " records, one per transaction: " + stats());

    int recentFound = 0, oldFound = 0;
    wrongDistance = 0;
    for (int j = n; j < n + m; j++)
      recentFound += found(j, rids[j]) ? 1 : 0;
    for (final int j : old)
      oldFound += found(j, rids[j]) ? 1 : 0;
    System.out.println("before COMPACT INDEX: recent records found " + recentFound + " of " + m + ", older records found " + oldFound + " of 500, hits at a distance that is not their own "
        + wrongDistance + "; " + stats());

    final long[] window = new long[2];
    final Object[] result = new Object[1];
    final Thread compactor = new Thread(() -> {
      window[0] = System.nanoTime();
      try (ResultSet rs = db.command("sql", "COMPACT INDEX `V[emb]`")) {
        result[0] = rs.next().toJSON();
      } catch (final Exception e) {
        result[0] = e;
      }
      window[1] = System.nanoTime();
    });
    compactor.start();
    int passes = 0, passesWithMisses = 0, maxRecentMissing = 0, maxOldMissing = 0;
    long firstMiss = -1, lastMiss = -1;
    final List<String> lines = new ArrayList<>();
    String previous = "";
    while (compactor.isAlive()) {
      final long t = System.nanoTime();
      int recentMissing = 0, oldMissing = 0;
      wrongDistance = 0;
      for (int j = n; j < n + m; j++)
        recentMissing += found(j, rids[j]) ? 0 : 1;
      for (final int j : old)
        oldMissing += found(j, rids[j]) ? 0 : 1;
      passes++;
      if (recentMissing + oldMissing > 0) {
        passesWithMisses++;
        if (firstMiss < 0)
          firstMiss = t;
        lastMiss = t;
        maxRecentMissing = Math.max(maxRecentMissing, recentMissing);
        maxOldMissing = Math.max(maxOldMissing, oldMissing);
      }
      // a line whenever the outcome or the index state changes
      final String now = String.format("recent missing %d of %d, older missing %d of 500, hits at a distance that is not their own %d; %s", recentMissing, m, oldMissing,
          wrongDistance, stats());
      if (!now.equals(previous))
        lines.add(String.format("  pass %d at %+.0f ms: %s", passes, (t - window[0]) / 1e6, now));
      previous = now;
    }
    compactor.join();
    System.out.printf("COMPACT INDEX took %.0f ms: %s%n", (window[1] - window[0]) / 1e6, result[0]);
    System.out.println("during it: " + passes + " search passes, " + passesWithMisses + " with a record not found; most missing in one pass: recent "
        + maxRecentMissing + " of " + m + ", older " + maxOldMissing + " of 500"
        + (firstMiss > 0 ? String.format("; passes with misses started from %+.0f ms to %+.0f ms", (firstMiss - window[0]) / 1e6, (lastMiss - window[0]) / 1e6) : ""));
    lines.forEach(System.out::println);
    recentFound = 0;
    oldFound = 0;
    wrongDistance = 0;
    for (int j = n; j < n + m; j++)
      recentFound += found(j, rids[j]) ? 1 : 0;
    for (final int j : old)
      oldFound += found(j, rids[j]) ? 1 : 0;
    System.out.println("after COMPACT INDEX: recent records found " + recentFound + " of " + m + ", older records found " + oldFound + " of 500, hits at a distance that is not their own "
        + wrongDistance + "; " + stats());
    // verdict added for the 26.11.1 pre-release regression check of #9241 (the filed repro above is unchanged)
    final String verdict = passes == 0 ? "INCONCLUSIVE" : (passesWithMisses > 0 || recentFound < m || oldFound < 500) ? "REGRESSED" : "FIX-HOLDS";
    System.out.println("RESULT E08 " + (verdict.equals("REGRESSED") ? "REPRODUCED" : verdict.equals("FIX-HOLDS") ? "NOT-REPRODUCED" : "INCONCLUSIVE") + " " + verdict + " mode=" + mode
        + " engine=" + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + ") jdk=" + System.getProperty("java.version")
        + " passes=" + passes + " passes_with_a_record_not_found=" + passesWithMisses + " most_recent_missing=" + maxRecentMissing + " most_older_missing=" + maxOldMissing
        + " after_compaction_found=" + recentFound + "/" + m + "+" + oldFound + "/500");
    db.close();
    System.exit(verdict.equals("INCONCLUSIVE") ? 3 : 0);
  }
}
