Parse time (`analyze` only, laptop numbers, one run) of `SELECT tags[0,1,...,N-1] AS x FROM T` against N, next to the same N numbers as an array literal (`SELECT [..]`) and as an IN list: the first column grows by about 4x per doubling of N, the other two stay at tens of milliseconds (table in the output).

## Repro

One Java file against the engine API (`Database`, `database.query(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import java.util.*;

/**
 * SQL: parse time of a statement with a multi-value array selector, tags[0,1,2,...,N-1], against N, next to the same N numbers in an array literal and in an IN list.
 * Times are laptop numbers, compared within one run (ms, parse only, every statement distinct so that the statement cache is not hit).
 */
public class MultiSelectorScaling {
  static String nums(int n, int offset) { StringBuilder sb = new StringBuilder(); for (int i = 0; i < n; i++) { if (i > 0) sb.append(','); sb.append(i + offset); } return sb.toString(); }

  static long parse(Database db, String sql) {
    long t0 = System.nanoTime();
    db.getQueryEngine("sql").analyze(sql);
    return (System.nanoTime() - t0) / 1_000_000;
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    try (Database db = f.create()) {
      System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
      db.command("sql", "CREATE DOCUMENT TYPE T");
      for (int i = 0; i < 20; i++) parse(db, "SELECT tags[" + nums(500, i) + "] AS x FROM T"); // warm-up
      System.out.println("N        chars   tags[0..N-1] ms   [0..N-1] literal ms   id IN [0..N-1] ms");
      for (int n : new int[] {2500, 5000, 10000, 20000}) {
        long m = parse(db, "SELECT tags[" + nums(n, 0) + "] AS x FROM T");
        long l = parse(db, "SELECT [" + nums(n, 1) + "] AS x FROM T");
        long in = parse(db, "SELECT FROM T WHERE id IN [" + nums(n, 2) + "]");
        System.out.printf("%-8d %-7d %12d %20d %20d%n", n, nums(n, 0).length() + 22, m, l, in);
      }
    }
  }
}
```

## Saved output

Runs were done in a container (`eclipse-temurin:25-jdk` with `-XX:+UseCompactObjectHeaders`, and `eclipse-temurin:21-jdk`), `-Xmx4g`, on the laptop.

### Output on main `cecb369df9` (engine build stamp `04bb03ebec`), Temurin 25

```
version 26.10.1-SNAPSHOT build 04bb03ebec07fce19101595d65ca1e3bdf516755 java 25.0.4
N        chars   tags[0..N-1] ms   [0..N-1] literal ms   id IN [0..N-1] ms
2500     11411            514                   42                   39
5000     23911           1236                   17                   16
10000    48911           4830                   46                   26
20000    108911         22413                   36                   35
```

The other five runs, compared with that output after dropping the version line, the `[stderr]` lines and the timings (`diff` of the normalised text):

| build | JDK | vs. main `cecb369df9` Temurin 25 |
|---|---|---|
| main `417314c18d` (2026-09-17) | 25 | identical |
| main `417314c18d` (2026-09-17) | 21 | identical |
| main `cecb369df9` (engine build stamp `04bb03ebec`, 2026-10-02) | 21 | identical |
| release 26.9.1 (2026-09-03) | 25 | identical |
| release 26.9.1 (2026-09-03) | 21 | identical |

## The same table in every run (parse ms, laptop numbers; columns: tags[..] selector at N = 2,500 / 5,000 / 10,000 / 20,000, then the array literal and the IN list at N = 20,000)

| build | JDK | selector 2,500 | 5,000 | 10,000 | 20,000 | literal 20,000 | IN list 20,000 |
|---|---|---|---|---|---|---|---|
| main `417314c18d` (2026-09-17) | 25 | 238 | 835 | 3429 | 14870 | 36 | 37 |
| main `417314c18d` (2026-09-17) | 21 | 467 | 1075 | 3830 | 16074 | 35 | 34 |
| main `cecb369df9` (engine build stamp `04bb03ebec`, 2026-10-02) | 25 | 514 | 1236 | 4830 | 22413 | 36 | 35 |
| main `cecb369df9` (engine build stamp `04bb03ebec`, 2026-10-02) | 21 | 266 | 1011 | 3863 | 15681 | 64 | 33 |
| release 26.9.1 (2026-09-03) | 25 | 448 | 1274 | 4673 | 20714 | 89 | 54 |
| release 26.9.1 (2026-09-03) | 21 | 556 | 1242 | 3795 | 17337 | 37 | 34 |

The same behavior prints on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12; the parse times of the selector there were 223, 870, 3457, and 14286 ms for N = 2,500, 5,000, 10,000, and 20,000 (JDK 25), and 38 and 18 ms for the array literal and the IN list at N = 20,000.

## Cause

`SQLASTBuilder.visitArrayMultiSelector` loops with `i < ctx.expression().size()` and calls `ctx.expression(i)` (and `ctx.rid(i)`, `ctx.inputParameter(i)`) inside the loop ([SQLASTBuilder.java#L8059-L8075](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/antlr/SQLASTBuilder.java#L8059-L8075)). `ArrayMultiSelectorContext.expression()` is the generated accessor over the children of the context. The watchdog stack of the hang ends in it, consistent with the quadratic growth in the table: `ParserRuleContext.getRuleContexts` called from `SQLParser$ArrayMultiSelectorContext.expression` called from `SQLASTBuilder.visitArrayMultiSelector:8065`. I did not try a fix. A scan of 19 SQL and 20 openCypher statement shapes with 1,000 to 16,000 repeated elements (columns, function arguments, IN lists, literals, CASE branches, OR/AND terms, ORDER BY / GROUP BY columns, SET assignments, INSERT rows, modifiers, and others) flagged only this shape (time ratio of 16,000 to 8,000 elements of 4.5, 16 s at 16,000; the next highest ratio above 300 ms was 2.7).

## Expected

Linear time in the number of elements, as for the array literal and the IN list.

## Related

No issue found (tracker searches for 'array selector', 'multi-value selector', 'quadratic parse', 'O(n^2) parser', 'slow parse large statement', 'ANTLR slow'; #7896 (closed) is a column name of a parenthesised projection, unrelated).
