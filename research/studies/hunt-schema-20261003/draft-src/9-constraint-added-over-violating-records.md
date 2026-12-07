Title: CREATE PROPERTY ... (mandatory true, notnull true) is accepted over records that lack the property, though ALTER PROPERTY refuses the same constraint since #8956, and SQL ORDER BY over an index on it then drops those records; openCypher CREATE CONSTRAINT and ALTER PROPERTY MIN, MAX, and REGEXP skip the check too

#8943 (fixed in #8956) made `ALTER PROPERTY ... MANDATORY true` and `NOTNULL true` check the records already in the type, because the SQL and openCypher planners trust MANDATORY plus NOTNULL to mean that an index on the property holds every record. Declaring the same two constraints in `CREATE PROPERTY` skips that check. In the first repro, five records exist and the fifth has no `v`. `ALTER PROPERTY A.v MANDATORY true` is refused, naming that record. `CREATE PROPERTY C.v INTEGER (mandatory true, notnull true)` over the same five records is accepted, and with an index on `C.v`, `SELECT id FROM C ORDER BY v` and `SELECT id, v FROM C ORDER BY v` return `[1, 2, 3, 4]` and `ORDER BY v DESC` returns `[4, 3, 2, 1]`, while `count(*)` is 5 and `ORDER BY id` returns all five.

The other statements that add a constraint accept records that violate it too, and leave each such record unable to take any update. In the second repro, openCypher `CREATE CONSTRAINT FOR (n:P) REQUIRE n.name IS NOT NULL` and `... IS NODE KEY` are accepted over a node without `name`, after which `SET n.note = 'x'` on that node is refused ("The property 'P.name' is mandatory, but not found on record"). `ALTER PROPERTY ... MIN 10`, `MAX 20`, and `REGEXP '[a-z]+'` are accepted over records holding 5, 25, and `'ABC'`, and `CREATE PROPERTY N.v INTEGER (notnull true)` over a record holding `v = null`, after which `UPDATE ... SET note = 'x'` on each of those records is refused.

The check, `requireExistingRecordsConform()`, is called only from the MANDATORY and NOTNULL branches of `ALTER PROPERTY` ([AlterPropertyStatement.java#L104-L113](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/AlterPropertyStatement.java#L104-L113), [#L163-L176](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/AlterPropertyStatement.java#L163-L176)); its MIN, MAX, and REGEXP branches set the value directly ([#L123-L137](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/AlterPropertyStatement.java#L123-L137)). `CREATE PROPERTY` applies its attributes with `setMandatory()` and `setNotNull()` ([CreatePropertyAttributeStatement.java#L66-L71](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/CreatePropertyAttributeStatement.java#L66-L71)), and so do openCypher's NOT NULL and NODE KEY constraints ([OpenCypherQueryEngine.java#L619-L660](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/opencypher/query/OpenCypherQueryEngine.java#L619-L660)). The SQL planner reads the two flags in `cannotHoldNull()` ([SelectExecutionPlanner.java#L4090-L4095](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/SelectExecutionPlanner.java#L4090-L4095)), and the comment beside the openCypher equivalent states the assumption this breaks: "SQL ALTER PROPERTY refuses to add it over vertices that already violate it (#8943), so only the Java schema API can reach that state" ([CypherOptimizer.java#L403-L406](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/opencypher/optimizer/CypherOptimizer.java#L403-L406)).

The `ORDER BY` answers are new on main: `417314c18` (2026-09-17) and 26.9.1 return all five records for the three `ORDER BY v` queries. Two `git bisect` runs between `417314c18` and `42c57c28d1`, building the engine at each step and running the first repro, name 62124466c9 ("fix(#8664,#8660,#8286): skip the null scan for NOTNULL ordered reads, keep reusing freed bucket pages, scan-resistant statement caches") as the first commit where `SELECT id, v FROM C ORDER BY v` returns four records, and 35eb31ebf8 ("fix(sql,index): #8806 unique prefix lookup lost rows, #8811 ORDER BY index through aliases, #8802 top-K heap + parallel top-K") as the first where `SELECT id FROM C ORDER BY v`, whose sort key is not projected, does. Both read the index alone on the strength of the two constraints, which `CREATE PROPERTY` does not make true of the stored records.

Related: #8943 (fixed in #8956) is this check for `ALTER PROPERTY ... MANDATORY/NOTNULL`; #8664 and #8701 (fixed) are the ordered-read fast paths that trust the two constraints. A value of another type already stored when `CREATE PROPERTY` runs is a separate report.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" CreatePropertyMandatoryOrderBy.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." CreatePropertyMandatoryOrderBy ./db
```

```java
{{CODE:CreatePropertyMandatoryOrderBy}}
```

```java
{{CODE:ConstraintOverViolatingRecords}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:CreatePropertyMandatoryOrderBy}}
```

```
{{OUT:ConstraintOverViolatingRecords}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21 prints the lines above. On main `417314c18` (2026-09-17) and 26.9.1, the first repro answers both `ORDER BY v` queries with `[5, 1, 2, 3, 4]` and `ORDER BY v DESC` with `[4, 3, 2, 1, 5]`, and both `ALTER PROPERTY ... MANDATORY true` statements are accepted (they predate #8956); the rest of the second repro is the same.

**Expected:** every statement that adds MANDATORY, NOTNULL, MIN, MAX, or REGEXP to a property of a type that already has records (`CREATE PROPERTY` with attributes, `ALTER PROPERTY`, openCypher `CREATE CONSTRAINT`) checks those records and is refused, naming the first offending one, as `ALTER PROPERTY` already is for MANDATORY and NOTNULL. An index on the property then never drops a record from `ORDER BY`.
