`SELECT 0xFF AS r` fails with `CommandSQLParsingException: Invalid integer: 0xFF` (also `0XFFL` and `0x10 + 1`), while `RETURN 0xFF AS r` in openCypher returns 255 and `RETURN 0x10 + 1` returns 17. `SELECT 010 AS r` returns 10 in SQL.

## Repro

One Java file against the engine API (`Database`, `database.query(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** SQL: the lexer defines hexadecimal and octal integer literals, the AST builder converts them with Integer.parseInt / Long.parseLong in radix 10. */
public class HexLiteral {
  static Database db;

  static void run(String lang, String q) {
    String out;
    try (ResultSet rs = db.query(lang, q)) { out = rs.hasNext() ? rs.next().toJSON().toString() : "(no row)"; }
    catch (Throwable t) { out = t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0]; }
    System.out.println(lang + " | " + q + "\n      -> " + out);
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    run("sql", "SELECT 255 AS r");
    run("sql", "SELECT 0xFF AS r");
    run("sql", "SELECT 0XFFL AS r");
    run("sql", "SELECT 0x10 + 1 AS r");
    run("sql", "SELECT 010 AS r");
    run("sql", "SELECT 0 AS r");
    run("opencypher", "RETURN 255 AS r");
    run("opencypher", "RETURN 0xFF AS r");
    run("opencypher", "RETURN 0x10 + 1 AS r");
    run("opencypher", "RETURN 0o17 AS r");
    db.close();
  }
}
```

## Saved output

Runs were done in a container (`eclipse-temurin:25-jdk` with `-XX:+UseCompactObjectHeaders`, and `eclipse-temurin:21-jdk`), `-Xmx4g`, on the laptop.

### Output on main `cecb369df9` (engine build stamp `04bb03ebec`), Temurin 25

```
version 26.10.1-SNAPSHOT build 04bb03ebec07fce19101595d65ca1e3bdf516755 java 25.0.4
sql | SELECT 255 AS r
      -> {"r":255}
sql | SELECT 0xFF AS r
      -> CommandSQLParsingException: Invalid integer: 0xFF
sql | SELECT 0XFFL AS r
      -> CommandSQLParsingException: Invalid integer: 0XFFL
sql | SELECT 0x10 + 1 AS r
      -> CommandSQLParsingException: Invalid integer: 0x10
sql | SELECT 010 AS r
      -> {"r":10}
sql | SELECT 0 AS r
      -> {"r":0}
opencypher | RETURN 255 AS r
      -> {"r":255}
opencypher | RETURN 0xFF AS r
      -> {"r":255}
opencypher | RETURN 0x10 + 1 AS r
      -> {"r":17}
opencypher | RETURN 0o17 AS r
      -> {"r":15}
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

The lexer defines the literal ([SQLLexer.g4#L449-L454](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLLexer.g4#L449-L454): `INTEGER_LITERAL` alternatives `HEX_LITERAL` and `OCTAL_LITERAL`), and `visitIntegerLiteral` converts the token text with `Integer.parseInt(text)` / `Long.parseLong` in radix 10 ([SQLASTBuilder.java#L3365-L3372](https://github.com/ArcadeData/arcadedb/blob/04bb03ebec07fce19101595d65ca1e3bdf516755/engine/src/main/java/com/arcadedb/query/sql/antlr/SQLASTBuilder.java#L3365-L3372)), so every hex token ends in the `NumberFormatException` that is reported as `Invalid integer`. `git log -S HEX_LITERAL` on the lexer names one commit, the one that introduced the ANTLR parser, 7a8f45d453 (2026-01-23, #3195).

## Expected

Either the value 255 (the lexer says the literal exists) or a lexer that does not accept the token. I do not know which the project intends; a grep of the documentation repository (checkout dd1e4ab) for 'hexadecimal' and for `0x` followed by two hex digits found nothing (empty).

## Related

Tracker searches for 'hexadecimal literal', 'hex', and 'Invalid integer': #5852 (closed) is the Long.MIN_VALUE literal also reported as 'Invalid integer', a different input.
