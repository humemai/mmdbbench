Title: LIST OF <document type> accepts elements that are not documents of that type: [1, "two"] and a map typed Other are stored in a LIST OF Address, while EMBEDDED OF Address refuses the same map

A property declared `LIST OF Address` stores elements of any kind. In the repro, `addresses = [1, "two"]` is stored as `[Integer 1, String two]`, `addresses = [{@type=Other, city=Rome}]` is stored as a plain map that names another type, and `addresses = [{city=Rome}]` is stored as a plain map, through the Java API; SQL `INSERT INTO Person SET addresses = [...]` accepts the typed map and `[1, 'two']` too. The single-valued `EMBEDDED OF Address` property refuses the map typed `Other` with "Embedded type 'Other' is not compatible with the type defined in the schema constraint 'Address'".

For an `ofType` that is not a scalar type name, the LIST check only looks at elements that are already an `EmbeddedDocument` or an `Identifiable` ([DocumentValidator.java#L443-L476](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/database/DocumentValidator.java#L443-L476)); every other element passes. A map element is not turned into an embedded document either: `transformMapToEmbedded()`, which applies `@type` and the declared `ofType` to a map, runs on the property value itself, not on the elements of a list ([MutableDocument.java#L623-L657](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/database/MutableDocument.java#L623-L657)). The [CREATE PROPERTY documentation](https://docs.arcadedb.com/arcadedb/reference/sql/sql-properties.html) describes `LIST OF STRING` as "only allowing list members of type string".

Related: #6819 (fixed) made `EMBEDDED OF <type>` accept a plain map; #5289 (fixed) was Postgres rendering of LIST OF EMBEDDED. Neither covers the validation of list elements against a document type.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" ListOfDocumentType.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." ListOfDocumentType ./db
```

```java
{{CODE:ListOfDocumentType}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:ListOfDocumentType}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** `LIST OF Address` holds Address documents: a number or a string is refused, a map typed `Other` is refused as it is for `EMBEDDED OF Address`, and a plain map becomes an embedded `Address`, as it does for `EMBEDDED OF Address` since #6819.
