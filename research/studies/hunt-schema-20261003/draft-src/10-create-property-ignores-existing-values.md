Title: CREATE PROPERTY does not check the values already stored, though the documentation says it fails over incompatible ones: an INTEGER is declared over 'abc' and true and a DATETIME over 'not a date', after which CREATE INDEX fails or the index misses the record

The [CREATE PROPERTY documentation](https://docs.arcadedb.com/arcadedb/reference/sql/sql-properties.html) says "When you create a property, ArcadeDB checks the data for property and type. In the event that persistent data contains incompatible values for the specified type, the property creation fails." In the repro, a record holds `v = 'abc'`, `v = true`, or `v = 'not a date'` before `CREATE PROPERTY T.v INTEGER` (or `DATETIME`), and the statement is accepted every time. The records keep the old values (`String abc`, `Boolean true`, `String not a date`) under the new declaration. A following `CREATE INDEX ON T (v)` then either fails (`IndexException`, caused by `NumberFormatException: For input string: "abc"`) or succeeds and answers `WHERE v = true` and `WHERE v = 'not a date'` with 0 rows, where the same query found the record before the index existed.

`CreatePropertyStatement` creates the property and applies its attributes without reading the type's records ([CreatePropertyStatement.java#L99-L108](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/parser/CreatePropertyStatement.java#L99-L108)), and `LocalDocumentType.createProperty()` checks only the schema ([LocalDocumentType.java#L838-L876](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/LocalDocumentType.java#L838-L876)).

Related: #8943 (fixed in #8956) made `ALTER PROPERTY ... MANDATORY/NOTNULL true` check the existing records; #8999 (merged into #9000) is openCypher `CREATE INDEX` declaring a type the existing values do not fit. Neither covers `CREATE PROPERTY` over values of another type.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" CreatePropertyTypeCheck.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." CreatePropertyTypeCheck ./db
```

```java
{{CODE:CreatePropertyTypeCheck}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:CreatePropertyTypeCheck}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** as documented, `CREATE PROPERTY` fails when a stored value cannot be converted to the declared type, naming the record, so a later index never meets a value of another type. Alternatively the documentation should say that existing values are not checked.
