Title: A scalar written to a LIST OF <number> property is wrapped in a list but not converted: SET longs = 5 is refused ("value of type 'INTEGER' is used") while SET longs = [5] is stored as [5L]

A scalar written to a declared `LIST` property is stored as a one-element list: `INSERT INTO T SET anything = 5` stores `[5]`. For a `LIST OF LONG` or `LIST OF DOUBLE`, a list is converted element by element (`longs = [5]` is stored as `[Long 5]`, `doubles = [5]` as `[Double 5.0]`), but a scalar is wrapped without being converted, and the wrapped element then fails the element check: `longs = 5` and `doubles = 5` are refused with "has been declared as LIST of 'LONG' but a value of type 'INTEGER' is used. Value: [5]". `doubles = 5.0` is accepted because the literal is already a Double. openCypher goes both ways, because `CREATE` and `SET` type the literal `5` differently: `CREATE (:V {ints: 5})` stores `[5]` in a `LIST OF INTEGER` and `MATCH ... SET n.ints = 5` is refused ("a value of type 'LONG' is used"), while `CREATE (:V {longs: 5})` is refused for a `LIST OF LONG` ("a value of type 'INTEGER' is used") and `SET n.longs = 5` stores `[5]`.

The element conversion for a scalar `ofType` runs only when the value is already a collection ([Type.java#L474-L484](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L474-L484)); a scalar falls through to the LIST branch, which wraps it as it is ([#L754-L767](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L754-L767)).

Related: #5261 (fixed) added the element conversion for lists; #7777 (fixed) made the wrapped list mutable; #9002 (open) is a JSON array parameter wrapped into a nested list over HTTP. None covers a scalar on a typed list.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" ScalarIntoListOf.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." ScalarIntoListOf ./db
```

```java
{{CODE:ScalarIntoListOf}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:ScalarIntoListOf}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21 and main `417314c18` (2026-09-17) print the same lines. 26.9.1 prints the same lines except the `doubles = 5.0` line, where the literal `5.0` was a FLOAT and is refused ("a value of type 'FLOAT' is used").

**Expected:** `longs = 5` is stored as `[5L]`, as `longs = [5]` is, or a scalar is refused for every element type alike; either way the answer does not depend on whether the integer arrived as an Integer or a Long, or through `CREATE` or `SET`.
