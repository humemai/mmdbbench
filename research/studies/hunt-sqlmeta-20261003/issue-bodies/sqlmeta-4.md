A scan answers `x IN (..., null)` with three-valued logic: a record whose `x` is null gets UNKNOWN, which is not returned, and `InCondition` documents it ("(UNKNOWN) when the left value is null or no match was found but the right collection contains a null element", [InCondition.java#L261-L268](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/InCondition.java#L261-L268)). Through an index that holds null keys, the index step expands the list or the subquery result into one lookup per element, and the lookup of the null element finds the records whose `x` is null. The type `I` below has an index with `NULL_STRATEGY INDEX`, `C` has a composite index on `(x, z)` with the default `NULL_STRATEGY SKIP` (which still holds a record whose first property is null and a later one is not, #8978), and `S` has no index; all three hold the records (id, x, z) = (1, 1, 5), (2, 2, 5), and (3, null, 5), and `Src` holds x = 1 and x = null. `x IN ?` (I `[3, 1]`, C `[3, 1]`, S `[1]`) with the list `[1, null]` and `x IN (SELECT x FROM Src)` (I `[3, 1]`, C `[3, 1]`, S `[1]`) return record 3 through the two indexes and not on `S`. The same record is also in `(x IN ?) IS NULL` (I `[2, 3]`, C `[2, 3]`, S `[2, 3]`), so `x IN ?`, `NOT (x IN ?)` (`NOT (x IN ?)` (I `[]`, C `[]`, S `[]`)), and `(x IN ?) IS NULL` no longer partition the type: record 3 is in two of them. The literal list returns the right rows on all three (`x IN [1, null]` (I `[1]`, C `[1]`, S `[1]`)), because it is planned as a scan: `WHERE x IN [1, null]   + FETCH FROM TYPE I WITH FILTER ()`, against `WHERE x IN ?           + FETCH FROM INDEX I[x] ()` for the parameter.

`InCondition.isIndexAware` accepts any `IN` whose right side is early calculated or a parameter ([InCondition.java#L466-L473](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/InCondition.java#L466-L473)), whatever the elements are. `FetchFromIndexStep` expands a multi-value key into one lookup per element, unwrapping the rows of a subquery ([FetchFromIndexStep.java#L726-L752](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/FetchFromIndexStep.java#L726-L752)), and `init` skips a null bound only when the condition is a range ([FetchFromIndexStep.java#L534-L538](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/FetchFromIndexStep.java#L534-L538), the comment cites #8812); an equality or `IN` seek with a null key goes to `seeks.add` ([L545](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/FetchFromIndexStep.java#L545)) and finds the null entries. The same file already treats null keys as entries of a composite `SKIP` index and of an `INDEX` one, for ranges ([L557-L561](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/FetchFromIndexStep.java#L557-L561)).

The closest issues are #8833 (closed: a range with only an upper bound on a `NULL_STRATEGY INDEX` index returned the null records, the same cause for ranges), #8978 (closed: composite `SKIP` indexes and a leading null), and #8979 and #4591 (closed: three-valued `IN` and `NOT IN` in a scan). I found no issue for `IN` with a null element through an index.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp 'lib/*' -d cls InNullThroughIndex.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' InNullThroughIndex ./db
```

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

public class InNullThroughIndex {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      // I: index with NULL_STRATEGY INDEX, C: composite index with the default NULL_STRATEGY SKIP, S: no index, Src: the subquery source
      for (String t : new String[] { "I", "C", "S", "Src" }) {
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".x INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".z INTEGER");
      }
      db.command("sql", "CREATE INDEX ON I (x) NOTUNIQUE NULL_STRATEGY INDEX");
      db.command("sql", "CREATE INDEX ON C (x, z) NOTUNIQUE");
      db.transaction(() -> {
        for (String t : new String[] { "I", "C", "S" }) {
          db.newDocument(t).set("id", 1, "x", 1, "z", 5).save();
          db.newDocument(t).set("id", 2, "x", 2, "z", 5).save();
          db.newDocument(t).set("id", 3, "x", null, "z", 5).save();
        }
        db.newDocument("Src").set("id", 1, "x", 1).save();
        db.newDocument("Src").set("id", 2, "x", null).save();
      });
      System.out.println("every type holds (id, x, z) = (1, 1, 5), (2, 2, 5), (3, null, 5); Src holds x = 1 and x = null");
      final Object[][] queries = { //
          { "x IN [1, null]" }, { "x IN ?", Arrays.asList(1, null) }, { "x IN (SELECT x FROM Src)" }, //
          { "(x IN ?) IS NULL", Arrays.asList(1, null) }, { "NOT (x IN ?)", Arrays.asList(1, null) }, { "x IN [1, 2]" } };
      for (Object[] q : queries) {
        final Object[] params = Arrays.copyOfRange(q, 1, q.length);
        final StringBuilder sb = new StringBuilder();
        for (String t : new String[] { "I", "C", "S" })
          try (ResultSet rs = db.query("sql", "SELECT id FROM " + t + " WHERE " + q[0], params)) {
            final List<Object> ids = new ArrayList<>();
            rs.forEachRemaining(r -> ids.add(r.getProperty("id")));
            sb.append(String.format("%s %-9s ", t, ids));
          }
        System.out.printf("  WHERE %-26s %s%n", q[0] + (params.length > 0 ? "  ? = " + params[0] : ""), sb);
      }
      System.out.println("first line of the plan on I:");
      for (Object[] q : new Object[][] { { "x IN [1, null]" }, { "x IN ?", Arrays.asList(1, null) } })
        try (ResultSet rs = db.query("sql", "EXPLAIN SELECT id FROM I WHERE " + q[0], Arrays.copyOfRange(q, 1, q.length))) {
          System.out.printf("  WHERE %-16s %s%n", q[0], rs.next().<String>getProperty("executionPlanAsString").split("\n")[0]);
        }
    }
  }
}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
every type holds (id, x, z) = (1, 1, 5), (2, 2, 5), (3, null, 5); Src holds x = 1 and x = null
  WHERE x IN [1, null]             I [1]       C [1]       S [1]
  WHERE x IN ?  ? = [1, null]      I [3, 1]    C [3, 1]    S [1]
  WHERE x IN (SELECT x FROM Src)   I [3, 1]    C [3, 1]    S [1]
  WHERE (x IN ?) IS NULL  ? = [1, null] I [2, 3]    C [2, 3]    S [2, 3]
  WHERE NOT (x IN ?)  ? = [1, null] I []        C []        S []
  WHERE x IN [1, 2]                I [1, 2]    C [1, 2]    S [1, 2]
first line of the plan on I:
  WHERE x IN [1, null]   + FETCH FROM TYPE I WITH FILTER ()
  WHERE x IN ?           + FETCH FROM INDEX I[x] ()
```

**Versions affected:** main `417314c18` (2026-09-17) and 26.9.1, each on Temurin 25 and 21, print the same lines apart from the version line, including `x IN ?` (I `[3, 1]`, C `[3, 1]`, S `[1]`) and `x IN (SELECT x FROM Src)` (I `[3, 1]`, C `[3, 1]`, S `[1]`). The same lines print on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.

**Expected:** a null element of the list, or null in the subquery result, matches no record, as in the scan: `x IN ?` and `x IN (SELECT x FROM Src)` return only record 1 on `I` and `C` as they do on `S`, and `(x IN ?) IS NULL` is the only one of the three that returns the null record. The index step can skip a null key of an equality or `IN` seek as it already does for a range.
