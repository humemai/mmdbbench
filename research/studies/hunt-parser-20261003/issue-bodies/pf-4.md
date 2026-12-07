Seven calls with a literal `null` argument end in `NullPointerException: Cannot invoke "Object.toString()" because "params[N]" is null`: `randomInt(null)`, `encode('hello', null)`, `vectorNeighbors(null, null, 3)`, `'abc'.hash(null)`, `'abc'.normalize(null)`, `'2024-01-15'.asDate(null)` and `'2024-01-15 10:00:00'.asDateTime(null)`. Other functions treat the same null as an absent value (`abs(null)`, `math_abs(null)`, `'abc'.format(null)` and `distance(null, null)` return null in the output). A sweep of every registered SQL function (0 to 4 arguments drawn from 22 values) lists 31 function names (aliases counted separately) with a raw `NullPointerException` apart from the `math_*` family, among them the functions above and also `percentile`, `intersect`, `both`, `out`, `in`, `fulltext.searchFields` and the other `vector.*` functions; the sweep harness is not part of this report. A sweep of the SQL methods lists `asdate`, `asdatetime`, `hash` and `normalize`.

## Repro

One Java file against the engine API (`Database`, `database.query(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** SQL functions and methods: a null argument ends in a raw NullPointerException (a wrong argument count is checked since #5884/#5885, a null value is not). */
public class NullArgs {
  static Database db;

  static String run(String q) {
    try (ResultSet rs = db.query("sql", q)) {
      int n = 0; String first = "";
      while (rs.hasNext()) { Result r = rs.next(); if (n++ == 0) first = r.toJSON().toString(); }
      return "OK " + first;
    } catch (Throwable t) {
      Throwable root = t; while (root.getCause() != null && root.getCause() != root) root = root.getCause();
      String where = ""; for (StackTraceElement e : root.getStackTrace()) if (e.getClassName().startsWith("com.arcadedb.")) { where = " at " + e.getClassName().substring(e.getClassName().lastIndexOf('.') + 1) + "." + e.getMethodName() + ":" + e.getLineNumber(); break; }
      return t.getClass().getSimpleName() + (root != t ? " <- " + root.getClass().getSimpleName() : "") + ": " + String.valueOf(root.getMessage()).split("\n")[0] + where;
    }
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    String[] qs = {
        "SELECT abs(null) AS r", "SELECT randomInt(1) AS r > 0",
        "SELECT math_abs(null) AS r", "SELECT math_sqrt(null) AS r", "SELECT math_max(1, null) AS r",
        "SELECT randomInt(null) AS r", "SELECT encode('hello', null) AS r", "SELECT 'abc'.hash(null) AS r", "SELECT 'abc'.normalize(null) AS r",
        "SELECT '2024-01-15'.asDate(null) AS r", "SELECT '2024-01-15 10:00:00'.asDateTime(null) AS r",
        "SELECT 'abc'.format(null) AS r", "SELECT vectorNeighbors(null, null, 3) AS r", "SELECT distance(null, null) AS r"};
    for (String q : qs) { if (q.contains("> 0")) continue; System.out.println(q + "\n      -> " + run(q)); }
    db.close();
  }
}
```

## Saved output

Runs were done in a container (`eclipse-temurin:25-jdk` with `-XX:+UseCompactObjectHeaders`, and `eclipse-temurin:21-jdk`), `-Xmx4g`, on the laptop.

### Output on main `cecb369df9` (engine build stamp `04bb03ebec`), Temurin 25

```
version 26.10.1-SNAPSHOT build 04bb03ebec07fce19101595d65ca1e3bdf516755 java 25.0.4
SELECT abs(null) AS r
      -> OK {"r":null}
SELECT math_abs(null) AS r
      -> OK {"r":null}
SELECT math_sqrt(null) AS r
      -> OK {"r":null}
SELECT math_max(1, null) AS r
      -> OK {"r":null}
SELECT randomInt(null) AS r
      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLFunctionRandomInt.execute:49
SELECT encode('hello', null) AS r
      -> NullPointerException: Cannot invoke "Object.toString()" because "params[1]" is null at SQLFunctionEncode.execute:63
SELECT 'abc'.hash(null) AS r
      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLMethodHash.execute:56
SELECT 'abc'.normalize(null) AS r
      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLMethodNormalize.execute:51
SELECT '2024-01-15'.asDate(null) AS r
      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLMethodAsDate.execute:70
SELECT '2024-01-15 10:00:00'.asDateTime(null) AS r
      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLMethodAsDateTime.execute:77
SELECT 'abc'.format(null) AS r
      -> OK {"r":null}
SELECT vectorNeighbors(null, null, 3) AS r
      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLFunctionVectorNeighbors.execute:76
SELECT distance(null, null) AS r
      -> OK {"r":null}
  [stderr] 2026-10-03 13:10:22.107 SEVER [SQLStaticReflectiveFunction] Error executing function math_abs
  [stderr] java.lang.IllegalArgumentException: java.lang.NullPointerException: Cannot invoke "java.lang.Number.intValue()" because the return value of "sun.invoke.util.ValueConversions.primitiveConversion(sun.invoke.util.Wrapper, Object, boolean)" is null
  [stderr] Caused by: java.lang.NullPointerException: Cannot invoke "java.lang.Number.intValue()" because the return value of "sun.invoke.util.ValueConversions.primitiveConversion(sun.invoke.util.Wrapper, Object, boolean)" is null
  [stderr] 2026-10-03 13:10:22.161 SEVER [SQLStaticReflectiveFunction] Error executing function math_sqrt
  [stderr] java.lang.IllegalArgumentException: java.lang.NullPointerException: Cannot invoke "java.lang.Number.doubleValue()" because the return value of "sun.invoke.util.ValueConversions.primitiveConversion(sun.invoke.util.Wrapper, Object, boolean)" is null
  [stderr] Caused by: java.lang.NullPointerException: Cannot invoke "java.lang.Number.doubleValue()" because the return value of "sun.invoke.util.ValueConversions.primitiveConversion(sun.invoke.util.Wrapper, Object, boolean)" is null
```

The other five runs, compared with that output after dropping the version line, the `[stderr]` lines and the timings (`diff` of the normalised text):

| build | JDK | vs. main `cecb369df9` Temurin 25 |
|---|---|---|
| main `417314c18d` (2026-09-17) | 25 | differs (see below) |
| main `417314c18d` (2026-09-17) | 21 | differs (see below) |
| main `cecb369df9` (engine build stamp `04bb03ebec`, 2026-10-02) | 21 | identical |
| release 26.9.1 (2026-09-03) | 25 | differs (see below) |
| release 26.9.1 (2026-09-03) | 21 | differs (see below) |

Difference of the older runs (main `417314c18d` Temurin 25, main `417314c18d` Temurin 21, release 26.9.1 Temurin 25, release 26.9.1 Temurin 21) from the main `cecb369df9` Temurin 25 output, which is the same in each of them:

```
@@ -18 +18 @@
-      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLMethodAsDate.execute:70
+      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLMethodAsDate.execute:60
@@ -20 +20 @@
-      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLMethodAsDateTime.execute:77
+      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLMethodAsDateTime.execute:58
@@ -24 +24 @@
-      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLFunctionVectorNeighbors.execute:76
+      -> NullPointerException: Cannot invoke "Object.toString()" because "params[0]" is null at SQLFunctionVectorNeighbors.execute:75
```

The same behavior prints on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12, apart from the stderr log lines.

## Cause

Each fails on `params[N].toString()` with no null test: `SQLFunctionRandomInt.execute` line 49, `SQLFunctionEncode.execute` line 63, `SQLMethodHash.execute` line 56, `SQLMethodNormalize.execute` line 51, `SQLMethodAsDate.execute` line 70, `SQLMethodAsDateTime.execute` line 77 and `SQLFunctionVectorNeighbors.execute` line 76 (frames in the output, all at build 04bb03ebec).

## Expected

A null result or a typed error (`CommandExecutionException`), as the siblings above give.

## Related

#6389 (closed, fixed with #6408) lists `lastIndexOf`, `join`, `map`, `asMap`, `convert`, `decode`, `format`, `max`/`min`, `bool_and`/`bool_or` and `substring`: none of the seven above. #5884 and #5885 (closed) are about the argument count. #8303 (closed) is a null operand of `-`. Tracker searches for 'null guard', 'null argument function', 'asDate', 'randomInt', and 'encode function' found no other report.
