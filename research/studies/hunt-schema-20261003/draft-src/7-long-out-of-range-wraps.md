Title: A LONG property stores a number outside the 64-bit range without an error: BigInteger 12345678901234567890 becomes -6101065172474983726, BigDecimal 1E+20 becomes 7766279631452241920, and 1e19 or Infinity becomes 9223372036854775807, while INTEGER refuses out-of-range values (follow-up to #5905)

Since #5905, an INTEGER, SHORT, or BYTE property refuses a value outside its range. A LONG property still takes any number: in the repro, `BigInteger 12345678901234567890` is stored as `-6101065172474983726` and `BigDecimal 1E+20` as `7766279631452241920` (the low 64 bits), and `Double 1.0E19`, `Infinity`, and `-1.0E19` are clamped to `9223372036854775807` and `-9223372036854775808`. The INTEGER property next to it refuses all six values. In SQL, `INSERT INTO T SET l = 1e19` stores `9223372036854775807`; the integer literal `12345678901234567890` is refused by the parser.

The LONG branch of `Type.convert()` calls `((Number) value).longValue()` after a NaN check and nothing else ([Type.java#L686-L700](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L686-L700)); the comment there reads "LONG never goes through narrowToIntegral() - there is no narrower range to check, it IS the widest integral type". That holds for the integral boxes, but a `BigInteger`, a `BigDecimal`, a `Double`, or a `Float` can be outside the LONG range, and `longValue()` truncates the first two to their low 64 bits and saturates the others. `narrowToIntegral()`, which the narrower types use, already saturates a `BigDecimal` or `BigInteger` beyond the long range before its range check, so the INTEGER property refuses those values instead of wrapping them ([#L1040-L1068](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L1040-L1068)). The [data types table](https://docs.arcadedb.com/arcadedb/reference/datatypes.html) gives LONG the range -2^63 to +2^63-1.

Related: #5905 (fixed) was the same wrap for INTEGER, SHORT, and BYTE; #5970 (fixed) was NaN; #9004 (open) is a JSON integer beyond int64 wrapping in the HTTP parameter parser, before any property conversion; #8974 (open) is LONG overflow in sum() and avg(). This one is the conversion to the declared property type.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" LongOutOfRange.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." LongOutOfRange ./db
```

```java
{{CODE:LongOutOfRange}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:LongOutOfRange}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** a value outside -2^63 to 2^63-1 (and an infinity) is refused for a LONG property with the "out of range for type LONG" error INTEGER gives for its own range, instead of being wrapped or clamped.
