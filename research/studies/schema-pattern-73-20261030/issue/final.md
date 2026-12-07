# SQL `vectorNeighbors` loads the record of every neighbour even when the query projects only `@rid`, so an INT8 index saves page cache through the Java API but not through SQL

## What happens

`SQLFunctionVectorNeighbors` builds one row per neighbour, and to do that it reads the neighbour's record from its bucket (`db.lookupByRID(rid, true)`, `SQLFunctionVectorNeighbors.java` line 379 at `9b171025bb`). The outer query decides afterwards which properties it needs, but the record has already been read. `SELECT @rid FROM (SELECT expand(vectorNeighbors(...)))` therefore costs the same page-cache footprint as reading every record.

I measured it on upstream `main` at `9b171025bb` (the `26.11.1-SNAPSHOT` jars), JDK 25, one `Doc` type with an `ARRAY_OF_FLOATS` embedding of 768 dimensions and 50,000 records, an `LSM_VECTOR` COSINE index with the graph built before closing, k = 10, efSearch = 100, 2000 random queries, a fresh JVM per row, and `PageManager.INSTANCE.getReadCacheRAM()` read after the queries. The table is generated from the run output by `make_table.py`.

| schema | query | page cache after the queries, INT8 (MiB) | quantization NONE (MiB) |
|---|---|---|---|
| inline | Java API `findNeighborsFromVector` (RIDs and distances) | 44.3 | 180.7 |
| inline | Java API, then `lookupByRID` of each result | 217.4 | 180.7 |
| inline | SQL `SELECT @rid FROM (SELECT expand(vectorNeighbors(...)))` | 217.4 | 180.7 |
| inline | SQL `SELECT id FROM (...)` | 217.4 | 180.7 |
| inline | SQL `SELECT id, title, score FROM (...)` | 217.4 | 180.7 |
| split | split schema, Java API search | 45.1 | 181.4 |
| split | split schema, SQL `SELECT @rid FROM (...)` | 218.2 | 181.4 |

With `quantization: INT8` the Java API search (44.3 MiB) is far below quantization `NONE` (180.7 MiB), because the graph walk scores the quantized vectors and never reads a document. Projecting only `@rid` through SQL ends at 217.4 MiB (4.9x the Java API), the same figure as the Java API followed by a `lookupByRID` of each result (217.4 MiB). Selecting `id`, or `id, title, score`, makes no further difference, so the whole difference is the record read in the function, not the projection. With quantization `NONE` every arm reads the documents during the walk anyway, so there is no difference between them.

## Why it matters

A quantized index (INT8, BINARY, PRODUCT) saves page touches only when the k result records are not read: the quantized vectors are small, and the fp32 documents that hold the embedding are what fills the page cache. A user who runs the search through SQL, gets none of the saving and no way to ask for it. A `SELECT @rid` query is the shape a caller uses when the application keeps the entity fields elsewhere. I also tried keeping the fields in a separate type linked to an `Emb` type that holds only the embedding. That does not help, because the `Emb` record itself still holds the fp32 embedding and the function still reads it (split rows in the table).

## Where in the code

`engine/src/main/java/com/arcadedb/function/sql/vector/SQLFunctionVectorNeighbors.java`, in the loop that turns the sorted `allNeighbors` into the result list (around lines 355 to 411): for each neighbour `record = (Document) db.lookupByRID(rid, true);` (line 379), then `result.add(new ScoredRecordRow(record, "distance", distance));` (line 408). `lookupByRID(rid, true)` in `LocalDatabase` (line 1188) calls `bucket.getRecord(rid)` and copies the content of the record, so the data page of the record, with its embedding, enters the page cache. `ScoredRecordRow` already reads the properties of its record on demand (#10129, #10898), and `@rid` and `@type` do not need the content, but its constructor takes a loaded `Document`.

## Suggested direction

Make the load lazy in the same way #10129 made the property copy lazy: let `ScoredRecordRow` hold the `RID` (and the type from the bucket id, which `lookupByRID(rid, false)` resolves without reading content under the default isolation; under `REPEATABLE_READ` it loads the content anyway, so that case needs its own handling) and load the record on the first property read, so a query that projects only `@rid` and the score never reads it. The one thing the eager load does today besides providing the record is the stale-entry check (`RecordNotFoundException` skips the row, issues #3717 and #9368, and the `groupBy` path needs the record anyway). A lazy row has to keep that behaviour for rows that are read, and `LocalBucket.existsRecord` is a cheaper test than a full read, but it still reads the size marker on the data page of the record, so it may not save the page by itself; the index could instead answer from its own ordinal map, or the check could be skipped for projections that never read a property, with the row reporting the missing record when a property is read. I have not tried any of these, so I do not know which one keeps the page cache low and the stale-record behaviour at the same time.

## Repro

`RidOnlyPageCache.java` (attached below) builds the `Doc` type and compares `findNeighborsFromVector` with the `@rid`-only SQL query, one fresh JVM per mode.

```
javac -cp 'lib/*' -d out RidOnlyPageCache.java
java -cp 'lib/*:out' RidOnlyPageCache build /tmp/ridonly INT8
java -cp 'lib/*:out' RidOnlyPageCache query /tmp/ridonly api
java -cp 'lib/*:out' RidOnlyPageCache query /tmp/ridonly sql-rid
```

The last two commands print the page cache before and after the queries; the `sql-rid` figure is the one that should stay near the `api` figure.

Run as written above against the `9b171025bb` jars (fresh JVM per step, INT8): JDK 21: `api` 44.3 MiB, `sql-rid` 217.6 MiB after 2000 queries; JDK 25: `api` 44.3 MiB, `sql-rid` 217.4 MiB after 2000 queries.

<details><summary><code>RidOnlyPageCache.java</code></summary>

```java
// Page cache after N queries: Java API findNeighborsFromVector vs SQL "SELECT @rid FROM (SELECT expand(vectorNeighbors(...)))".
// Self-contained against the engine API (arcadedb-engine and its dependencies on the class path).
//   javac -cp 'lib/*' -d out RidOnlyPageCache.java
//   java -cp 'lib/*:out' RidOnlyPageCache build /tmp/ridonly INT8        (once per quantization: NONE | INT8)
//   java -cp 'lib/*:out' RidOnlyPageCache query /tmp/ridonly api         (one fresh JVM per mode: api | sql-rid)
//   java -cp 'lib/*:out' RidOnlyPageCache query /tmp/ridonly sql-rid
// Optional trailing arguments: N (default 50000), DIM (default 768), NQ (default 2000). K = 10, efSearch = 100.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Identifiable;
import com.arcadedb.database.RID;
import com.arcadedb.engine.PageManager;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.utility.Pair;

import java.util.Locale;
import java.util.Random;

public class RidOnlyPageCache {
  static final int K = 10, EF = 100;

  static float[] unit(final Random r, final int dim) {
    final float[] v = new float[dim];
    double s = 0;
    for (int i = 0; i < dim; i++) {
      v[i] = (float) r.nextGaussian();
      s += v[i] * v[i];
    }
    final float n = (float) Math.sqrt(s);
    for (int i = 0; i < dim; i++)
      v[i] /= n;
    return v;
  }

  static void build(final String dir, final String quant, final int n, final int dim) {
    final String meta = "{\"dimensions\": " + dim + ", \"similarity\": \"COSINE\"" + (quant.equals("NONE") ? "" : ", \"quantization\": \"" + quant + "\"") + "}";
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists())
        f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1");
        db.command("sql", "CREATE PROPERTY Doc.id INTEGER");
        db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        final Random r = new Random(7);
        for (int b = 0; b < n; b += 5000) {
          final int s = b;
          db.transaction(() -> {
            for (int i = s; i < Math.min(n, s + 5000); i++)
              db.newDocument("Doc").set("id", i).set("embedding", unit(r, dim)).save();
          });
        }
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + meta);
        for (final IndexInternal i : ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets())
          ((LSMVectorIndex) i).buildVectorGraphNow();
      }
    }
  }

  static void query(final String dir, final String mode, final int dim, final int nq) {
    try (DatabaseFactory f = new DatabaseFactory(dir); Database db = f.open()) {
      final LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()[0];
      final String sql = "SELECT @rid AS r FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, " + K + ", { efSearch: " + EF + " })))";
      final Random q = new Random(99);
      idx.findNeighborsFromVector(unit(q, dim), K, EF); // warm-up: loads the graph; the cache is read after it
      System.out.printf(Locale.ROOT, "before %s page_cache_MiB %.1f%n", mode, PageManager.INSTANCE.getReadCacheRAM() / 1048576.0);
      for (int i = 0; i < nq; i++) {
        final float[] v = unit(q, dim);
        int rows = 0;
        if (mode.equals("api")) {
          for (final Pair<RID, Float> p : idx.findNeighborsFromVector(v, K, EF))
            rows++; // RIDs and distances only, no record is read
        } else {
          try (ResultSet rs = db.query("sql", sql, v)) {
            while (rs.hasNext()) {
              final Object o = rs.next().getProperty("r"); // only the RID is projected
              if (o instanceof Identifiable)
                rows++;
            }
          }
        }
        if (rows != K)
          throw new IllegalStateException("query " + i + " returned " + rows + " rows");
      }
      System.out.printf(Locale.ROOT, "after  %s page_cache_MiB %.1f (%d queries)%n", mode, PageManager.INSTANCE.getReadCacheRAM() / 1048576.0, nq);
    }
  }

  public static void main(final String[] a) {
    final int n = a.length > 3 ? Integer.parseInt(a[3]) : 50000, dim = a.length > 4 ? Integer.parseInt(a[4]) : 768, nq = a.length > 5 ? Integer.parseInt(a[5]) : 2000;
    if (a[0].equals("build"))
      build(a[1], a[2], n, dim);
    else
      query(a[1], a[2], dim, nq);
  }
}
```
</details>
