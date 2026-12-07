Two projection forms on the SQL projections page are rejected by the parser. `*` is accepted only as the first projection item, and a nested projection cannot follow `*`. The first example also states a result (the record's own `name` wins over the alias), which cannot be reproduced because the statement does not parse.

First form ([sql-projections.adoc line 72](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-projections.adoc#L72)):

> SELECT  "hey" AS name, * FROM Foo

Nested projection on `*` ([line 166](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-projections.adoc#L166)):

> SELECT *:{!@rid,!@type} FROM doc

## Repro

One Java file against the engine API (`Database`, `database.command(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// sql-projections.adoc: `*` after another projection, and the nested projection on `*`.
public class ProjectionStar {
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
    run("sql", "CREATE DOCUMENT TYPE Foo");
    run("sql", "INSERT INTO Foo SET name = 'bar'");
    run("sql", "SELECT *, \"hey\" AS name FROM Foo");
    run("sql", "SELECT  \"hey\" AS name, * FROM Foo");
    run("sql", "SELECT *:{!@rid,!@type} FROM Foo");
    run("sql", "SELECT @this:{!@rid,!@type} FROM Foo");
    db.close();
  }
}
```

I ran it against the engine jars of three builds, 26.10.1-SNAPSHOT at b22b5e99547576dc8ce804d22fe9cdca4573cf29 (current main), 26.10.1-SNAPSHOT at 04bb03ebec07fce19101595d65ca1e3bdf516755 and the 26.9.1 release (9cea8e848fa57d275b8d614328245508cd76614a), each on Temurin 25.0.4 with -XX:+UseCompactObjectHeaders and on Temurin 21.0.12. The output below is from main on JDK 25; the runs that differ from it after removing the created flag are: 26.9.1 on JDK 25, 26.9.1 on JDK 21 (listed under the output).

```
version 26.10.1-SNAPSHOT build b22b5e99547576dc8ce804d22fe9cdca4573cf29 java 25.0.4
sql | CREATE DOCUMENT TYPE Foo
      -> rows=1 {"operation":"create document type","typeName":"Foo","created":true}
sql | INSERT INTO Foo SET name = 'bar'
      -> rows=1 {"name":"bar","@cat":"d","@type":"Foo","@rid":"#1:0"}
sql | SELECT *, "hey" AS name FROM Foo
      -> rows=1 {"@cat":"d","@type":"Foo","@rid":"#1:0","name":"hey"}
sql | SELECT  "hey" AS name, * FROM Foo
      -> CommandSQLParsingException: SQL syntax error at line 1, column 21: mismatched input ',' expecting {<EOF>, ';'}
sql | SELECT *:{!@rid,!@type} FROM Foo
      -> CommandSQLParsingException: SQL syntax error at line 1, column 8: mismatched input ':' expecting {<EOF>, ';'}
sql | SELECT @this:{!@rid,!@type} FROM Foo
      -> rows=1 {"@this":{"name":"bar"}}
```

Lines that differ from the output above (`-` main on JDK 25, `+` the other run):

26.9.1 on JDK 25:

```
-      -> rows=1 {"@cat":"d","@type":"Foo","@rid":"#1:0","name":"hey"}
+      -> rows=1 {"name":"bar","@cat":"d","@type":"Foo","@rid":"#1:0"}
```

26.9.1 on JDK 21:

```
-      -> rows=1 {"@cat":"d","@type":"Foo","@rid":"#1:0","name":"hey"}
+      -> rows=1 {"name":"bar","@cat":"d","@type":"Foo","@rid":"#1:0"}
```

On 26.9.1 the third statement (`SELECT *, "hey" AS name FROM Foo`) returns `"name":"bar"`, so it does not give the `hey` value the page shows; main does. The two syntax errors are the same on all three builds.

## Cause

The [projection rule](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLParser.g4#L1386) is `DISTINCT? (STAR | projectionItem) (COMMA projectionItem)*`: `STAR` can only start the list, and only `projectionItem` can carry a nested projection.

## Expected behavior

Either the grammar should accept `*` at any position and `*:{...}`, or the page should drop the two forms. `SELECT @this:{!@rid,!@type} FROM Foo` (last statement of the output) already gives the result the second example describes.

## Related issues

No open or closed issue found for either form. #7773 (closed) is about `SELECT *, expr AS alias` in Result.toJSON(), the form that does parse.
