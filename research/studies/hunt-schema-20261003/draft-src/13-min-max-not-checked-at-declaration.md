Title: MIN and MAX are accepted on ARRAY_OF_* properties and with bounds the type cannot read (MAX 'abc' on an INTEGER), and every later write to the property then fails

`CREATE PROPERTY ... (max 3)` is refused on a BOOLEAN ("Maximum value not applicable for type BOOLEAN"), but accepted on an `ARRAY_OF_FLOATS`, and after that every write of an array fails: `float[2]` is refused with "The property 'T1.p' value [F@... is greater than 3", and with `(min 1)` with "is less than 1". A bound the type cannot read is accepted too: `INTEGER (max 'abc')` is created, and writing `1` then fails with `NumberFormatException: For input string: "abc"`; `DATETIME (min 'yesterday')` is created, and writing a date then fails with "has a min that is not a readable date: yesterday".

`LocalProperty.setMax()` and `setMin()` refuse only LINK, BOOLEAN, and EMBEDDED, and parse the bound only for STRING, BINARY, LIST, and MAP ([LocalProperty.java#L246-L294](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/LocalProperty.java#L246-L294)). At write time, `DocumentValidator` has no case for the `ARRAY_OF_*` types and its default case reports a violation for any value ([DocumentValidator.java#L310](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/database/DocumentValidator.java#L310), [#L395](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/database/DocumentValidator.java#L395)), and the INTEGER case parses the bound on every write ([#L250-L254](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/database/DocumentValidator.java#L250-L254)). The comment at [#L526-L530](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/database/DocumentValidator.java#L526-L530) describes the same unconditional default arm for the DATETIME precision types before #8090.

Related: #8090 (fixed) gave the DATETIME_* types their own MIN/MAX case and a readable error for an unreadable date bound; no issue found for ARRAY_OF_* or for checking a bound when it is declared.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" MinMaxDeclaration.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." MinMaxDeclaration ./db
```

```java
{{CODE:MinMaxDeclaration}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:MinMaxDeclaration}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same lines, except that on `417314c18` and 26.9.1 the DATETIME write fails with `NullPointerException: Cannot invoke "Object.getClass()" because "date" is null`.

**Expected:** `CREATE PROPERTY` and `ALTER PROPERTY` refuse a MIN or MAX the type cannot use, as they do for BOOLEAN, and a bound that does not parse for the type; or, for `ARRAY_OF_*`, MIN and MAX bound the number of elements as they do for LIST. A declaration that is accepted never makes every later write fail.
