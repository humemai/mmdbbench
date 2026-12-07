The parser's guard answers 1,000 nested expression parentheses with `Expression is too deeply nested` (first line of the output). Nesting that is not an expression goes unchecked: `CALL { CALL { ... } }` nested 1,000 deep and `COLLECT { RETURN COLLECT { ... } }` nested 1,000 deep leave `db.query()` with a raw `java.lang.StackOverflowError` (no ArcadeDB exception), and so do pattern parentheses and `EXISTS { ... }` nested 10,000 deep. A chain of 10,000 `WITH n`, `MATCH`, or `OPTIONAL MATCH` clauses is parsed and then overflows while the steps pull from one another (1,000 work). `EXISTS { ... }` nested 1,000 deep is refused by the guard but only after seconds, and the 10,000 case runs for tens of seconds before it overflows (timing column, laptop numbers). The thresholds depend on the thread stack size (the repro uses the JVM default) and on JIT state: in an earlier harness run, in a colder JVM, pattern parentheses overflowed already at 1,000 and `EXISTS` nested 1,000 deep overflowed too; on 26.9.1 with JDK 21 the `EXISTS` 1,000 row of this repro overflows as well (see the difference table).

## Repro

One Java file against the engine API (`Database`, `database.query(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * openCypher: the parser's depth guard (#5851) covers nested expressions and long operator chains. Nested pattern parentheses, nested CALL / EXISTS / COLLECT subqueries
 * and long chains of WITH / MATCH / OPTIONAL MATCH clauses are not covered: a raw StackOverflowError leaves db.query().
 */
public class CypherNestSoe {
  static Database db;
  static String rep(String s, int n) { StringBuilder sb = new StringBuilder(s.length() * n); for (int i = 0; i < n; i++) sb.append(s); return sb.toString(); }

  static void run(String label, String q) {
    long t0 = System.nanoTime();
    String out;
    try (ResultSet rs = db.query("opencypher", q)) { int n = 0; while (rs.hasNext()) { rs.next(); n++; } out = "OK rows=" + n; }
    catch (Throwable t) {
      StringBuilder sb = new StringBuilder();
      for (Throwable c = t; c != null; c = c.getCause()) { sb.append(c.getClass().getName()).append(" [").append(String.valueOf(c.getMessage()).split("\n")[0].replaceAll("(.{70}).*", "$1...")).append("]"); if (c.getCause() == null || c.getCause() == c) break; sb.append(" <- "); }
      out = sb.toString();
    }
    long ms = (System.nanoTime() - t0) / 1_000_000;
    System.out.printf("%-30s chars=%-7d %6d ms  %s%n", label, q.length(), ms, out);
  }

  static String callNest(int d) { String s = "RETURN 1 AS x"; for (int i = 0; i < d; i++) s = "CALL { " + s + " } RETURN x"; return s; }

  public static void main(String[] a) throws Exception {
    // run on a thread with the JVM default stack size (the java launcher main thread has a larger one)
    Thread t = new Thread(null, () -> { try { body(a); } catch (Exception e) { throw new RuntimeException(e); } }, "worker", 0);
    t.start(); t.join();
  }

  static void body(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version") + " thread=" + Thread.currentThread().getName() + " (default stack size)");
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE EDGE TYPE Knows");
    db.transaction(() -> { db.command("sql", "CREATE VERTEX Person SET id = 1").close(); });
    System.out.println("-- parse time");
    run("expression parentheses x1000", "RETURN " + rep("(", 1000) + "1" + rep(")", 1000) + " AS x");
    for (int d : new int[] {100, 1000, 10000}) run("pattern parentheses x" + d, "MATCH " + rep("(", d) + "(n:Person)-[:Knows]->(m)" + rep(")", d) + " RETURN n.id");
    for (int d : new int[] {10, 100, 1000}) run("CALL { CALL { ... x" + d, callNest(d));
    for (int d : new int[] {100, 1000, 10000}) run("EXISTS { ... EXISTS { x" + d, "MATCH (n:Person) WHERE " + rep("EXISTS { MATCH (n) WHERE ", d) + "true" + rep(" }", d) + " RETURN n.id");
    for (int d : new int[] {100, 1000}) run("COLLECT { RETURN COLLECT { x" + d, "RETURN " + rep("COLLECT { RETURN ", d) + "1" + rep(" }", d) + " AS x");
    System.out.println("-- execution time");
    for (int d : new int[] {1000, 10000}) run("WITH n WITH n ... x" + d, "MATCH (n:Person {id: 1}) " + rep("WITH n ", d) + "RETURN n.id");
    for (int d : new int[] {1000, 10000}) run("OPTIONAL MATCH ... x" + d, "MATCH (n:Person {id: 1}) " + rep("OPTIONAL MATCH (n)-[:Knows]->(m) ", d) + "RETURN n.id");
    for (int d : new int[] {1000, 10000}) run("MATCH (n:Person {id: 1}) ... x" + d, rep("MATCH (n:Person {id: 1}) ", d) + "RETURN n.id");
    db.close();
  }
}
```

## Saved output

Runs were done in a container (`eclipse-temurin:25-jdk` with `-XX:+UseCompactObjectHeaders`, and `eclipse-temurin:21-jdk`), `-Xmx4g`, on the laptop.

### Output on main `cecb369df9` (engine build stamp `04bb03ebec`), Temurin 25

```
version 26.10.1-SNAPSHOT build 04bb03ebec07fce19101595d65ca1e3bdf516755 java 25.0.4 thread=worker (default stack size)
-- parse time
expression parentheses x1000   chars=2013       432 ms  com.arcadedb.exception.CommandParsingException [Expression is too deeply nested (parentheses, list/map literals and fu...]
pattern parentheses x100       chars=242        247 ms  com.arcadedb.exception.CommandParsingException [FeatureNotImplemented: nesting a quantified path pattern inside anothe...]
pattern parentheses x1000      chars=2042        97 ms  com.arcadedb.exception.CommandParsingException [FeatureNotImplemented: nesting a quantified path pattern inside anothe...]
pattern parentheses x10000     chars=20042       35 ms  java.lang.StackOverflowError [null]
CALL { CALL { ... x10          chars=193        358 ms  OK rows=1
CALL { CALL { ... x100         chars=1813       221 ms  OK rows=1
CALL { CALL { ... x1000        chars=18013      114 ms  java.lang.StackOverflowError [null]
EXISTS { ... EXISTS { x100     chars=2739      2640 ms  OK rows=1
EXISTS { ... EXISTS { x1000    chars=27039     4979 ms  com.arcadedb.exception.CommandParsingException [Expression is too deeply nested (parentheses, list/map literals and fu...]
EXISTS { ... EXISTS { x10000   chars=270039   29727 ms  java.lang.StackOverflowError [null]
COLLECT { RETURN COLLECT { x100 chars=1913       421 ms  OK rows=1
COLLECT { RETURN COLLECT { x1000 chars=19013     1767 ms  java.lang.StackOverflowError [null]
-- execution time
WITH n WITH n ... x1000        chars=7036       449 ms  OK rows=1
WITH n WITH n ... x10000       chars=70036     1799 ms  java.lang.StackOverflowError [null]
OPTIONAL MATCH ... x1000       chars=33036      248 ms  OK rows=1
OPTIONAL MATCH ... x10000      chars=330036    1167 ms  java.lang.StackOverflowError [null]
MATCH (n:Person {id: 1}) ... x1000 chars=25011      208 ms  OK rows=1
MATCH (n:Person {id: 1}) ... x10000 chars=250011     832 ms  java.lang.StackOverflowError [null]
```

The other five runs, compared with that output after dropping the version line, the `[stderr]` lines and the timings (`diff` of the normalised text):

| build | JDK | vs. main `cecb369df9` Temurin 25 |
|---|---|---|
| main `417314c18d` (2026-09-17) | 25 | identical |
| main `417314c18d` (2026-09-17) | 21 | identical |
| main `cecb369df9` (engine build stamp `04bb03ebec`, 2026-10-02) | 21 | identical |
| release 26.9.1 (2026-09-03) | 25 | identical |
| release 26.9.1 (2026-09-03) | 21 | differs (see below) |

Difference of the older runs (release 26.9.1 Temurin 21) from the main `cecb369df9` Temurin 25 output:

```
@@ -10 +10 @@
-EXISTS { ... EXISTS { x1000    chars=27039 <ms>  com.arcadedb.exception.CommandParsingException [Expression is too deeply nested (parentheses, list/map literals and fu...]
+EXISTS { ... EXISTS { x1000    chars=27039 <ms>  java.lang.StackOverflowError [null]
```

The same behavior prints on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12, with other timings and the same outcomes in every row.

## Cause

`CypherExpressionDepthGuard` counts re-entries of `Cypher25Parser.RULE_expression` only ([CypherExpressionDepthGuard.java#L76](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/opencypher/parser/CypherExpressionDepthGuard.java#L76), Javadoc above it). Pattern parentheses recurse through `pattern` / `parenthesizedPath` / `patternElement`, subqueries through `subqueryClause` / `regularQuery` and `EXISTS`/`COLLECT` through the adaptive prediction (`PredictionContext.fromRuleContext`), none of which is an `expression` re-entry. The execution overflows are one frame pair per clause in `WithStep$1.fetchMore`/`hasNext` ([WithStep.java#L114-L181](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/opencypher/executor/steps/WithStep.java#L114-L181)), `OptionalMatchStep$1` and `LogicalExpression.getText`.

## Expected

A `CommandParsingException` for depths beyond the supported limit, as for expressions, and no `StackOverflowError` leaving `db.query()`.

## Related

#5851 (closed) added the guard for expressions and chains of operators; this report is the cases it does not count. The tracker has no issue on them (tracker searches for 'Cypher StackOverflowError', 'CALL subquery', 'WITH chain', 'deeply nested').
