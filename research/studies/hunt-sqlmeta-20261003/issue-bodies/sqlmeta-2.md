A single parameter in parentheses after `IN` is not a list, so the scan evaluates it as a scalar right-hand side and compares it with `Object.equals()`, which is false for a Long and an Integer holding the same number, for two BigDecimals with different scales, and for a `java.util.Date` and the stored DATETIME value. With one record per type holding k = 7 (INTEGER), l = 5 (LONG), m = 1.5 (DECIMAL), and t = 2000-01-01 00:00:00 (DATETIME), an index on each property of `I`, and none on `S` (each result below is written as query (index answer, scan answer)), a Long 7 finds the record through `=` (`k = ?` (index `[1]`, scan `[1]`)), a one-element list (`k IN [?]` (index `[1]`, scan `[1]`)), a list parameter (`k IN ?` (index `[1]`, scan `[1]`)), and two parameters (`k IN (?, ?)` (index `[1]`, scan `[1]`)), but not through one parameter in parentheses without the index: `k IN (?)` (index `[1]`, scan `[]`). The same happens for an Integer 5 against the LONG (`l IN (?)` (index `[1]`, scan `[]`)), a BigDecimal 1.50 against the 1.5 (`m IN (?)` (index `[1]`, scan `[]`)), and a `Date` against the DATETIME (`t IN (?)` (index `[1]`, scan `[]`)), where `=` and `IN [?]` find the record (`t = ?` (index `[1]`, scan `[1]`), `t IN [?]` (index `[1]`, scan `[1]`)).

For a scalar right-hand side, `InCondition` falls back to `CodeUtils.compare(iLeft, iRight)` ([InCondition.java#L348-L351](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/InCondition.java#L348-L351)), which is `first.equals(second)` ([CodeUtils.java#L60-L64](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/utility/CodeUtils.java#L60-L64)). The list forms and `=` go through `QueryOperatorEquals.equals`, which compares two numbers with `Type.numbersEqual` and converts any other right operand to the class of the left one ([QueryOperatorEquals.java#L71-L86](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/QueryOperatorEquals.java#L71-L86)). The SQL reference says `IN` behaves like `=` and the index here: "`stringProp IN [7.0]` does not match `'7'`, exactly like `stringProp = 7.0` and the index" ([sql-where.adoc#L71](https://github.com/ArcadeData/arcadedb-docs/blob/dd1e4abaaaafe63bdc1918e645c4986d7e12b919/src/main/asciidoc/reference/sql/sql-where.adoc#L71)).

The closest issues are #8913 and #8895 (both closed), which are about the list forms `p IN [?]` and `? IN list`; on main the list form agrees with `=` and the index, as the output shows, and this report is the single-parameter form. #4468 (closed) is a collection parameter with `IN :param` through an index, which is a different shape. I found no issue for `IN (?)`.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp 'lib/*' -d cls InSingleParameterScan.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' InSingleParameterScan ./db
```

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.*;

public class InSingleParameterScan {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (String t : new String[] { "I", "S" }) {
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".k INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".l LONG");
        db.command("sql", "CREATE PROPERTY " + t + ".m DECIMAL");
        db.command("sql", "CREATE PROPERTY " + t + ".t DATETIME");
      }
      for (String p : new String[] { "k", "l", "m", "t" }) db.command("sql", "CREATE INDEX ON I (" + p + ") NOTUNIQUE");
      db.transaction(() -> {
        for (String t : new String[] { "I", "S" })
          db.newDocument(t).set("id", 1, "k", 7, "l", 5L, "m", new BigDecimal("1.5"), "t", new Date(946684800000L)).save();
      });
      System.out.println("one record per type: k = 7 (INTEGER), l = 5 (LONG), m = 1.5 (DECIMAL), t = 2000-01-01 00:00:00 (DATETIME); an index on each property of I, none on S");
      final Object[][] forms = { //
          { "k = ?", 7L }, { "k IN (?)", 7L }, { "k IN [?]", 7L }, { "k IN ?", List.of(7L) }, { "k IN (?, ?)", 7L, 8L }, //
          { "l IN (?)", 5 }, { "m IN (?)", new BigDecimal("1.50") }, { "t IN (?)", new Date(946684800000L) }, //
          { "t = ?", new Date(946684800000L) }, { "t IN [?]", new Date(946684800000L) } };
      for (Object[] f : forms) {
        final Object[] params = Arrays.copyOfRange(f, 1, f.length);
        final List<Object> idx = new ArrayList<>(), scan = new ArrayList<>();
        for (String t : new String[] { "I", "S" })
          try (ResultSet rs = db.query("sql", "SELECT id FROM " + t + " WHERE " + f[0], params)) {
            rs.forEachRemaining(r -> (t.equals("I") ? idx : scan).add(r.getProperty("id")));
          }
        System.out.printf("  WHERE %-14s %-48s index %-5s scan %s%n", f[0], Arrays.deepToString(params).replace("java.math.", ""), idx, scan);
      }
    }
  }
}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
one record per type: k = 7 (INTEGER), l = 5 (LONG), m = 1.5 (DECIMAL), t = 2000-01-01 00:00:00 (DATETIME); an index on each property of I, none on S
  WHERE k = ?          [7]                                              index [1]   scan [1]
  WHERE k IN (?)       [7]                                              index [1]   scan []
  WHERE k IN [?]       [7]                                              index [1]   scan [1]
  WHERE k IN ?         [[7]]                                            index [1]   scan [1]
  WHERE k IN (?, ?)    [7, 8]                                           index [1]   scan [1]
  WHERE l IN (?)       [5]                                              index [1]   scan []
  WHERE m IN (?)       [1.50]                                           index [1]   scan []
  WHERE t IN (?)       [Sat Jan 01 00:00:00 UTC 2000]                   index [1]   scan []
  WHERE t = ?          [Sat Jan 01 00:00:00 UTC 2000]                   index [1]   scan [1]
  WHERE t IN [?]       [Sat Jan 01 00:00:00 UTC 2000]                   index [1]   scan [1]
```

**Versions affected:** main `417314c18` (2026-09-17) and 26.9.1, each on Temurin 25 and 21, print the same table line for line apart from the version line, including `k IN (?)` (index `[1]`, scan `[]`) and `t IN (?)` (index `[1]`, scan `[]`). The same lines print on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.

**Expected:** `p IN (?)` answers like `p = ?`, as `p IN [?]` does: every row of the output above returns the record (`[1]`) without the index, as it does with it. In the scalar branch the comparison can use `QueryOperatorEquals.equals` like the list branches.
