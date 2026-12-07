Title: A READONLY BINARY or ARRAY_OF_* property blocks every later update of its record, even of other properties: "is immutable and cannot be altered", because the stored array is compared by reference

A READONLY property is meant to keep its value after the record is created. For `BINARY`, `ARRAY_OF_FLOATS`, and `ARRAY_OF_INTEGERS`, it keeps the whole record from being updated: in the repro, each record is created with its READONLY property and `note = 'a'`, and then `UPDATE <rid> SET note = 'b'` and `modify().set("note", "c").save()` are both refused with "The property 'T_BINARY.p' is immutable and cannot be altered. Field value is: [B@...", although `p` is not touched. The same update on a record with a READONLY `STRING` is accepted.

The READONLY check compares the current value with the one in the stored record using `Objects.equals()` ([DocumentValidator.java#L224-L235](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/database/DocumentValidator.java#L224-L235)). For a Java array that is reference equality, so an array that was not touched compares unequal to the stored one, as the repro shows. The [ALTER PROPERTY documentation](https://docs.arcadedb.com/arcadedb/reference/sql/sql-properties.html) describes READONLY as "the property cannot be changed after the creation of the record".

Related: no existing issue found for READONLY with array-valued properties; #4144 (fixed) was a `ClassCastException` in the same check under HA.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" ReadonlyArrayProperty.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." ReadonlyArrayProperty ./db
```

```java
{{CODE:ReadonlyArrayProperty}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:ReadonlyArrayProperty}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** an update that leaves a READONLY array property as it was is accepted, as it is for a STRING; the check compares array contents (`Arrays.equals()`, or `Binary`/`byte[]` content) rather than references.
