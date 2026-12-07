Nested parentheses are refused at depth 1000 with `Expression nesting exceeds the maximum allowed depth of 200`, within a few milliseconds (timing column). Other nesting is not counted: 1,000 nested `[`, 1,000 nested `{"a":`, 1,000 nested `CASE WHEN true THEN`, and chains of 10,000 `1 +` or of 10,000 `- ` reach the parser's stack limit, and `StatementCache` turns the `StackOverflowError` into a `CommandSQLParsingException` whose message is `null` (output). A chain of 1,000 `1 +` is accepted by the parser and ends in a raw `java.lang.StackOverflowError` instead (output line `1 + 1 + ... x1000`). The unwinding is slow for `[`: 20,000 characters of nested `[` took the time shown in the timing column of the output (laptop numbers, same run, compare with the guarded parentheses row). A chain of 10,000 property accesses (`m.k.k...`), array selectors (`tags[0][0]...`) or method calls (`name.toLowerCase()...`) is parsed and then overflows the stack while the plan is built, so a raw `java.lang.StackOverflowError` leaves `db.query()` (5,000 of each work). The thresholds depend on the thread stack size (the repro uses the JVM default) and on JIT state (compiled frames are smaller).

## Repro

One Java file against the engine API (`Database`, `database.query(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * SQL: SQL_MAX_EXPRESSION_DEPTH (200) refuses nested parentheses with a clear CommandSQLParsingException, but other ways of nesting or chaining
 * reach the parser's stack limit: the StackOverflowError is wrapped into a CommandSQLParsingException with a null message (and takes seconds to unwind),
 * and a long chain of property accesses, array selectors or method calls is parsed and then overflows the stack while the plan is built, as a raw StackOverflowError.
 */
public class SqlNestGuard {
  static Database db;
  static String rep(String s, int n) { StringBuilder sb = new StringBuilder(s.length() * n); for (int i = 0; i < n; i++) sb.append(s); return sb.toString(); }

  static void run(String label, String q) {
    long t0 = System.nanoTime();
    String out;
    try (ResultSet rs = db.query("sql", q)) { int n = 0; while (rs.hasNext()) { rs.next(); n++; } out = "OK rows=" + n; }
    catch (Throwable t) {
      StringBuilder sb = new StringBuilder();
      for (Throwable c = t; c != null; c = c.getCause()) { sb.append(c.getClass().getName()).append(c == t ? "" : "").append(" [").append(String.valueOf(c.getMessage()).split("\n")[0].replaceAll("(.{60}).*", "$1...")).append("]"); if (c.getCause() == null || c.getCause() == c) break; sb.append(" <- "); }
      out = sb.toString();
    }
    long ms = (System.nanoTime() - t0) / 1_000_000;
    System.out.printf("%-34s chars=%-7d %6d ms  %s%n", label, q.length(), ms, out);
  }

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
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.transaction(() -> db.command("sql", "INSERT INTO T SET name = 'x', tags = ['a'], m = {'k': 1}").close());
    System.out.println("-- parse time: the guard, and the nesting it does not cover");
    for (int d : new int[] {100, 1000}) run("parentheses x" + d + " (guarded)", "SELECT " + rep("(", d) + "1" + rep(")", d) + " AS x");
    for (int d : new int[] {100, 1000, 10000}) run("list [ x" + d, "SELECT " + rep("[", d) + "1" + rep("]", d) + " AS x");
    for (int d : new int[] {100, 1000}) run("map {\"a\": x" + d, "SELECT " + rep("{\"a\":", d) + "1" + rep("}", d) + " AS x");
    for (int d : new int[] {100, 1000}) run("CASE WHEN true THEN x" + d, "SELECT " + rep("CASE WHEN true THEN ", d) + "1" + rep(" END", d) + " AS x");
    for (int d : new int[] {1000, 10000}) run("1 + 1 + ... x" + d, "SELECT " + rep("1 + ", d) + "1 AS x");
    for (int d : new int[] {1000, 10000}) run("- - - ... 1 x" + d, "SELECT " + rep("- ", d) + "1 AS x");
    System.out.println("-- execution time: parsed, then overflows while the plan is built");
    for (int d : new int[] {1000, 5000, 10000}) run("m.k.k.k... x" + d, "SELECT m" + rep(".k", d) + " AS x FROM T");
    for (int d : new int[] {1000, 5000, 10000}) run("tags[0][0]... x" + d, "SELECT tags" + rep("[0]", d) + " AS x FROM T");
    for (int d : new int[] {1000, 5000, 10000}) run("name.toLowerCase()... x" + d, "SELECT name" + rep(".toLowerCase()", d) + " AS x FROM T");
    db.close();
  }
}
```

## Saved output

Runs were done in a container (`eclipse-temurin:25-jdk` with `-XX:+UseCompactObjectHeaders`, and `eclipse-temurin:21-jdk`), `-Xmx4g`, on the laptop.

### Output on main `cecb369df9` (engine build stamp `04bb03ebec`), Temurin 25

```
version 26.10.1-SNAPSHOT build 04bb03ebec07fce19101595d65ca1e3bdf516755 java 25.0.4 thread=worker (default stack size)
-- parse time: the guard, and the nesting it does not cover
parentheses x100 (guarded)         chars=213        847 ms  OK rows=1
parentheses x1000 (guarded)        chars=2013        22 ms  com.arcadedb.exception.CommandSQLParsingException [Expression nesting exceeds the maximum allowed depth of 200 ...]
list [ x100                        chars=213         66 ms  OK rows=1
list [ x1000                       chars=2013       691 ms  com.arcadedb.exception.CommandSQLParsingException [null] <- java.lang.StackOverflowError [null]
list [ x10000                      chars=20013     7919 ms  com.arcadedb.exception.CommandSQLParsingException [null] <- java.lang.StackOverflowError [null]
map {"a": x100                     chars=613        119 ms  OK rows=1
map {"a": x1000                    chars=6013       826 ms  com.arcadedb.exception.CommandSQLParsingException [null] <- java.lang.StackOverflowError [null]
CASE WHEN true THEN x100           chars=2413        27 ms  OK rows=1
CASE WHEN true THEN x1000          chars=24013       46 ms  com.arcadedb.exception.CommandSQLParsingException [null] <- java.lang.StackOverflowError [null]
1 + 1 + ... x1000                  chars=4013       121 ms  java.lang.StackOverflowError [null]
1 + 1 + ... x10000                 chars=40013      159 ms  com.arcadedb.exception.CommandSQLParsingException [null] <- java.lang.StackOverflowError [null]
- - - ... 1 x1000                  chars=2013        18 ms  OK rows=1
- - - ... 1 x10000                 chars=20013       12 ms  com.arcadedb.exception.CommandSQLParsingException [null] <- java.lang.StackOverflowError [null]
-- execution time: parsed, then overflows while the plan is built
m.k.k.k... x1000                   chars=2020       127 ms  OK rows=1
m.k.k.k... x5000                   chars=10020       75 ms  OK rows=1
m.k.k.k... x10000                  chars=20020       93 ms  java.lang.StackOverflowError [null]
tags[0][0]... x1000                chars=3023        90 ms  OK rows=1
tags[0][0]... x5000                chars=15023      148 ms  OK rows=1
tags[0][0]... x10000               chars=30023      202 ms  java.lang.StackOverflowError [null]
name.toLowerCase()... x1000        chars=14023       64 ms  OK rows=1
name.toLowerCase()... x5000        chars=70023       77 ms  OK rows=1
name.toLowerCase()... x10000       chars=140023      85 ms  java.lang.StackOverflowError [null]
```

The other five runs, compared with that output after dropping the version line, the `[stderr]` lines and the timings (`diff` of the normalised text):

| build | JDK | vs. main `cecb369df9` Temurin 25 |
|---|---|---|
| main `417314c18d` (2026-09-17) | 25 | identical |
| main `417314c18d` (2026-09-17) | 21 | identical |
| main `cecb369df9` (engine build stamp `04bb03ebec`, 2026-10-02) | 21 | identical |
| release 26.9.1 (2026-09-03) | 25 | identical |
| release 26.9.1 (2026-09-03) | 21 | identical |

The same behavior prints on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12, with other timings and the same outcomes in every row.

## Cause

`SQLAntlrParser.checkExpressionDepth` counts `SQLLexer.LPAREN` tokens only ([SQLAntlrParser.java#L349-L366](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/antlr/SQLAntlrParser.java#L349-L366)); its Javadoc says, about deeply nested parentheses, that this parser 'is not at risk of a StackOverflowError from the same input' ([#L319-L330](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/antlr/SQLAntlrParser.java#L319-L330)). `StatementCache.parse` catches `Throwable` and rethrows `CommandSQLParsingException(e.getMessage(), ...)` ([StatementCache.java#L79-L86](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/parser/StatementCache.java#L79-L86)), hence the null message. The execution-time overflow recurses in `Modifier.copy` ([Modifier.java#L195-L205](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/parser/Modifier.java#L195-L205), also `MethodCall.copy` and `ArraySelector.copy`).

## Expected

A `CommandSQLParsingException` with a message for every input beyond the supported depth (for example by counting `[`, `{` and `CASE` in the same pass), and no `StackOverflowError` leaving `db.query()` for a statement that parsed.

## Related

#5851 (closed) is the openCypher counterpart; its follow-up guard exists there for expressions. #7922 (closed) is the scope of this very setting. #5708 (closed) is a recursion over statements of a batch script. No issue found for `[`, `{`, CASE or modifier chains (tracker searches for 'StackOverflowError SQL', 'deeply nested', 'SQL_MAX_EXPRESSION_DEPTH', 'expression depth').
