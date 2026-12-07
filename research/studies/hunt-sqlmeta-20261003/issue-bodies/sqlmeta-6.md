On a type `H(id INTEGER, b BOOLEAN)` with `CREATE INDEX ON H (b) NOTUNIQUE_HASH`, a loop that runs `DELETE FROM H` and then inserts 5 to 60 records with a random `b`, in two transactions, eventually reaches a state in which `SELECT count(*) FROM H WHERE b = true` throws. With `Random(1)`, the loop fails at cycle 2154 on main: `Random(1): cycle 2154, WHERE b = true threw java.lang.IllegalArgumentException: newPosition > limit: (20 > 19)`. Only that key is affected: in the same run `WHERE b = false` counts 22 records and the unfiltered count is 41 of 41 (`WHERE b = false counts 22, no WHERE counts 41 of 41 rows`). After `DELETE FROM H` and three new records the same lookup works again (`after DELETE FROM H and 3 new rows WHERE b = true counts 3`). Four of the six seeds fail within 3000 cycles on main (cycles 2154, 2616, 1806, and 1215 for `Random(1)` to `Random(4)`).

The exception comes from `Binary.slice` ([Binary.java#L697-L706](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/database/Binary.java#L697-L706)), called by `readCompressedRID`, which asks the page for a 20 byte view at the offset of each RID of the entry, "max ~20 bytes for 2 varInts" ([HashIndexBucket.java#L2042-L2048](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/index/hash/HashIndexBucket.java#L2042-L2048)); `(20 > 19)` says that 19 bytes were left in the page buffer after that offset. A RID that close to the end of the page cannot be read with a fixed 20 byte window. The page can get there because a grown entry is written at the end of the used area and the old entry stays as dead space, and the page is compacted only when the next entry does not fit ([HashIndexBucket.java#L1615-L1645](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/index/hash/HashIndexBucket.java#L1615-L1645)), so an entry can end a few bytes before the slot directory at the end of the page. That is a reading of the code and the exception text; I did not inspect the page.

This is not new in main: 26.9.1 and `417314c18` fail the same way, with `(20 > 18)`, for `Random(6)` (below), and not for `Random(1)` to `Random(4)` within 3000 cycles, so the cycle at which a given history reaches it differs between versions. The closest issues are #8829 (closed, ours: deleting records from a `NOTUNIQUE_HASH` index failed at commit when a key held a few dozen records, fixed in #8831 by rewriting a shortened entry in place), and #8983 (open, ours: `NOTUNIQUE_HASH` applies a key change twice); neither reports a lookup that throws.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp 'lib/*' -d cls HashLookupAfterDeleteInsertCycles.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' HashLookupAfterDeleteInsertCycles ./db
```

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

public class HashLookupAfterDeleteInsertCycles {
  static long count(Database db, String where) {
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM H" + where)) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final int maxCycles = 3000;
    for (int seed = 1; seed <= 6; seed++) {
      try (Database db = new DatabaseFactory(args[0] + "-" + seed).create()) {
        db.command("sql", "CREATE DOCUMENT TYPE H").close();
        db.command("sql", "CREATE PROPERTY H.id INTEGER").close();
        db.command("sql", "CREATE PROPERTY H.b BOOLEAN").close();
        db.command("sql", "CREATE INDEX ON H (b) NOTUNIQUE_HASH").close();
        final Random random = new Random(seed);
        String failure = null;
        int cycle = 0;
        while (cycle < maxCycles && failure == null) {
          cycle++;
          db.transaction(() -> db.command("sql", "DELETE FROM H").close());
          final int rows = 5 + random.nextInt(56);
          final int[] trues = { 0 };
          db.transaction(() -> {
            for (int i = 0; i < rows; i++) {
              final boolean b = random.nextBoolean();
              if (b) trues[0]++;
              db.newDocument("H").set("id", i, "b", b).save();
            }
          });
          try {
            final long found = count(db, " WHERE b = true");
            if (found != trues[0]) failure = "WHERE b = true counted " + found + " of " + trues[0];
          } catch (Exception e) {
            Throwable cause = e;
            while (cause.getCause() != null) cause = cause.getCause();
            failure = "WHERE b = true threw " + cause + "; WHERE b = false counts " + count(db, " WHERE b = false") + ", no WHERE counts " + count(db, "")
                + " of " + rows + " rows";
          }
        }
        String after = "";
        if (failure != null) {
          db.transaction(() -> db.command("sql", "DELETE FROM H").close());
          db.transaction(() -> {
            for (int i = 0; i < 3; i++) db.newDocument("H").set("id", i, "b", true).save();
          });
          after = "; after DELETE FROM H and 3 new rows WHERE b = true counts " + count(db, " WHERE b = true");
        }
        System.out.println("Random(" + seed + "): " + (failure == null ? "no failure in " + maxCycles + " cycles" : "cycle " + cycle + ", " + failure + after));
      }
    }
  }
}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
Random(1): cycle 2154, WHERE b = true threw java.lang.IllegalArgumentException: newPosition > limit: (20 > 19); WHERE b = false counts 22, no WHERE counts 41 of 41 rows; after DELETE FROM H and 3 new rows WHERE b = true counts 3
Random(2): cycle 2616, WHERE b = true threw java.lang.IllegalArgumentException: newPosition > limit: (20 > 19); WHERE b = false counts 10, no WHERE counts 32 of 32 rows; after DELETE FROM H and 3 new rows WHERE b = true counts 3
Random(3): cycle 1806, WHERE b = true threw java.lang.IllegalArgumentException: newPosition > limit: (20 > 19); WHERE b = false counts 8, no WHERE counts 16 of 16 rows; after DELETE FROM H and 3 new rows WHERE b = true counts 3
Random(4): cycle 1215, WHERE b = true threw java.lang.IllegalArgumentException: newPosition > limit: (20 > 19); WHERE b = false counts 27, no WHERE counts 53 of 53 rows; after DELETE FROM H and 3 new rows WHERE b = true counts 3
Random(5): no failure in 3000 cycles
Random(6): no failure in 3000 cycles
```

**Versions affected:** main `417314c18` (2026-09-17) and 26.9.1 print identical lines on Temurin 25 and 21. On both, only `Random(6)` fails: `Random(6): cycle 647, WHERE b = true threw java.lang.IllegalArgumentException: newPosition > limit: (20 > 18)`, and `Random(1)` to `Random(5)` print `no failure in 3000 cycles`. On main it is the other way round: `Random(1)` to `Random(4)` fail and `Random(5)` and `Random(6)` print `no failure in 3000 cycles`. The same lines print on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.

**Expected:** a lookup returns the records whatever the history of the index, and a `NOTUNIQUE_HASH` index read does not depend on how close an entry lies to the end of its page. A view limited to the bytes left in the page would avoid this exception (I have not tried it).
