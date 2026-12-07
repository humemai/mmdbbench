Without an index, `p IN (SELECT ...)` compares `p` with the first property of each subquery row through `fieldValue.equals(iValue)`, so two numbers are equal only when their classes and representations are: an Integer 7 is not a Double 7.0 or a Long 7, a BigDecimal 1.50 is not 1.5, and a Double 0.0 is not -0.0. A literal list and `=` compare numbers by value. With one record in `I` (indexed) and in `S` (not indexed) holding k = 7 (INTEGER), l = 7 (LONG), m = 1.5 (DECIMAL), and d = -0.0 (DOUBLE), and a type `Src` holding the same numbers in other classes (each result below is written as query (index answer, scan answer)), the same-class case agrees (`k IN (SELECT k FROM Src)` (index `[1]`, scan `[1]`)) and the others do not: an INTEGER against `kd` = 7.0 (DOUBLE) gives `k IN (SELECT kd FROM Src)` (index `[1]`, scan `[]`), an INTEGER against `kl` = 7 (LONG) `k IN (SELECT kl FROM Src)` (index `[1]`, scan `[]`), a LONG against an INTEGER `l IN (SELECT k FROM Src)` (index `[1]`, scan `[]`), a DECIMAL 1.5 against 1.50 `m IN (SELECT m FROM Src)` (index `[1]`, scan `[]`), and a DOUBLE -0.0 against 0.0 `d IN (SELECT d FROM Src)` (index `[1]`, scan `[]`). The same numbers in a literal list match without the index: `k IN [7.0]` (index `[1]`, scan `[1]`), `m IN [1.50]` (index `[1]`, scan `[1]`), and `d IN [0.0]` (index `[1]`, scan `[1]`). Every value here is a whole number or equal to the stored one, so the conversion of a bound to the key type by an index (#9021 for a fractional bound) does not enter.

In the scan, `IN` against a subquery calls `QueryOperatorEquals.equals(iLeft, o)` for each row `o` ([InCondition.java#L329-L345](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/InCondition.java#L329-L345)); a row that is not a record is routed to `comparesValues` ([QueryOperatorEquals.java#L55-L61](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/QueryOperatorEquals.java#L55-L61)), which ends in `return fieldValue.equals(iValue)` ([QueryOperatorEquals.java#L121-L142](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/QueryOperatorEquals.java#L121-L142)). The comparison returns at that call, before the `Type.numbersEqual` branch of the same method ([L71-L74](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/QueryOperatorEquals.java#L71-L74)) that `=` and the list forms reach. The SQL reference says `IN` matches like `=` and the index: "`stringProp IN [7.0]` does not match `'7'`, exactly like `stringProp = 7.0` and the index" ([sql-where.adoc#L71](https://github.com/ArcadeData/arcadedb-docs/blob/dd1e4abaaaafe63bdc1918e645c4986d7e12b919/src/main/asciidoc/reference/sql/sql-where.adoc#L71)).

The closest issues are #8920 (closed, signed zero: fixed in #8968 for `=`, `IN [list]`, and `NOT IN`, and the subquery form is the row above that still splits), #8913 and #8895 (closed, the list forms of `IN`), #8885 (closed, BigDecimal scale under `=`), and #3565 (closed, `IN (SELECT ...)` with an index returned wrong rows, a different mechanism). I found no issue for the comparison of a subquery's values in a scan.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp 'lib/*' -d cls InSubqueryScanEquality.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' InSubqueryScanEquality ./db
```

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.math.BigDecimal;
import java.util.*;

public class InSubqueryScanEquality {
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
        db.command("sql", "CREATE PROPERTY " + t + ".d DOUBLE");
      }
      for (String p : new String[] { "k", "l", "m", "d" }) db.command("sql", "CREATE INDEX ON I (" + p + ") NOTUNIQUE");
      db.command("sql", "CREATE DOCUMENT TYPE Src");
      db.transaction(() -> {
        for (String t : new String[] { "I", "S" }) db.newDocument(t).set("id", 1, "k", 7, "l", 7L, "m", new BigDecimal("1.5"), "d", -0.0).save();
        db.newDocument("Src").set("k", 7, "kd", 7.0, "kl", 7L, "m", new BigDecimal("1.50"), "d", 0.0).save();
      });
      System.out.println("I and S hold k = 7 (INTEGER), l = 7 (LONG), m = 1.5 (DECIMAL), d = -0.0 (DOUBLE); an index on each property of I, none on S");
      System.out.println("Src holds k = 7 (INTEGER), kd = 7.0 (DOUBLE), kl = 7 (LONG), m = 1.50 (DECIMAL), d = 0.0 (DOUBLE)");
      final String[] wheres = { "k IN (SELECT k FROM Src)", "k IN (SELECT kd FROM Src)", "k IN (SELECT kl FROM Src)", "l IN (SELECT k FROM Src)",
          "m IN (SELECT m FROM Src)", "d IN (SELECT d FROM Src)", "k IN [7.0]", "m IN [1.50]", "d IN [0.0]" };
      for (String where : wheres) {
        final List<Object> idx = new ArrayList<>(), scan = new ArrayList<>();
        for (String t : new String[] { "I", "S" })
          try (ResultSet rs = db.query("sql", "SELECT id FROM " + t + " WHERE " + where)) {
            rs.forEachRemaining(r -> (t.equals("I") ? idx : scan).add(r.getProperty("id")));
          }
        System.out.printf("  WHERE %-28s index %-5s scan %s%n", where, idx, scan);
      }
    }
  }
}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
I and S hold k = 7 (INTEGER), l = 7 (LONG), m = 1.5 (DECIMAL), d = -0.0 (DOUBLE); an index on each property of I, none on S
Src holds k = 7 (INTEGER), kd = 7.0 (DOUBLE), kl = 7 (LONG), m = 1.50 (DECIMAL), d = 0.0 (DOUBLE)
  WHERE k IN (SELECT k FROM Src)     index [1]   scan [1]
  WHERE k IN (SELECT kd FROM Src)    index [1]   scan []
  WHERE k IN (SELECT kl FROM Src)    index [1]   scan []
  WHERE l IN (SELECT k FROM Src)     index [1]   scan []
  WHERE m IN (SELECT m FROM Src)     index [1]   scan []
  WHERE d IN (SELECT d FROM Src)     index [1]   scan []
  WHERE k IN [7.0]                   index [1]   scan [1]
  WHERE m IN [1.50]                  index [1]   scan [1]
  WHERE d IN [0.0]                   index [1]   scan [1]
```

**Versions affected:** main `417314c18` (2026-09-17) and 26.9.1, each on Temurin 25 and 21, print the same rows for the INTEGER, LONG, and DECIMAL lines (`k IN (SELECT kd FROM Src)` (index `[1]`, scan `[]`), `m IN (SELECT m FROM Src)` (index `[1]`, scan `[]`)). They differ on the signed zero, which main changed in #8968: they print `d IN (SELECT d FROM Src)` (index `[]`, scan `[]`) and, for the list, `d IN [0.0]` (index `[]`, scan `[1]`). The same lines print on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.

**Expected:** a subquery's values match like the values of a literal list or a parameter: each of the six subquery rows above returns the record (`[1]`) without the index, as it does with it. In `comparesValues` the comparison can use `QueryOperatorEquals.equals` on the extracted value rather than `equals()`.
