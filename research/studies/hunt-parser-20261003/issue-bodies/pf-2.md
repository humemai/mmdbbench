`db.query("sql", "SELECT ? AS v", map)` returns `{"v":null}` and `SELECT id FROM T WHERE m = ?` with the stored map returns no row. The same Map is bound correctly as the second positional parameter (line 2 of the output), as a named parameter `:p` (line 3), and by INSERT and UPDATE as the only positional parameter (lines 7 to 10 of the output). A map whose key is `"0"` is read as parameter 0 (line 6: `SELECT ? AS v` with `{"0": "x"}` returns `x`).

## Repro

One Java file against the engine API (`Database`, `database.query(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** SQL: a positional parameter that is a Map is lost when it is the only parameter of a SELECT (it is taken for the named-parameter map). */
public class SoleMapParam {
  static Database db;

  static String run(boolean command, String sql, Object... args) {
    try {
      if (command) db.begin();
      try (ResultSet rs = command ? db.command("sql", sql, args) : db.query("sql", sql, args)) {
        List<String> rows = new ArrayList<>();
        while (rs.hasNext()) { Result r = rs.next(); rows.add(r.toJSON().toString()); }
        if (command) db.commit();
        return rows.toString();
      }
    } catch (Throwable t) { if (db.isTransactionActive()) db.rollback(); return "EXC " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0]; }
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.command("sql", "CREATE PROPERTY T.id INTEGER");
    db.transaction(() -> db.command("sql", "INSERT INTO T SET id = 1, m = {'a': 1}").close());
    Map<String, Object> m = Map.of("a", 1);
    System.out.println("1  SELECT ? AS v, one Map argument          -> " + run(false, "SELECT ? AS v", m));
    System.out.println("2  SELECT ?, ? AS v, Map as second argument -> " + run(false, "SELECT ? AS x, ? AS v", 5, m));
    System.out.println("3  SELECT :p AS v, same Map as named param  -> " + run(false, "SELECT :p AS v", Map.of("p", m)));
    System.out.println("4  SELECT FROM T WHERE m = ?, one Map arg   -> " + run(false, "SELECT id FROM T WHERE m = ?", m));
    System.out.println("5  SELECT FROM T WHERE m = ?, with id first -> " + run(false, "SELECT id FROM T WHERE id = ? AND m = ?", 1, m));
    System.out.println("6  SELECT ? AS v, Map {\"0\": \"x\"}            -> " + run(false, "SELECT ? AS v", Map.of("0", "x")));
    System.out.println("7  INSERT ... SET m = ?, one Map argument   -> " + run(true, "INSERT INTO T SET id = 2, m = ?", m));
    System.out.println("8  rows stored by 7 (id 2)                  -> " + run(false, "SELECT id, m FROM T WHERE id = 2"));
    System.out.println("9  UPDATE T SET m = ? WHERE id = 1          -> " + run(true, "UPDATE T SET m = ? WHERE id = 1", Map.of("b", 2)));
    System.out.println("10 rows stored by 9 (id 1)                  -> " + run(false, "SELECT id, m FROM T WHERE id = 1"));
    db.close();
  }
}
```

## Saved output

Runs were done in a container (`eclipse-temurin:25-jdk` with `-XX:+UseCompactObjectHeaders`, and `eclipse-temurin:21-jdk`), `-Xmx4g`, on the laptop.

### Output on main `cecb369df9` (engine build stamp `04bb03ebec`), Temurin 25

```
version 26.10.1-SNAPSHOT build 04bb03ebec07fce19101595d65ca1e3bdf516755 java 25.0.4
1  SELECT ? AS v, one Map argument          -> [{"v":null}]
2  SELECT ?, ? AS v, Map as second argument -> [{"x":5,"v":{"a":1}}]
3  SELECT :p AS v, same Map as named param  -> [{"v":{"a":1}}]
4  SELECT FROM T WHERE m = ?, one Map arg   -> []
5  SELECT FROM T WHERE m = ?, with id first -> [{"id":1}]
6  SELECT ? AS v, Map {"0": "x"}            -> [{"v":"x"}]
7  INSERT ... SET m = ?, one Map argument   -> [{"id":2,"m":{"a":1},"@cat":"d","@type":"T","@rid":"#1:1"}]
8  rows stored by 7 (id 2)                  -> [{"id":2,"m":{"a":1}}]
9  UPDATE T SET m = ? WHERE id = 1          -> [{"count":1}]
10 rows stored by 9 (id 1)                  -> [{"id":1,"m":{"b":2}}]
```

The other five runs, compared with that output after dropping the version line, the `[stderr]` lines and the timings (`diff` of the normalised text):

| build | JDK | vs. main `cecb369df9` Temurin 25 |
|---|---|---|
| main `417314c18d` (2026-09-17) | 25 | identical |
| main `417314c18d` (2026-09-17) | 21 | identical |
| main `cecb369df9` (engine build stamp `04bb03ebec`, 2026-10-02) | 21 | identical |
| release 26.9.1 (2026-09-03) | 25 | identical |
| release 26.9.1 (2026-09-03) | 21 | identical |

The same behavior prints on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.

## Cause

`SelectStatement.execute(Database, Object[] args, ...)` treats a single Map argument as the named-parameter map: `if (args.length == 1 && args[0] instanceof Map) params.putAll(...)` ([SelectStatement.java#L185](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/parser/SelectStatement.java#L185)); every other case numbers the arguments. `git log -S` on that line names one commit, c86f329f0a (2023-11-16, 'feat: ArcadeGraph now supports remote databases'). `UpdateStatement.execute` passes `args` to `context.setInputParameters(args)` without that test ([UpdateStatement.java#L118-L124](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/parser/UpdateStatement.java#L118-L124)), which is why lines 7 to 10 work.

## Expected

The Map is bound to the `?`, as it is in the other positions and statements (lines 2, 3, 7, 9 of the output). Whoever needs a named-parameter map already has `query(language, text, Map)`.

## Related

Searches  'positional parameter Map', 'Map parameter SELECT', 'named parameters Map', 'query parameters Map', 'Map argument parameter' found nothing on this. #8434 and #8436 (both closed) are other positional-parameter defects (LIMIT ? SKIP ? order, `IN ?` with an array).
