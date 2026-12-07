The SQL methods page shows `asDouble()`, `asFloat()`, `indexof()` and `substring()` with a comparison as the whole projection (for example `SELECT ray.asDouble() > 3.14`). A comparison in a projection is a syntax error unless it is parenthesized (`SELECT (ray.asDouble() > 3.14) FROM ...` works, last statement of the output). The same applies to `SELECT 1 > 0 AS x`.

The four examples on the page: [line 262](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-methods.adoc#L262): `SELECT ray.asDouble() > 3.14`; [line 284](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-methods.adoc#L284): `SELECT ray.asFloat() > 3.14`; [line 534](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-methods.adoc#L534): `SELECT salary.asString().indexof('.') > -1`; [line 1343](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-methods.adoc#L1343): `SELECT name.substring( 0, 1 ) = 'L' FROM StockItems`.

## Repro

One Java file against the engine API (`Database`, `database.command(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// sql-methods.adoc: an unparenthesized comparison as a SELECT projection.
public class ProjectionComparison {
  static Database db;

  static void run(String lang, String q) {
    String out;
    try {
      out = exec(lang, q);
    } catch (com.arcadedb.exception.TransactionException e) {
      db.begin();
      try { out = exec(lang, q); db.commit(); } catch (Throwable t) { if (db.isTransactionActive()) db.rollback(); out = describe(t); }
    } catch (Throwable t) {
      out = describe(t);
    }
    System.out.println(lang + " | " + q.replace("\n", " ") + "\n      -> " + out);
  }

  static String exec(String lang, String q) {
    try (ResultSet rs = db.command(lang, q)) {
      StringBuilder sb = new StringBuilder();
      int n = 0;
      while (rs.hasNext()) { Result r = rs.next(); if (n++ < 3) sb.append(r.toJSON()).append(' '); }
      return "rows=" + n + " " + sb;
    }
  }

  static String describe(Throwable t) {
    return t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0];
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    run("sql", "CREATE DOCUMENT TYPE StockItems");
    run("sql", "INSERT INTO StockItems SET name = 'Lamp', ray = '4.2', salary = 10.5");
    run("sql", "SELECT ray.asDouble() > 3.14 FROM StockItems");
    run("sql", "SELECT ray.asFloat() > 3.14 FROM StockItems");
    run("sql", "SELECT salary.asString().indexof('.') > -1 FROM StockItems");
    run("sql", "SELECT name.substring( 0, 1 ) = 'L' FROM StockItems");
    run("sql", "SELECT 1 > 0 AS x");
    run("sql", "SELECT (ray.asDouble() > 3.14) FROM StockItems");
    db.close();
  }
}
```

I ran it against the engine jars of three builds, 26.10.1-SNAPSHOT at b22b5e99547576dc8ce804d22fe9cdca4573cf29 (current main), 26.10.1-SNAPSHOT at 04bb03ebec07fce19101595d65ca1e3bdf516755 and the 26.9.1 release (9cea8e848fa57d275b8d614328245508cd76614a), each on Temurin 25.0.4 with -XX:+UseCompactObjectHeaders and on Temurin 21.0.12. The output below is from main on JDK 25; the other five runs print the same lines (compared line by line, after removing the created flag that 26.9.1 does not print).

```
version 26.10.1-SNAPSHOT build b22b5e99547576dc8ce804d22fe9cdca4573cf29 java 25.0.4
sql | CREATE DOCUMENT TYPE StockItems
      -> rows=1 {"operation":"create document type","typeName":"StockItems","created":true}
sql | INSERT INTO StockItems SET name = 'Lamp', ray = '4.2', salary = 10.5
      -> rows=1 {"name":"Lamp","ray":"4.2","salary":10.5,"@cat":"d","@type":"StockItems","@rid":"#1:0"}
sql | SELECT ray.asDouble() > 3.14 FROM StockItems
      -> CommandSQLParsingException: SQL syntax error at line 1, column 22: no viable alternative at input '.asDouble() >'
sql | SELECT ray.asFloat() > 3.14 FROM StockItems
      -> CommandSQLParsingException: SQL syntax error at line 1, column 21: no viable alternative at input '.asFloat() >'
sql | SELECT salary.asString().indexof('.') > -1 FROM StockItems
      -> CommandSQLParsingException: SQL syntax error at line 1, column 38: no viable alternative at input '.indexof('.') >'
sql | SELECT name.substring( 0, 1 ) = 'L' FROM StockItems
      -> CommandSQLParsingException: SQL syntax error at line 1, column 30: no viable alternative at input '.substring( 0, 1 ) ='
sql | SELECT 1 > 0 AS x
      -> CommandSQLParsingException: SQL syntax error at line 1, column 9: mismatched input '>' expecting {<EOF>, ';'}
sql | SELECT (ray.asDouble() > 3.14) FROM StockItems
      -> rows=1 {"(ray.asDouble() > 3.14)":true}
```

## Cause

A [projectionItem](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLParser.g4#L1390) is `BANG? expression nestedProjection? (AS? identifier)?`; comparison operators belong to boolean conditions (WHERE, parentheses), not to `expression`.

## Expected behavior

The four examples should be written with parentheses or as a WHERE condition (`SELECT FROM StockItems WHERE name.substring(0, 1) = 'L'` parses), or the grammar should accept a comparison as a projection as SQL does. I think the page is what to change.

## Related issues

No issue found for comparison operators in projections.
