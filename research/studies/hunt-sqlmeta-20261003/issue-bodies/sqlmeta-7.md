The operators section of the SQL reference says of `/`: "The result of a division by zero is NaN" ([sql-syntax.adoc#L493](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql-syntax.adoc#L493)). On a type with one record holding i = 7 (INTEGER), l = 7 (LONG), d = 7.0 (DOUBLE), and m = 7 (DECIMAL), `SELECT i / 0 AS r FROM T     -> ArithmeticErrorException: / by zero`, and the same for `l / 0` and `m / 0`; `SELECT d / 0 AS r FROM T     -> Infinity (Double)`; and `%` by zero fails the same way for INTEGER, LONG, and DECIMAL (`SELECT i % 0 AS r FROM T     -> ArithmeticErrorException: % by zero`) and gives `SELECT d % 0 AS r FROM T     -> NaN (Double)` for a DOUBLE. A constant expression behaves the same (`SELECT 7 / 0 AS r            -> ArithmeticErrorException: / by zero`). Only `0.0 / 0` and a DOUBLE modulo by zero give NaN (`SELECT 0.0 / 0 AS r FROM T   -> NaN (Double)`), and `SELECT 7.0 / 0 AS r FROM T   -> Infinity (Double)`.

The failure is intended: #5163 (closed, filed against openCypher) made integer division and modulo by zero fail the query, and its fix comment says floating-point division by zero is deliberately not an error. The sentence is still in the manual at the docs commit linked above (the docs `main` of 2026-10-03), and I found no issue about it.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp 'lib/*' -d cls DivisionByZero.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' DivisionByZero ./db
```

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.math.BigDecimal;
import java.util.*;

public class DivisionByZero {
  static Database db;

  static void run(String sql) {
    try (ResultSet rs = db.query("sql", sql)) {
      final Result r = rs.next();
      final Object v = r.getProperty("r");
      System.out.printf("  %-28s -> %s%s%n", sql, v, v == null ? "" : " (" + v.getClass().getSimpleName() + ")");
    } catch (Exception e) {
      Throwable c = e;
      while (c.getCause() != null) c = c.getCause();
      System.out.printf("  %-28s -> %s: %s%n", sql, e.getClass().getSimpleName(), c.getMessage());
    }
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db = new DatabaseFactory(args[0]).create();
    db.command("sql", "CREATE DOCUMENT TYPE T").close();
    db.command("sql", "CREATE PROPERTY T.i INTEGER").close();
    db.command("sql", "CREATE PROPERTY T.l LONG").close();
    db.command("sql", "CREATE PROPERTY T.d DOUBLE").close();
    db.command("sql", "CREATE PROPERTY T.m DECIMAL").close();
    db.transaction(() -> db.newDocument("T").set("i", 7, "l", 7L, "d", 7.0, "m", new BigDecimal("7")).save());
    for (String e : new String[] { "i / 0", "l / 0", "d / 0", "m / 0", "i % 0", "l % 0", "d % 0", "m % 0", "7 / 0", "7 % 0", "7.0 / 0", "0.0 / 0" })
      run("SELECT " + e + " AS r FROM T");
    run("SELECT 7 / 0 AS r");
    db.close();
  }
}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
  SELECT i / 0 AS r FROM T     -> ArithmeticErrorException: / by zero
  SELECT l / 0 AS r FROM T     -> ArithmeticErrorException: / by zero
  SELECT d / 0 AS r FROM T     -> Infinity (Double)
  SELECT m / 0 AS r FROM T     -> ArithmeticErrorException: / by zero
  SELECT i % 0 AS r FROM T     -> ArithmeticErrorException: % by zero
  SELECT l % 0 AS r FROM T     -> ArithmeticErrorException: % by zero
  SELECT d % 0 AS r FROM T     -> NaN (Double)
  SELECT m % 0 AS r FROM T     -> ArithmeticErrorException: % by zero
  SELECT 7 / 0 AS r FROM T     -> ArithmeticErrorException: / by zero
  SELECT 7 % 0 AS r FROM T     -> ArithmeticErrorException: % by zero
  SELECT 7.0 / 0 AS r FROM T   -> Infinity (Double)
  SELECT 0.0 / 0 AS r FROM T   -> NaN (Double)
  SELECT 7 / 0 AS r            -> ArithmeticErrorException: / by zero
```

**Versions affected:** main `417314c18` (2026-09-17) and 26.9.1, each on Temurin 25 and 21, print the same lines apart from the version line, for example `SELECT m / 0 AS r FROM T     -> ArithmeticErrorException: / by zero`, with one exception: 26.9.1 prints `SELECT 7.0 / 0 AS r FROM T   -> Infinity (Float)` and `SELECT 0.0 / 0 AS r FROM T   -> NaN (Float)` where main prints `(Double)`. The same lines print on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.

**Expected:** the sentence describes what the engine does: division and modulo by zero of INTEGER, LONG, and DECIMAL values fail with `ArithmeticErrorException`, and DOUBLE division by zero follows IEEE 754 (`7.0 / 0` is Infinity, `0.0 / 0` is NaN).
