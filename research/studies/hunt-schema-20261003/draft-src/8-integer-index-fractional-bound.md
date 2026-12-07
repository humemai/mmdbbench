Title: An index on an INTEGER or LONG answers for a bound truncated to the key type: SQL `WHERE i = 12.5` returns the record holding 12, `i >= 12.5` returns 12, `i < 12.5` misses 12, and `l = 1e19` returns Long.MAX_VALUE; openCypher `n.i < 12.5` misses 12 since 179cf8dcdc

A comparison whose bound has a fraction, on an indexed INTEGER, gives other rows than the same comparison without the index. With records holding 11, 12, and 13 in an indexed type `I` and an identical unindexed type `S`, SQL answers `i = 12.5` with `[12]` through the index and `[]` without it, `i >= 12.5` with `[12, 13]` against `[13]`, and `i < 12.5` with `[11]` against `[11, 12]`, both for literals and for a `Double` parameter. On an indexed LONG, `l = ?` with `Double 1.0E19` returns the record holding `9223372036854775807`, which the scan does not. In openCypher, `n.i = 12.5` and `n.i >= 12.5` agree with the scan, and `n.i < 12.5` returns `[11]` through the index and `[11, 12]` without it.

SQL converts a bound to the index key type with `Type.convert()` ([FetchFromIndexStep.java#L690-L697](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/FetchFromIndexStep.java#L690-L697)), which truncates `12.5` to `12` and clamps `1e19` to `Long.MAX_VALUE`. The guard that leaves a lossy bound to the scan, `isLossyBound()` ([SelectExecutionPlanner.java#L5098-L5150](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/SelectExecutionPlanner.java#L5098-L5150), added for #8872 and #8919), covers a `BigDecimal` bound on a non-DECIMAL key and an integer bound past 2^53 on a DOUBLE or 2^24 on a FLOAT. A `Double` bound with a fraction on an INTEGER, SHORT, BYTE, or LONG key, and a `Double` outside the LONG range, are not in it. Its javadoc states the rule these violate: "A key index converts the bound to its key type, so it would answer for the rounded bound, and neither the rows it returns nor the ones it leaves out follow the exact comparison a scan makes."

The openCypher `<` answer is new on main: `417314c18` (2026-09-17) and 26.9.1 return `[11, 12]` through the index. A `git bisect` between `417314c18` and `42c57c28d1`, building the engine at each step and running the repro, names 179cf8dcdc ("fix(#8333): an index range holding a large share of the type gives way to a scan, and is otherwise loaded in physical order") as the first commit that returns `[11]`; af205f05db, which holds its parent a712aa3378 and not 179cf8dcdc, returns `[11, 12]`. The SQL answers are the same on all three versions.

Related: #8919 (fixed in #8968) is the FLOAT case of the same rule; #8970 (open) tracks a parameter bound on a DOUBLE key past 2^53, which `isLossyBound()` cannot judge at planning time; #8999 (merged into #9000) reported the openCypher range drop on an INTEGER type inferred from mixed integer and float data, bisected to the same commit. This report is the same truncation with a declared INTEGER holding only integers, in SQL for literals as well as parameters, on every version tested.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" IntegerIndexFractionalOperand.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." IntegerIndexFractionalOperand ./db
```

```java
{{CODE:IntegerIndexFractionalOperand}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:IntegerIndexFractionalOperand}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21 prints the lines above. Main `417314c18` (2026-09-17) and 26.9.1 print the same SQL lines, and `index [11, 12]` for `WHERE n.i < 12.5`.

**Expected:** an index changes no answer: `i = 12.5` returns no row, `i >= 12.5` returns 13, `i < 12.5` returns 11 and 12 in SQL and openCypher, and `l = 1e19` returns no row, either by leaving such a bound to the scan or by rounding it in the direction of the operator (a `<` bound of 12.5 is `<= 12` on an INTEGER key).
