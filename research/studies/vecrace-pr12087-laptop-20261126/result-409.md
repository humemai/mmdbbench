The new head of ArcadeData/arcadedb#12087 (`3d6fb7ccad`) closes what is left of this race. A build of `main` without it, which already has ArcadeData/arcadedb#11969, no longer misses the committed vector in my repros, but a search can still be handed a record whose commit is not finished, and loading it fails with `RecordNotFoundException`. So I keep the rerun of #463. No action is needed.

**Fixed order, no race to win** (one commit split by hand between its two phases, 5 rounds, the same result on JDK 21 and JDK 25 unless the cell says otherwise):

| engine | a graph rebuild runs between the phases: committed vector missing afterwards | a search runs between the phases: it returns the unfinished record, which fails to load | a search runs between the phases: committed vector missing afterwards |
| --- | --- | --- | --- |
| release 26.11.1 (`a3a5d12457`) | 5 of 5 | 0 of 5 | 5 of 5 |
| `main` at `7298640353`, without the pull request | 0 of 5 | 5 of 5 | 0 of 5 |
| pull request head `3d6fb7ccad` | 0 of 5 | 0 of 5 | 0 of 5 |

On 26.11.1 the search between the phases did not answer while the commit was open (still running after my 30 second wait in 5 of 5 rounds); on the other two engines it answered at once.

**With the race** (4 writers, each searches for its vector right after its commit; JDK 21 and 25 together, 1,000 scenarios and 200,000 committed inserts per engine):

| engine | committed vectors not found | searches that threw `RecordNotFoundException` |
| --- | ---: | ---: |
| release 26.11.1 (`a3a5d12457`) | 165 | 7 |
| `main` at `7298640353`, without the pull request | 0 | 8 |
| pull request head `3d6fb7ccad` | 0 | 0 |

On the same laptop, in the same 1,000 scenarios, 26.11.1 did not find 165 vectors in the search right after their commit (all were found once the writers had ended); `main` missed none. On `main`, each of the 8 failed searches started after its own commit had returned, and its vector was in the database, so the record that failed to load is another one, which I read as another writer's commit in flight.

What I infer for the bindings: with an engine cut from `main` as it was on 2026-11-25, the `N of M committed vectors were not found` failure of `tests/test_vector_read_your_writes.py` should be gone, and the `Record #n:n not found` and `Vector search failed` failures can still happen until that pull request is merged. It is still open. I will run this again on the first `main` build that contains it.

<details>
<summary>Method, per-JDK counts, and the new repro</summary>

My laptop (Core Ultra X9 388H), two E cores, the JVM sees 2 cpus, nice 0, Temurin 21.0.12 and 25.0.5, `-Xmx3g`. The engine jars of `7298640353` and `3d6fb7ccad` were built with `./mvnw -pl engine -am -Dmaven.test.skip=true package` on Temurin 21.0.12; `7298640353` is the merge base of the pull request, so the two builds differ only by its changes. Those two ran interleaved in 10 blocks of 50 scenarios per JDK. The 26.11.1 row is a control that I added after reading the first two, with the same programs and sizes on the published 26.11.1 jars. `Repro.java` and `PhaseSplitRepro.java` are the ones I posted earlier. These counts are not comparable with my earlier ones from another machine under load. The 26.11.1 scenarios took about 21 times as long as those on `main`, so read the race table as yes or no, not as rates.

| engine | JDK | scenarios | scenarios with a failed search | committed vectors not found | search exceptions |
| --- | --- | ---: | ---: | ---: | ---: |
| release 26.11.1 (`a3a5d12457`) | 21.0.12 | 500 | 57 | 76 | 4 |
| release 26.11.1 (`a3a5d12457`) | 25.0.5 | 500 | 72 | 89 | 3 |
| `main` at `7298640353`, without the pull request | 21.0.12 | 500 | 3 | 0 | 3 |
| `main` at `7298640353`, without the pull request | 25.0.5 | 500 | 5 | 0 | 5 |
| pull request head `3d6fb7ccad` | 21.0.12 | 500 | 0 | 0 | 0 |
| pull request head `3d6fb7ccad` | 25.0.5 | 500 | 0 | 0 | 0 |

`PhaseWindowSearchRepro.java`:

```java
// Deterministic companion to PhaseSplitRepro.java for the second half of ArcadeData/arcadedb#11962 (a search between the two commit phases).
// One commit is split by hand: TransactionContext.commit1stPhase, then a search on ANOTHER thread for the vector of the record that is still in
// flight, then commit2ndPhase, then the same search again. No race to win: the order is fixed.
//
// Run (classpath: engine jar and its runtime dependencies): java -cp ... PhaseWindowSearchRepro.java <workdir>
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.DatabaseInternal;
import com.arcadedb.database.Document;
import com.arcadedb.database.RID;
import com.arcadedb.database.Record;
import com.arcadedb.database.TransactionContext;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Schema;
import com.arcadedb.schema.TypeLSMVectorIndexBuilder;
import com.arcadedb.serializer.json.JSONObject;
import com.arcadedb.utility.Pair;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

public class PhaseWindowSearchRepro {
  static final int DIM = 8, BASE = 300, K = 5, EF = 400, ROUNDS = 5;

  static float[] vec(final int i) {
    final Random rnd = new Random(i);
    final float[] v = new float[DIM];
    double n = 0;
    for (int d = 0; d < DIM; d++) {
      v[d] = (float) (rnd.nextDouble() * 2 - 1);
      n += v[d] * v[d];
    }
    n = Math.sqrt(n);
    for (int d = 0; d < DIM; d++)
      v[d] /= n;
    return v;
  }

  /** What one search returned: the RIDs, and for each the vid of the loaded record or the exception of the load. */
  static final class Answer {
    final List<String> rows = new ArrayList<>();
    boolean answeredRid, loadFailed, searchThrew;
    boolean firstIsWanted;
  }

  static Answer search(final Database db, final List<LSMVectorIndex> subs, final int vid, final RID wanted) {
    final Answer a = new Answer();
    for (final LSMVectorIndex lsm : subs) {
      try {
        final List<Pair<RID, Float>> hits = lsm.findNeighborsFromVector(vec(vid), K, EF);
        for (int x = 0; x < hits.size(); x++) {
          final RID rid = hits.get(x).getFirst();
          final boolean isWanted = rid.equals(wanted);
          if (isWanted)
            a.answeredRid = true;
          try {
            final Record r = db.lookupByRID(rid, true);
            a.rows.add(rid + "=vid " + ((Document) r.asDocument()).get("vid"));
            if (x == 0 && isWanted)
              a.firstIsWanted = true;
          } catch (final Exception e) {
            a.loadFailed = true;
            a.rows.add(rid + "=" + e.getClass().getSimpleName());
          }
        }
      } catch (final Exception e) {
        a.searchThrew = true;
        a.rows.add("search threw " + e.getClass().getSimpleName() + ": " + e.getMessage());
      }
    }
    return a;
  }

  public static void main(final String[] args) throws Exception {
    final Path dir = Files.createTempDirectory(Path.of(args[0]), "phasewindow-");
    final Database db = new DatabaseFactory(dir.resolve("db").toString()).create();
    int inFlightAnswered = 0, loadFailed = 0, threw = 0, blocked = 0, missedAfter = 0;
    try {
      db.command("sql", "CREATE VERTEX TYPE Doc");
      db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
      db.begin();
      for (int i = 0; i < BASE; i++)
        db.command("sql", "INSERT INTO Doc SET vid = ?, embedding = ?", i, vec(i));
      db.commit();

      final TypeLSMVectorIndexBuilder b = (TypeLSMVectorIndexBuilder) db.getSchema().buildTypeIndex("Doc", new String[] { "embedding" })
          .withType(Schema.INDEX_TYPE.LSM_VECTOR);
      b.withDimensions(DIM);
      b.withSimilarity("cosine");
      b.withMaxConnections(32);
      b.withBeamWidth(100);
      b.withQuantization("INT8");
      final JSONObject meta = new JSONObject();
      meta.put("addHierarchy", true);
      b.withMetadata(meta);
      final TypeIndex index = b.create();
      final List<LSMVectorIndex> subs = new ArrayList<>();
      for (final IndexInternal s : index.getSubIndexes())
        if (s instanceof LSMVectorIndex l)
          subs.add(l);
      for (final LSMVectorIndex l : subs)
        l.buildVectorGraphNow();

      for (int round = 0; round < ROUNDS; round++) {
        final int vid = BASE + round;
        db.begin();
        final RID rid;
        try (final ResultSet rs = db.command("sql", "INSERT INTO Doc SET vid = ?, embedding = ?", vid, vec(vid))) {
          rid = rs.next().getIdentity().get();
        }
        final TransactionContext tx = ((DatabaseInternal) db).getTransaction();
        final TransactionContext.TransactionPhase1 phase1 = tx.commit1stPhase(true); // index replay done, pages not yet published
        final Answer[] during = new Answer[1];
        final Thread reader = new Thread(() -> during[0] = search(db, subs, vid, rid), "search-between-phases");
        reader.start();
        reader.join(30_000);
        final boolean readerBlocked = reader.isAlive();
        tx.commit2ndPhase(phase1); // pages published, the commit has returned
        if (readerBlocked)
          reader.join(30_000);
        final Answer after = search(db, subs, vid, rid);
        final Answer d = during[0];
        if (readerBlocked)
          blocked++;
        if (d != null && d.answeredRid)
          inFlightAnswered++;
        if (d != null && d.loadFailed)
          loadFailed++;
        if (d != null && d.searchThrew)
          threw++;
        if (!after.firstIsWanted)
          missedAfter++;
        System.out.println("round " + round + " vid " + vid + " rid " + rid + ": searchBlockedByInFlightCommit=" + readerBlocked
            + " duringCommit_answeredInFlightRid=" + (d != null && d.answeredRid) + " duringCommit_loadFailed=" + (d != null && d.loadFailed)
            + " afterCommit_nearestIsTheRecord=" + after.firstIsWanted);
        System.out.println("   during: " + (d == null ? "no answer" : d.rows));
        System.out.println("   after:  " + after.rows);
      }
      System.out.println("TOTALS rounds=" + ROUNDS + " inFlightRidAnswered=" + inFlightAnswered + " loadFailed=" + loadFailed + " searchThrew=" + threw
          + " searchBlocked=" + blocked + " missedAfterCommit=" + missedAfter);
    } finally {
      db.drop();
    }
    System.out.println("DONE");
    Runtime.getRuntime().halt(0);
  }
}
```

</details>
