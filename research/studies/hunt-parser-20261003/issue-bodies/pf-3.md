#5884 (SQL functions) and #5885 (SQL methods) were closed by #5969 (aac25a4f88): a wrong argument count is now a `CommandSemanticException`. `abs()` shows it (first line of the output). The functions registered in `FunctionRegistry` that SQL reaches through the `name.name(...)` fallback, and that openCypher calls directly, are not covered: `text.regexReplace('abc', 'y')`, `text.replace('abc')`, `date.parse()`, `convert.toInteger()`, `map.merge()`, `agg.first()`, `util.md5()` answer with `ArrayIndexOutOfBoundsException` through SQL, and the openCypher forms of five of them answer the same. The last lines of the output count it: of the registry functions that declare at least one argument, called through SQL with one argument fewer than their declared minimum, 134 were tried, 37 gave `CommandSemanticException`, 78 gave a raw `ArrayIndexOutOfBoundsException` (listed), 2 returned a result and 17 gave other errors.

## Repro

One Java file against the engine API (`Database`, `database.query(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.function.Function;
import com.arcadedb.function.FunctionRegistry;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** Functions of the unified FunctionRegistry (text.*, agg.*, date.*, map.* ...) have no argument-count check: a call with too few arguments ends in ArrayIndexOutOfBoundsException. */
public class RegistryArity {
  static Database db;

  static String run(String lang, String q) {
    try (ResultSet rs = db.query(lang, q)) {
      int n = 0; String first = "";
      while (rs.hasNext()) { Result r = rs.next(); if (n++ == 0) first = r.toJSON().toString(); }
      return "OK rows=" + n + " first=" + first;
    } catch (Throwable t) {
      Throwable root = t; while (root.getCause() != null && root.getCause() != root) root = root.getCause();
      return t.getClass().getSimpleName() + (root != t ? " <- " + root.getClass().getSimpleName() : "") + ": " + String.valueOf(t.getMessage()).split("\n")[0];
    }
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE VERTEX TYPE T");
    db.transaction(() -> db.command("sql", "CREATE VERTEX T SET id = 1").close());
    String[] sql = {"SELECT abs() AS r", "SELECT text.regexReplace('abc', 'y') AS r", "SELECT text.replace('abc') AS r", "SELECT text.lpad('x') AS r", "SELECT text.indexOf('abc') AS r", "SELECT date.parse() AS r", "SELECT convert.toInteger() AS r", "SELECT map.merge() AS r", "SELECT agg.first() AS r", "SELECT util.md5() AS r"};
    for (String q : sql) System.out.println("sql        | " + q + "\n      -> " + run("sql", q));
    String[] cy = {"RETURN text.regexReplace('abc', 'y') AS r", "RETURN text.replace('abc') AS r", "RETURN date.parse() AS r", "RETURN agg.first() AS r", "RETURN map.merge() AS r"};
    for (String q : cy) System.out.println("opencypher | " + q + "\n      -> " + run("opencypher", q));

    // every registered function, called with one argument fewer than its declared minimum (only functions that declare at least one argument)
    int tried = 0, clean = 0, raw = 0, other = 0, ok = 0;
    Map<String, Integer> byClass = new TreeMap<>();
    List<String> rawNames = new ArrayList<>();
    for (String name : new TreeSet<>(FunctionRegistry.getFunctionNames())) {
      Function fn = FunctionRegistry.get(name);
      if (fn == null || fn.getMinArgs() < 1) continue;
      if (name.toLowerCase().contains("sleep") || name.toLowerCase().contains("load") || name.toLowerCase().contains("cypher.run")) continue;
      StringBuilder args = new StringBuilder();
      for (int i = 0; i < fn.getMinArgs() - 1; i++) { if (i > 0) args.append(", "); args.append("1"); }
      String q = "SELECT " + name + "(" + args + ") AS r";
      tried++;
      String res = run("sql", q);
      if (res.startsWith("OK")) { ok++; byClass.merge("(returned a result)", 1, Integer::sum); }
      else {
        String cls = res.split(":")[0];
        byClass.merge(cls, 1, Integer::sum);
        if (cls.contains("CommandSemanticException")) clean++;
        else if (cls.contains("ArrayIndexOutOfBounds") || cls.contains("NullPointer") || cls.contains("ClassCast") || cls.contains("NegativeArraySize") || cls.contains("IndexOutOfBounds")) { raw++; rawNames.add(name); }
        else other++;
      }
    }
    System.out.println("registry functions with min args >= 1, called with (min - 1) arguments through SQL: tried=" + tried + " result=" + ok + " CommandSemanticException=" + clean + " raw JDK exception=" + raw + " other=" + other);
    System.out.println("by outcome: " + byClass);
    System.out.println("raw: " + rawNames);
    db.close();
  }
}
```

## Saved output

Runs were done in a container (`eclipse-temurin:25-jdk` with `-XX:+UseCompactObjectHeaders`, and `eclipse-temurin:21-jdk`), `-Xmx4g`, on the laptop.

### Output on main `cecb369df9` (engine build stamp `04bb03ebec`), Temurin 25

```
version 26.10.1-SNAPSHOT build 04bb03ebec07fce19101595d65ca1e3bdf516755 java 25.0.4
sql        | SELECT abs() AS r
      -> CommandSemanticException: Function 'abs' expects 1 argument but got 0
sql        | SELECT text.regexReplace('abc', 'y') AS r
      -> ArrayIndexOutOfBoundsException: Index 2 out of bounds for length 2
sql        | SELECT text.replace('abc') AS r
      -> ArrayIndexOutOfBoundsException: Index 1 out of bounds for length 1
sql        | SELECT text.lpad('x') AS r
      -> ArrayIndexOutOfBoundsException: Index 1 out of bounds for length 1
sql        | SELECT text.indexOf('abc') AS r
      -> ArrayIndexOutOfBoundsException: Index 1 out of bounds for length 1
sql        | SELECT date.parse() AS r
      -> ArrayIndexOutOfBoundsException: Index 0 out of bounds for length 0
sql        | SELECT convert.toInteger() AS r
      -> ArrayIndexOutOfBoundsException: Index 0 out of bounds for length 0
sql        | SELECT map.merge() AS r
      -> ArrayIndexOutOfBoundsException: Index 0 out of bounds for length 0
sql        | SELECT agg.first() AS r
      -> ArrayIndexOutOfBoundsException: Index 0 out of bounds for length 0
sql        | SELECT util.md5() AS r
      -> ArrayIndexOutOfBoundsException: Index 0 out of bounds for length 0
opencypher | RETURN text.regexReplace('abc', 'y') AS r
      -> ArrayIndexOutOfBoundsException: Index 2 out of bounds for length 2
opencypher | RETURN text.replace('abc') AS r
      -> ArrayIndexOutOfBoundsException: Index 1 out of bounds for length 1
opencypher | RETURN date.parse() AS r
      -> ArrayIndexOutOfBoundsException: Index 0 out of bounds for length 0
opencypher | RETURN agg.first() AS r
      -> ArrayIndexOutOfBoundsException: Index 0 out of bounds for length 0
opencypher | RETURN map.merge() AS r
      -> ArrayIndexOutOfBoundsException: Index 0 out of bounds for length 0
registry functions with min args >= 1, called with (min - 1) arguments through SQL: tried=134 result=2 CommandSemanticException=37 raw JDK exception=78 other=17
by outcome: {(returned a result)=2, ArrayIndexOutOfBoundsException=78, CommandExecutionException=2, CommandSQLParsingException=5, CommandSemanticException=37, IllegalArgumentException=10}
raw: [agg.first, agg.last, agg.maxitems, agg.median, agg.minitems, agg.nth, agg.percentiles, agg.product, agg.slice, agg.statistics, convert.fromjsonlist, convert.fromjsonmap, convert.toboolean, convert.tofloat, convert.tointeger, convert.tojson, convert.tolist, convert.tomap, convert.toset, date.add, date.convert, date.field, date.fields, date.format, date.fromiso8601, date.parse, date.toiso8601, map.flatten, map.frompairs, map.mergelist, map.sortedproperties, map.unflatten, math.cosh, math.sigmoid, math.sigmoidprime, math.sinh, math.tanh, node.degree, node.id, node.labels, path.combine, path.elements, path.slice, rel.endnode, rel.id, rel.startnode, rel.type, text.bytecount, text.camelcase, text.capitalize, text.capitalizeall, text.charat, text.code, text.decapitalize, text.decapitalizeall, text.format, text.hammingdistance, text.hexvalue, text.indexof, text.jarowinklerdistance, text.levenshteindistance, text.levenshteinsimilarity, text.lpad, text.random, text.regexreplace, text.replace, text.rpad, text.slug, text.snakecase, text.sorensendicesimilarity, text.split, text.uppercamelcase, util.decompress, util.md5, util.sha1, util.sha256, util.sha512, util.validate]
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

`SQLQueryEngine.getFunction` wraps a registry function in an anonymous `SQLFunctionAbstract(name)` that overrides `execute` and `getSyntax` only ([SQLQueryEngine.java#L305-L311](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/SQLQueryEngine.java#L305-L311)). `SQLFunctionAbstract.getMinArgs()` returns 0 and `getMaxArgs()` returns `Integer.MAX_VALUE` ([SQLFunctionAbstract.java#L56](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/function/sql/SQLFunctionAbstract.java#L56), [#L67](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/function/sql/SQLFunctionAbstract.java#L67)), so the central `function.checkArity(functionParams)` ([FunctionCall.java#L144](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/parser/FunctionCall.java#L144)) has no bound to enforce for the wrapped function. The registry functions have the bounds (`Function.getMinArgs()`, used by the repro) but enforce them only where the function calls `checkArity(args)` itself: 112 call sites under `engine/src/main/java/com/arcadedb/function` . The 78 listed functions do not call it, and openCypher has no central check, hence the same exception there.

## Expected

`CommandSemanticException` with the declared bounds, as `abs()` gives.

## Related

#5884 and #5885 (closed): the same defect in the registries the fix covered. #6389 (closed) is about null values, not counts (a separate report). Tracker searches 'FunctionRegistry', 'text.regexReplace', 'ArrayIndexOutOfBoundsException'  found no open issue on the registry functions.
