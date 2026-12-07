`SELECT id FROM T ORDER /* c */ BY id` fails with `SQL syntax error ... mismatched input 'BY'`. So do `ORDER/**/BY`, `ORDER -- c` followed by a newline and `BY`, `GROUP /* c */ BY` and `GROUP/**/BY`. The same comments are accepted everywhere else in the statement (before ORDER, after BY, after the last token), any run of whitespace between ORDER and BY is accepted (`ORDER \n\t\r\n BY`), and openCypher accepts `ORDER /* c */ BY` and `ORDER // c` plus a newline and `BY` (see the output). A statement and the same statement with a comment in one place should give the same answer.

## Repro

One Java file against the engine API (`Database`, `database.query(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** SQL: a comment between ORDER and BY (or GROUP and BY) is a syntax error, while a comment anywhere else is fine; Cypher accepts it. */
public class OrderByComment {
  static Database db;

  static void run(String lang, String q) {
    String out;
    try (ResultSet rs = db.query(lang, q)) {
      int n = 0; String first = "";
      while (rs.hasNext()) { Result r = rs.next(); if (n++ == 0) first = r.toJSON().toString(); }
      out = "OK rows=" + n + " first=" + first;
    } catch (Throwable t) {
      out = t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0];
    }
    System.out.println(lang + " | " + q.replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r") + "\n      -> " + out);
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.transaction(() -> { for (int i = 3; i >= 1; i--) db.command("sql", "INSERT INTO T SET id = " + i + ", g = " + (i % 2)).close(); });
    // controls
    run("sql", "SELECT id FROM T ORDER BY id");
    run("sql", "SELECT id FROM T ORDER \n\t\r\n BY id");
    run("sql", "SELECT g, count(*) AS c FROM T GROUP BY g ORDER BY g");
    run("sql", "SELECT id FROM T /* c */ ORDER BY /* c */ id /* c */");
    run("sql", "SELECT id FROM T -- c\nORDER BY id");
    // the finding
    run("sql", "SELECT id FROM T ORDER /* c */ BY id");
    run("sql", "SELECT id FROM T ORDER/**/BY id");
    run("sql", "SELECT id FROM T ORDER -- c\nBY id");
    run("sql", "SELECT g, count(*) AS c FROM T GROUP /* c */ BY g");
    run("sql", "SELECT g, count(*) AS c FROM T GROUP/**/BY g");
    // the same shape in openCypher
    run("opencypher", "MATCH (n:T) RETURN n.id AS id ORDER BY id");
    run("opencypher", "MATCH (n:T) RETURN n.id AS id ORDER /* c */ BY id");
    run("opencypher", "MATCH (n:T) RETURN n.id AS id ORDER // c\nBY id");
    db.close();
  }
}
```

## Saved output

Runs were done in a container (`eclipse-temurin:25-jdk` with `-XX:+UseCompactObjectHeaders`, and `eclipse-temurin:21-jdk`), `-Xmx4g`, on the laptop.

### Output on main `cecb369df9` (engine build stamp `04bb03ebec`), Temurin 25

```
version 26.10.1-SNAPSHOT build 04bb03ebec07fce19101595d65ca1e3bdf516755 java 25.0.4
sql | SELECT id FROM T ORDER BY id
      -> OK rows=3 first={"id":1}
sql | SELECT id FROM T ORDER \n\t\r\n BY id
      -> OK rows=3 first={"id":1}
sql | SELECT g, count(*) AS c FROM T GROUP BY g ORDER BY g
      -> OK rows=2 first={"g":0,"c":1}
sql | SELECT id FROM T /* c */ ORDER BY /* c */ id /* c */
      -> OK rows=3 first={"id":1}
sql | SELECT id FROM T -- c\nORDER BY id
      -> OK rows=3 first={"id":1}
sql | SELECT id FROM T ORDER /* c */ BY id
      -> CommandSQLParsingException: SQL syntax error at line 1, column 31: mismatched input 'BY' expecting {<EOF>, ';'}
sql | SELECT id FROM T ORDER/**/BY id
      -> CommandSQLParsingException: SQL syntax error at line 1, column 26: mismatched input 'BY' expecting {<EOF>, ';'}
sql | SELECT id FROM T ORDER -- c\nBY id
      -> CommandSQLParsingException: SQL syntax error at line 2, column 0: mismatched input 'BY' expecting {<EOF>, ';'}
sql | SELECT g, count(*) AS c FROM T GROUP /* c */ BY g
      -> CommandSQLParsingException: SQL syntax error at line 1, column 45: mismatched input 'BY' expecting {<EOF>, ';'}
sql | SELECT g, count(*) AS c FROM T GROUP/**/BY g
      -> CommandSQLParsingException: SQL syntax error at line 1, column 40: mismatched input 'BY' expecting {<EOF>, ';'}
opencypher | MATCH (n:T) RETURN n.id AS id ORDER BY id
      -> OK rows=0 first=
opencypher | MATCH (n:T) RETURN n.id AS id ORDER /* c */ BY id
      -> OK rows=0 first=
opencypher | MATCH (n:T) RETURN n.id AS id ORDER // c\nBY id
      -> OK rows=0 first=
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

The SQL lexer defines ORDER BY and GROUP BY as single tokens that contain whitespace: `ORDER_BY: O R D E R WS+ B Y;` and `GROUP_BY: G R O U P WS+ B Y;` ([SQLLexer.g4#L83-L84](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLLexer.g4#L83-L84)). `WS` is a lexer rule ([#L544](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLLexer.g4#L544)) and comments are separate hidden-channel tokens ([#L532-L538](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLLexer.g4#L532-L538)), so a comment cannot sit inside the token. These are the only two rules that mention `WS` (a `grep -n WS` of the file at that commit: lines 83, 84 and 544).

## Expected

`ORDER /* c */ BY id` returns what `ORDER BY id` returns, as it does in openCypher.

## Related

Tracker searches for 'comment', 'block comment', 'GROUP BY comment', 'ORDER_BY' found nothing on this. #604 (closed, 2022) is a `--` comment at the end of a script, a different case. A metamorphic run of 33,000 SQL and 15,000 openCypher renderings (whitespace, comments, keyword case, parentheses, backticks, operand order, literal forms, parameters) found no other difference once the generator put a plain space after ORDER and GROUP, wrote only `--` and `/* */` comments in SQL (`//` is not an SQL comment) and wrote no hex literals in SQL, which the SQL parser rejects (a separate report).
