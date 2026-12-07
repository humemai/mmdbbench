// Deterministic repro for ArcadeData/arcadedb-python#409 (the order is fixed by hand, so there is no race to win).
// One commit is split by hand between its two phases (TransactionContext.commit1stPhase then commit2ndPhase, both public: the Raft path drives them
// the same way), a vector-graph rebuild runs in between on another thread, then the vector is searched for. No race to win: the order is fixed.
//
// Expected on 26.11.1 (a3a5d12457): the search after commit2ndPhase does not return the vector (hypothesis, from the code: the rebuild takes its id
// snapshot after the replay handed the id out, reads only published pages, trims the delta buffer below the snapshot). A later buildVectorGraphNow()
// finds it again. With the head of ArcadeData/arcadedb#12087 (de3fd1ac10) the search must return it.
//
// Run (classpath: the engine jars of the release, e.g. ~/build-scratch/repro409/lib-rel/*; JDK 21 or 25):
//   java -cp '$BUILD_SCRATCH/repro409/lib-rel/*' PhaseSplitRepro.java $BUILD_SCRATCH/pr409/tmp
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
import com.arcadedb.schema.Schema;
import com.arcadedb.schema.TypeLSMVectorIndexBuilder;
import com.arcadedb.serializer.json.JSONObject;
import com.arcadedb.utility.Pair;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

public class PhaseSplitRepro {
  static final int DIM = 8, BASE = 300, K = 5, EF = 400;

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

  /** The vids the search returns, nearest first (the binding's search: findNeighborsFromVector, hits loaded by RID). */
  static List<Integer> search(final Database db, final List<LSMVectorIndex> subs, final int vid) {
    final List<Integer> out = new ArrayList<>();
    for (final LSMVectorIndex lsm : subs) {
      try {
        for (final Pair<RID, Float> p : lsm.findNeighborsFromVector(vec(vid), K, EF)) {
          final Record r = db.lookupByRID(p.getFirst(), true);
          out.add(((Number) ((Document) r.asDocument()).get("vid")).intValue());
        }
      } catch (final Exception e) {
        out.add(-1); // a search that throws (RecordNotFoundException on an RID whose record is not readable yet) is a miss too
        System.out.println("  search threw " + e);
      }
    }
    return out;
  }

  public static void main(final String[] args) throws Exception {
    final Path dir = Files.createTempDirectory(Path.of(args[0]), "phasesplit-");
    final Database db = new DatabaseFactory(dir.resolve("db").toString()).create();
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

      int misses = 0;
      for (int round = 0; round < 5; round++) {
        final int vid = BASE + round;
        db.begin();
        db.command("sql", "INSERT INTO Doc SET vid = ?, embedding = ?", vid, vec(vid));
        final TransactionContext tx = ((DatabaseInternal) db).getTransaction();
        final TransactionContext.TransactionPhase1 phase1 = tx.commit1stPhase(true); // replay done: id, location and delta entry published; pages not
        final Thread rebuild = new Thread(() -> {
          for (final LSMVectorIndex l : subs)
            l.buildVectorGraphNow(); // reads the published pages only, between the two phases
        }, "rebuild-between-phases");
        rebuild.start();
        rebuild.join(30_000);
        final boolean rebuildBlocked = rebuild.isAlive();
        tx.commit2ndPhase(phase1); // pages published, the commit has returned
        if (rebuildBlocked)
          rebuild.join(30_000);
        final List<Integer> after = search(db, subs, vid);
        final boolean found = !after.isEmpty() && after.get(0) == vid;
        System.out.println("round " + round + " vid " + vid + ": rebuildBlockedByInFlightCommit=" + rebuildBlocked + " nearestAfterCommit=" + after
            + (found ? " FOUND" : " MISSED"));
        if (!found) {
          misses++;
          for (final LSMVectorIndex l : subs)
            l.buildVectorGraphNow();
          final List<Integer> healed = search(db, subs, vid);
          System.out.println("   after one more buildVectorGraphNow: " + healed + (!healed.isEmpty() && healed.get(0) == vid ? " FOUND" : " MISSED"));
        }
      }
      System.out.println("TOTALS rounds=5 missed=" + misses);
      System.exit(misses == 0 ? 0 : 1);
    } finally {
      db.drop();
    }
  }
}
