The SQL introduction page tells the reader to write `//` for a single line comment. A statement that contains one is a syntax error. The same `//` comments are written inside the SQL examples of the MATCH page and the user functions page, so those examples are rejected as printed too.

The comments the lexer does accept are `/* ... */` and `-- ` (two dashes and a space; `--` followed by a non-space is also an error).

The page ([sql-introduction.adoc line 400](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-introduction.adoc#L400)) says:

> Use `//` for single line comments:

The MATCH page ([sql-match.adoc](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-match.adoc#L284)) writes the comment on the statement line, and the user functions page ([sql-custom-functions.adoc](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-custom-functions.adoc#L84)) starts each of its SQL examples with one:

> MATCH {type: Person, as: a}-->{}-->{as:b} RETURN a, b  //is allowed

> // Simple arithmetic function

## Repro

One Java file against the engine API (`Database`, `database.command(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// The SQL page says `//` starts a single line comment; the lexer only knows `-- ` and `/* */`.
public class SqlLineComment {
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
    run("sql", "SELECT 1 AS x /* block comment */");
    run("sql", "SELECT 1 AS x -- dash comment");
    run("sql", "SELECT 1 AS x --no space after the dashes");
    run("sql", "SELECT 1 AS x // slash comment");
    run("sql", "// slash comment on its own line\nSELECT 1 AS x");
    db.close();
  }
}
```

I ran it against the engine jars of three builds, 26.10.1-SNAPSHOT at b22b5e99547576dc8ce804d22fe9cdca4573cf29 (current main), 26.10.1-SNAPSHOT at 04bb03ebec07fce19101595d65ca1e3bdf516755 and the 26.9.1 release (9cea8e848fa57d275b8d614328245508cd76614a), each on Temurin 25.0.4 with -XX:+UseCompactObjectHeaders and on Temurin 21.0.12. The output below is from main on JDK 25; the other five runs print the same lines (compared line by line, after removing the created flag that 26.9.1 does not print).

```
version 26.10.1-SNAPSHOT build b22b5e99547576dc8ce804d22fe9cdca4573cf29 java 25.0.4
sql | SELECT 1 AS x /* block comment */
      -> rows=1 {"x":1}
sql | SELECT 1 AS x -- dash comment
      -> rows=1 {"x":1}
sql | SELECT 1 AS x --no space after the dashes
      -> CommandSQLParsingException: SQL syntax error at line 1, column 14: mismatched input '--' expecting {<EOF>, ';'}
sql | SELECT 1 AS x // slash comment
      -> CommandSQLParsingException: SQL syntax error at line 1, column 14: mismatched input '/' expecting {<EOF>, ';'}
sql | // slash comment on its own line SELECT 1 AS x
      -> CommandSQLParsingException: SQL syntax error at line 1, column 0: no viable alternative at input '/'
```

## Cause

The SQL lexer defines two comment tokens, [LINE_COMMENT](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLLexer.g4#L532) (which needs `-- `, see also [this line](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLLexer.g4#L533)) and BLOCK_COMMENT. There is no rule for `//`.

## Expected behavior

Either the page should say `-- ` and the examples that use `//` should be rewritten, or the lexer should also accept `//`. I think the page is wrong: the line comment was added for #1835 as `--`.

## Related issues

#1835 (closed) added `--` comments, #570 (closed) asked for comment tokens to be documented, #9045 (open) is about a comment between ORDER and BY. None of them is about `//`.
