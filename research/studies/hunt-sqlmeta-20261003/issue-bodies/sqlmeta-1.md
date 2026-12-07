When a WHERE clause has two range conditions on one indexed property, the planner turns the second into the other end of the index range. It takes the first condition only if its bound is a constant or a parameter, but it takes the second without that check, so a bound that reads another property of the same record (`u <= id`), or an expression over one (`u <= w * 100`), is evaluated by the index scan with no record to read it from. With three records and an index on `u`, the index and a scan of an identical type without it answer differently for three queries, written here as query (index answer, scan answer): `u > 9 AND u <= id` (index `[]`, scan `[32]`), `u < 60 AND u > id` (index `[]`, scan `[3, 40]`), and `u > 9 AND u <= w * 100` (index `[]`, scan `[32, 40]`). With the two conditions in the other order they agree: `u <= id AND u > 9` (index `[32]`, scan `[32]`). The plan of the first query has the condition `u > 9 and u <= id` in its `FETCH FROM INDEX I[u]` step and no step that evaluates the WHERE clause again.

The check that is missing is the one the first condition passes: [`BinaryCondition.isIndexAware`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/BinaryCondition.java#L249-L258) requires `right.isEarlyCalculated(...)` before it accepts a condition. The loop that looks for the other end of the range ([SelectExecutionPlanner.java#L5057-L5066](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/SelectExecutionPlanner.java#L5057-L5066)) accepts any condition for which `createRangeWith`, `rangePartnerAllowed`, and `hasLossyDecimalLiteralBound` hold. `createRangeWith` compares the two operators and the left sides only ([BinaryCondition.java#L307-L323](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/BinaryCondition.java#L307-L323)), and `hasLossyDecimalLiteralBound` looks at literal bounds only ([SelectExecutionPlanner.java#L5107-L5128](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/SelectExecutionPlanner.java#L5107-L5128)). The search for the other end continues from the position of the first accepted condition in the same iterator, which is why the order of the two conditions matters. The partner's right side then becomes the key of the range ([resolveKeyFrom and resolveKeyTo](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/BinaryCondition.java#L326-L352)), and `FetchFromIndexStep` evaluates the keys with `execute((Result) null, context)` ([FetchFromIndexStep.java#L513-L522](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/FetchFromIndexStep.java#L513-L522)).

I found no existing issue for it. The closest are #7611 (an indexed range scan started in the middle of the entries that share the lower bound, closed) and #8817 (index range reads inside a transaction, closed); both are wrong range answers through an index, and neither concerns a bound that is another property.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp 'lib/*' -d cls IndexRangePartnerIsColumn.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' IndexRangePartnerIsColumn ./db
```

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

public class IndexRangePartnerIsColumn {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (String t : new String[] { "I", "S" }) {
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".u INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".w INTEGER");
      }
      db.command("sql", "CREATE INDEX ON I (u) NOTUNIQUE");
      db.transaction(() -> {
        for (String t : new String[] { "I", "S" }) {
          db.newDocument(t).set("id", 32, "u", 26, "w", 1).save();
          db.newDocument(t).set("id", 3, "u", 5, "w", 2).save();
          db.newDocument(t).set("id", 40, "u", 50, "w", 3).save();
        }
      });
      System.out.println("rows (id, u, w): (32, 26, 1) (3, 5, 2) (40, 50, 3); an index on I(u), none on S");
      for (String where : new String[] { "u > 9 AND u <= id", "u <= id AND u > 9", "u < 60 AND u > id", "u > 9 AND u <= w * 100" }) {
        final List<Object> idx = new ArrayList<>(), scan = new ArrayList<>();
        for (String t : new String[] { "I", "S" })
          try (ResultSet rs = db.query("sql", "SELECT id FROM " + t + " WHERE " + where + " ORDER BY id")) {
            rs.forEachRemaining(r -> (t.equals("I") ? idx : scan).add(r.getProperty("id")));
          }
        System.out.printf("  WHERE %-24s index %-10s scan %s%n", where, idx, scan);
      }
      try (ResultSet rs = db.query("sql", "EXPLAIN SELECT id FROM I WHERE u > 9 AND u <= id")) {
        System.out.println("plan of the first query on I:");
        for (String line : rs.next().<String>getProperty("executionPlanAsString").split("\n")) System.out.println("  " + line);
      }
    }
  }
}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
rows (id, u, w): (32, 26, 1) (3, 5, 2) (40, 50, 3); an index on I(u), none on S
  WHERE u > 9 AND u <= id        index []         scan [32]
  WHERE u <= id AND u > 9        index [32]       scan [32]
  WHERE u < 60 AND u > id        index []         scan [3, 40]
  WHERE u > 9 AND u <= w * 100   index []         scan [32, 40]
plan of the first query on I:
  + FETCH FROM INDEX I[u] ()
    u > 9 and u <= id
  + EXTRACT VALUE FROM INDEX ENTRY ()
    filtering buckets [1]
  + FILTER ITEMS BY TYPE ()
    I
  + CALCULATE PROJECTIONS ()
    id
```

**Versions affected:** main `417314c18` (2026-09-17) and 26.9.1, each on Temurin 25 and 21, print the same answers for the upper-bound form, `u > 9 AND u <= id` (index `[]`, scan `[32]`), and for `u > 9 AND u <= w * 100` (index `[]`, scan `[32, 40]`). For the lower-bound form they answer differently from main, and also wrongly: `u < 60 AND u > id` (index `[3, 32, 40]`, scan `[3, 40]`) on both versions, which is every record with `u < 60`, as if the other condition were not there, where main returns nothing. The empty answer on main follows from [FetchFromIndexStep.java#L534-L538](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/FetchFromIndexStep.java#L534-L538), which skips a range whose bound evaluates to null (its comment cites #8812); I did not bisect that change. The same lines print on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.

**Expected:** an index changes no answer: `u > 9 AND u <= id` returns 32, `u < 60 AND u > id` returns 3 and 40, and `u > 9 AND u <= w * 100` returns 32 and 40, as the same statements do without the index. The planner can get there by taking the other end of the range only when its bound is early calculated, the rule `isIndexAware` already applies to the first one, and leaving the other condition in the filter.
