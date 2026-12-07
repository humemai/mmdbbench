`SELECT FROM NoSuchType` gives `SchemaException`, `SELECT FROM schema:types` and `SELECT distinct(name) FROM Person` work (first four statements). Malformed statements leave `db.query()` with a JDK exception from `SelectExecutionPlanner` instead of an ArcadeDB one: `SELECT FROM schema:material` (`UnsupportedOperationException: Invalid metadata: material`), `SELECT distinct() FROM Person` (`NoSuchElementException`, null message), `SELECT @rid FROM $parent WHERE name = 'a'` and `SELECT count(*) AS cnt FROM $parent Person` (`NullPointerException ... "key" is null` in `LocalSchema.getType`; `SELECT @rid FROM $parent` alone returns no rows) and `SELECT $x LET $x = LET $x = {"a": 1}` (`UnsupportedOperationException: Implement LetStatement.refersToParent()`; `LET $x = {"a": 1}` alone works).

## Repro

One Java file against the engine API (`Database`, `database.query(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** SQL SELECT planner: malformed targets and LET clauses end in raw JDK exceptions out of SelectExecutionPlanner. */
public class PlannerRaw {
  static Database db;

  static void run(String q, Object... args) {
    String out;
    try (ResultSet rs = db.query("sql", q, args)) {
      int n = 0; while (rs.hasNext()) { rs.next(); n++; }
      out = "OK rows=" + n;
    } catch (Throwable t) {
      Throwable root = t; while (root.getCause() != null && root.getCause() != root) root = root.getCause();
      StringBuilder fr = new StringBuilder(); int k = 0;
      for (StackTraceElement e : root.getStackTrace()) if (e.getClassName().startsWith("com.arcadedb.")) { fr.append(" ").append(e.getClassName().substring(e.getClassName().lastIndexOf('.') + 1)).append(".").append(e.getMethodName()).append(":").append(e.getLineNumber()); if (++k == 2) break; }
      out = t.getClass().getName() + ": " + String.valueOf(t.getMessage()).split("\n")[0] + " |" + fr;
    }
    System.out.println(q + "\n      -> " + out);
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.transaction(() -> db.command("sql", "INSERT INTO Person SET name = 'a'").close());
    // controls: an unknown type, an unknown schema: name's cousin, and the valid forms
    run("SELECT FROM NoSuchType");
    run("SELECT FROM schema:types");
    run("SELECT distinct(name) FROM Person");
    run("SELECT name FROM Person WHERE name = 'a'");
    // the findings
    run("SELECT FROM schema:material");
    run("SELECT distinct() FROM Person");
    run("SELECT @rid FROM $parent");
    run("SELECT @rid FROM $parent WHERE name = 'a'");
    run("SELECT count(*) AS cnt FROM $parent Person");
    run("SELECT $x LET $x = {\"a\": 1}");
    run("SELECT $x LET $x = LET $x = {\"a\": 1}");
    db.close();
  }
}
```

## Saved output

Runs were done in a container (`eclipse-temurin:25-jdk` with `-XX:+UseCompactObjectHeaders`, and `eclipse-temurin:21-jdk`), `-Xmx4g`, on the laptop.

### Output on main `cecb369df9` (engine build stamp `04bb03ebec`), Temurin 25

```
version 26.10.1-SNAPSHOT build 04bb03ebec07fce19101595d65ca1e3bdf516755 java 25.0.4
SELECT FROM NoSuchType
      -> com.arcadedb.exception.SchemaException: Type with name 'NoSuchType' was not found | LocalSchema.getType:2621 LocalSchema.getType:97
SELECT FROM schema:types
      -> OK rows=1
SELECT distinct(name) FROM Person
      -> OK rows=1
SELECT name FROM Person WHERE name = 'a'
      -> OK rows=1
SELECT FROM schema:material
      -> java.lang.UnsupportedOperationException: Invalid metadata: material | SelectExecutionPlanner.handleSchemaAsTarget:1867 SelectExecutionPlanner.handleFetchFromTarget:1543
SELECT distinct() FROM Person
      -> java.util.NoSuchElementException: null | SelectExecutionPlanner.translateDistinct:470 SelectExecutionPlanner.init:161
SELECT @rid FROM $parent
      -> OK rows=0
SELECT @rid FROM $parent WHERE name = 'a'
      -> java.lang.NullPointerException: Cannot invoke "Object.hashCode()" because "key" is null | LocalSchema.getType:2619 LocalSchema.getType:97
SELECT count(*) AS cnt FROM $parent Person
      -> java.lang.NullPointerException: Cannot invoke "Object.hashCode()" because "key" is null | LocalSchema.getType:2619 LocalSchema.getType:97
SELECT $x LET $x = {"a": 1}
      -> OK rows=1
SELECT $x LET $x = LET $x = {"a": 1}
      -> java.lang.UnsupportedOperationException: Implement LetStatement.refersToParent() | Statement.refersToParent:223 SelectExecutionPlanner.splitLet:1007
```

The other five runs, compared with that output after dropping the version line, the `[stderr]` lines and the timings (`diff` of the normalised text):

| build | JDK | vs. main `cecb369df9` Temurin 25 |
|---|---|---|
| main `417314c18d` (2026-09-17) | 25 | differs (see below) |
| main `417314c18d` (2026-09-17) | 21 | differs (see below) |
| main `cecb369df9` (engine build stamp `04bb03ebec`, 2026-10-02) | 21 | identical |
| release 26.9.1 (2026-09-03) | 25 | differs (see below) |
| release 26.9.1 (2026-09-03) | 21 | differs (see below) |

Difference of main `417314c18d` Temurin 25, main `417314c18d` Temurin 21 from the main `cecb369df9` Temurin 25 output, which is the same in each of them:

```
@@ -2 +2 @@
-      -> com.arcadedb.exception.SchemaException: Type with name 'NoSuchType' was not found | LocalSchema.getType:2621 LocalSchema.getType:97
+      -> com.arcadedb.exception.SchemaException: Type with name 'NoSuchType' was not found | LocalSchema.getType:1753 LocalSchema.getType:92
@@ -10 +10 @@
-      -> java.lang.UnsupportedOperationException: Invalid metadata: material | SelectExecutionPlanner.handleSchemaAsTarget:1867 SelectExecutionPlanner.handleFetchFromTarget:1543
+      -> java.lang.UnsupportedOperationException: Invalid metadata: material | SelectExecutionPlanner.handleSchemaAsTarget:1649 SelectExecutionPlanner.handleFetchFromTarget:1326
@@ -12 +12 @@
-      -> java.util.NoSuchElementException: null | SelectExecutionPlanner.translateDistinct:470 SelectExecutionPlanner.init:161
+      -> java.util.NoSuchElementException: null | SelectExecutionPlanner.translateDistinct:382 SelectExecutionPlanner.init:136
@@ -16 +16 @@
-      -> java.lang.NullPointerException: Cannot invoke "Object.hashCode()" because "key" is null | LocalSchema.getType:2619 LocalSchema.getType:97
+      -> java.lang.NullPointerException: Cannot invoke "Object.hashCode()" because "key" is null | LocalSchema.getType:1751 LocalSchema.getType:92
@@ -18 +18 @@
-      -> java.lang.NullPointerException: Cannot invoke "Object.hashCode()" because "key" is null | LocalSchema.getType:2619 LocalSchema.getType:97
+      -> java.lang.NullPointerException: Cannot invoke "Object.hashCode()" because "key" is null | LocalSchema.getType:1751 LocalSchema.getType:92
@@ -22 +22 @@
-      -> java.lang.UnsupportedOperationException: Implement LetStatement.refersToParent() | Statement.refersToParent:223 SelectExecutionPlanner.splitLet:1007
+      -> java.lang.UnsupportedOperationException: Implement LetStatement.refersToParent() | Statement.refersToParent:189 SelectExecutionPlanner.splitLet:798
```

Difference of release 26.9.1 Temurin 25, release 26.9.1 Temurin 21 from the main `cecb369df9` Temurin 25 output, which is the same in each of them:

```
@@ -2 +2 @@
-      -> com.arcadedb.exception.SchemaException: Type with name 'NoSuchType' was not found | LocalSchema.getType:2621 LocalSchema.getType:97
+      -> com.arcadedb.exception.SchemaException: Type with name 'NoSuchType' was not found | LocalSchema.getType:1488 LocalSchema.getType:92
@@ -10 +10 @@
-      -> java.lang.UnsupportedOperationException: Invalid metadata: material | SelectExecutionPlanner.handleSchemaAsTarget:1867 SelectExecutionPlanner.handleFetchFromTarget:1543
+      -> java.lang.UnsupportedOperationException: Invalid metadata: material | SelectExecutionPlanner.handleSchemaAsTarget:1647 SelectExecutionPlanner.handleFetchFromTarget:1324
@@ -12 +12 @@
-      -> java.util.NoSuchElementException: null | SelectExecutionPlanner.translateDistinct:470 SelectExecutionPlanner.init:161
+      -> java.util.NoSuchElementException: null | SelectExecutionPlanner.translateDistinct:382 SelectExecutionPlanner.init:136
@@ -16 +16 @@
-      -> java.lang.NullPointerException: Cannot invoke "Object.hashCode()" because "key" is null | LocalSchema.getType:2619 LocalSchema.getType:97
+      -> java.lang.NullPointerException: Cannot invoke "Object.hashCode()" because "key" is null | LocalSchema.getType:1486 LocalSchema.getType:92
@@ -18 +18 @@
-      -> java.lang.NullPointerException: Cannot invoke "Object.hashCode()" because "key" is null | LocalSchema.getType:2619 LocalSchema.getType:97
+      -> java.lang.NullPointerException: Cannot invoke "Object.hashCode()" because "key" is null | LocalSchema.getType:1486 LocalSchema.getType:92
@@ -22 +22 @@
-      -> java.lang.UnsupportedOperationException: Implement LetStatement.refersToParent() | Statement.refersToParent:223 SelectExecutionPlanner.splitLet:1007
+      -> java.lang.UnsupportedOperationException: Implement LetStatement.refersToParent() | Statement.refersToParent:189 SelectExecutionPlanner.splitLet:796
```

The same behavior prints on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.

## Cause

From the frames in the output: `handleSchemaAsTarget` throws `UnsupportedOperationException` itself ([SelectExecutionPlanner.java#L1866](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/executor/SelectExecutionPlanner.java#L1866)); `translateDistinct` takes `function.getParams().getFirst()` ([#L469](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/executor/SelectExecutionPlanner.java#L469)), which throws on the empty parameter list of `distinct()`; `rewriteIndexChainsAsSubqueries` ([#L972-L991](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/executor/SelectExecutionPlanner.java#L972-L991)) and `CountFromTypeStep` call `LocalSchema.getType` with a null name when the target is `$parent`; `Statement.refersToParent` is a stub that throws `UnsupportedOperationException("Implement " + getClass().getSimpleName() + ".refersToParent()")` ([Statement.java#L222-L224](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/parser/Statement.java#L222-L224)), reached from `splitLet` for a LET whose value is itself a LET statement.

## Expected

A `CommandExecutionException` or `CommandSQLParsingException` naming the problem, as `SELECT FROM NoSuchType` gets (`SchemaException`), or an empty result for `$parent` as without the WHERE.

## Related

None found: tracker searches for 'schema:', 'UnsupportedOperationException', 'NoSuchElementException', '$parent', 'distinct()'  show #7898 and #7120 (`schema:` catalog steps, other defects) and #6880 (NoSuchElementException from MultiIterator, unrelated). These three came out of a mutation run in exec mode over statements extracted from the engine tests and the documentation .
