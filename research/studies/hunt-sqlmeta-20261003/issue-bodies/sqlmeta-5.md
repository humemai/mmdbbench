On a type with a FLOAT property `x` and `CREATE INDEX ON F (x) NOTUNIQUE`, one transaction that inserts a record with `0f` and a record with `-0f` commits, and `DELETE FROM F` in another transaction then fails at commit: a `TransactionException` caused by `NegativeArraySizeException: -16777216` thrown from `LSMTreeIndexAbstract.readEntryValues` while `LSMTreeIndexMutable.internalRemove` removes an index entry, and both records stay (`DELETE FROM FI: TransactionException caused by java.lang.NegativeArraySizeException: -16777216; records left: 2`). The same two values in a DOUBLE property (`DELETE FROM DI: ok; records left: 0`) and in a FLOAT property without an index (`DELETE FROM FN: ok; records left: 0`) delete without error. In `internalRemove` the entry is read from a position that `lookupInPage` returned ([LSMTreeIndexMutable.java#L573-L580](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/index/lsm/LSMTreeIndexMutable.java#L573-L580)), and `readEntryValues` takes the number of RIDs from the first bytes there ([LSMTreeIndexAbstract.java#L779-L785](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/index/lsm/LSMTreeIndexAbstract.java#L779-L785)); the count it read is negative, so the position is not the start of an entry.

A `git bisect` over the first-parent history between `417314c18` and `cecb369df9`, building the engine at each step, ends on the merge of #8968 (`# first bad commit: [cecb369df9f1ec0068a9143bef546a3d6f3e92ad] Merge pull request #8968 from ArcadeData/fix/8920-8919-8918-8958`; the nine commits it built before that print `DELETE FROM FI: ok`). A second bisect over the six commits of that pull request ends on its first commit (`# first bad commit: [1bf5a501e6d92de2cdb007a415fe7f3d6740dec3] fix: parent-type vector search covers sub-types, Cypher index walks tolerate concurrent DDL, signed zero and FLOAT range bounds agree between index and scan`), and the final repro below, run on the engine built at each commit, gives the same split: `2f5a662989 ArcadeDB 26.10.1-SNAPSHOT (47288d44e00a98e06ff31430cc923ba624ed9c49), Java 25.0. ::   FLOAT  0 and -0 indexed   DELETE FROM FI: ok; records left: 0` (the parent of that commit, the merge of #8964), `1bf5a501e6 ArcadeDB 26.10.1-SNAPSHOT (1bf5a501e6d92de2cdb007a415fe7f3d6740dec3), Java 25.0. ::   FLOAT  0 and -0 indexed   DELETE FROM FI: TransactionException caused by java.lang.NegativeArraySizeException: -16777216; records left: 2`, and `cd1efcd3b1`, the other parent of the merge, deletes without error. That commit makes the key comparator treat `-0.0` as `0.0` ([BinaryComparator.java#L818-L825](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/BinaryComparator.java#L818-L825)), rewrites a zero key to the positive spelling for the bytes an index hashes ([BinaryComparator.java#L913-L929](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/BinaryComparator.java#L913-L929); the LSM index applies it to the hash only and, in its own words, "the bytes written into a page are untouched", [LSMTreeIndexAbstract.java#L1075-L1094](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/index/lsm/LSMTreeIndexAbstract.java#L1075-L1094)), and makes the key equality and hash of the transaction's index operations ignore the sign of a zero ([IndexKeyEquality.java#L72-L79](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/index/IndexKeyEquality.java#L72-L79) and [L95-L102](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/index/IndexKeyEquality.java#L95-L102)), so a page can hold the two spellings of one key. I did not trace why a FLOAT fails where a DOUBLE does not.

The closest issues are #8920 (closed, ours: the signed zero split that the commit fixes) and #8972 (open, ours): an LSM index on a DECIMAL where one number written with two scales makes `internalRemove` fail at commit and lookups read at the wrong offset, which is the same failing function; I found no issue for a FLOAT. An open pull request, #8980 (for #8972), changes `LSMTreeIndexMutable` and `LSMTreeIndexAbstract`; its head `fd91b9954e` does not contain the merge of #8968, so I could not tell whether it affects this repro.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp 'lib/*' -d cls FloatSignedZeroDelete.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' FloatSignedZeroDelete ./db
```

```java
import com.arcadedb.database.*;

public class FloatSignedZeroDelete {
  static void run(Database db, String type, String propType, boolean index) {
    db.command("sql", "CREATE DOCUMENT TYPE " + type).close();
    db.command("sql", "CREATE PROPERTY " + type + ".x " + propType).close();
    if (index) db.command("sql", "CREATE INDEX ON " + type + " (x) NOTUNIQUE").close();
    db.transaction(() -> {
      if (propType.equals("FLOAT")) { db.newDocument(type).set("x", 0f).save(); db.newDocument(type).set("x", -0f).save(); }
      else { db.newDocument(type).set("x", 0.0).save(); db.newDocument(type).set("x", -0.0).save(); }
    });
    String result;
    StackTraceElement[] top = null;
    try {
      db.transaction(() -> db.command("sql", "DELETE FROM " + type).close());
      result = "ok";
    } catch (Exception e) {
      Throwable c = e;
      while (c.getCause() != null) c = c.getCause();
      result = e.getClass().getSimpleName() + " caused by " + c;
      top = c.getStackTrace();
    }
    long left;
    try (var rs = db.query("sql", "SELECT count(*) AS n FROM " + type)) { left = ((Number) rs.next().getProperty("n")).longValue(); }
    System.out.printf("  %-6s %-8s %-9s DELETE FROM %s: %s; records left: %d%n", propType, "0 and -0", index ? "indexed" : "no index", type, result, left);
    if (top != null) for (int i = 0; i < 3; i++) System.out.println("      at " + top[i]);
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      run(db, "FI", "FLOAT", true);
      run(db, "DI", "DOUBLE", true);
      run(db, "FN", "FLOAT", false);
    }
  }
}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
  FLOAT  0 and -0 indexed   DELETE FROM FI: TransactionException caused by java.lang.NegativeArraySizeException: -16777216; records left: 2
      at com.arcadedb.index.lsm.LSMTreeIndexAbstract.readEntryValues(LSMTreeIndexAbstract.java:782)
      at com.arcadedb.index.lsm.LSMTreeIndexMutable.internalRemove(LSMTreeIndexMutable.java:580)
      at com.arcadedb.index.lsm.LSMTreeIndexMutable.remove(LSMTreeIndexMutable.java:203)
  DOUBLE 0 and -0 indexed   DELETE FROM DI: ok; records left: 0
  FLOAT  0 and -0 no index  DELETE FROM FN: ok; records left: 0
```

**Versions affected:** main `417314c18` (2026-09-17) and 26.9.1, each on Temurin 25 and 21, delete both records: `DELETE FROM FI: ok; records left: 0` and `DELETE FROM FI: ok; records left: 0`. Main is affected from the first commit of #8968 (`1bf5a501e6`, 2026-10-02). The same lines print on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.

**Expected:** `DELETE FROM F` commits and leaves no record, as it does for the DOUBLE property and as it did before #8968.
