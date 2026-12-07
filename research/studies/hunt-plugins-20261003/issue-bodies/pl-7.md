In the MongoDB protocol plugin, `mongodbw`, and the SQL comparison it relies on: On four documents (`age` 30, 25, null, and absent), `find({age: {$ne: 30}})` returns only the `age: 25` document, `$not: {$gt: 26}` and `$not: {$eq: 30}` the same one, `$nin: [25]` only the `age: 30` one, and `$in: [25, null]` only the `age: 25` one, where MongoDB returns the null and the missing document in every case (table below). `deleteMany({age: {$ne: 30}})` deletes 1 document where MongoDB deletes 3, and `{nosuch: {$ne: 1}}` matches nothing where MongoDB matches all four. Two things are mixed here and the saved outputs separate them: `$nin` and `$in: [.., null]` differ from MongoDB on every build tested, and `$ne` and `$not` matched MongoDB on 26.9.1 and no longer do on main (rows below), because the SQL the plugin generates changed meaning for a null operand: `WHERE age <> 30` returned the null and the missing document on 26.9.1 and returns neither on main (`SqlNotEqualNull`, below).

| filter on `[{_id:1,age:30},{_id:2,age:25},{_id:3,age:null},{_id:4}]` | MongoDB 7 | main b22b5e9954 | main cecb369df9 | 26.9.1 |
|---|---|---|---|---|
| `{age: {$ne: 30}}` | 2 3 4 | 2 | 2 | 2 3 4 |
| `{age: {$nin: [25]}}` | 1 3 4 | 1 | 1 | 1 |
| `{age: {$not: {$gt: 26}}}` | 2 3 4 | 2 | 2 | 2 3 4 |
| `{age: {$not: {$eq: 30}}}` | 2 3 4 | 2 | 2 | 2 3 4 |
| `{age: {$in: [25, null]}}` | 2 3 4 | 2 | 2 | 2 |
| `{nosuch: {$ne: 1}}` | 1 2 3 4 | (none) | (none) | 1 2 3 4 |
| `deleteMany {age: {$ne: 30}} deleted` | 3 | 1 | 1 | 3 |
| `left after the deleteMany` | 1 | 1 3 4 | 1 3 4 | 1 |

**Where the SQL answer changed** `git bisect run` (first-parent, the engine built at each step on cores 8-11 with `bisect-test.sh`, running `SqlNotEqualNull` on Temurin 25) between the 26.9.1 release `9cea8e848f` (good) and `b22b5e9954` (bad) ended at the merge `4650a30abd` (PR #8981, "Fix SQL null comparisons, composite SKIP leading nulls, nested distinct keys, hardwired aggregates, string min/max (#8975 #8976 #8977 #8978 #8979)"); the last good step was `ba5696e22d`. Inside that PR the first commit `1f85b25ebf` ("Fix SQL null comparisons ... (#8979)") prints `WHERE age <> 30 -> id 2` and its parent `66541f57d9` prints `id 2 3 4` . So the change is the fix of #8979 (a comparison with a null operand is unknown, not false): intended for SQL, and the plugin's `$ne` and `$not` depended on the old answer.

**Cause on the plugin side:** the translator emits plain comparisons: `$ne` becomes `field <> :p` through `buildEquality` ([`MongoDBToSqlTranslator.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBToSqlTranslator.java#L234-L243), [`$ne`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBToSqlTranslator.java#L138-L139)), `$nin` becomes `field NOT IN :p` ([`MongoDBToSqlTranslator.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBToSqlTranslator.java#L130-L137)) and `$not` becomes `NOT (field op :p)` ([`MongoDBToSqlTranslator.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBToSqlTranslator.java#L86-L108)). MongoDB's semantics are "matches when the field is absent or null" for all of them; SQL's three-valued logic gives unknown for a null operand, so these rows are left out unless the comparison itself treats null as a value (as it did for `<>` on 26.9.1). The translator already special-cases a null *operand* (`$ne: null` becomes `IS NOT NULL`, [`buildEquality`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBToSqlTranslator.java#L222-L243)); a null *field* is the case that is missing.

**Repro 1** (`MongoNotEqualMissing.java`, the plugin through the MongoDB Java driver 5.2.1 with SASL PLAIN; with a second argument it connects to the mongod on that port instead)

```bash
javac -cp 'lib/*:mongo-clib/*' -d cls MongoNotEqualMissing.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:mongo-clib/*:cls' MongoNotEqualMissing /tmp/MongoNotEqualMissing-root
```

The program starts the server in-process with the MongoDB plugin on a free port. On Temurin 21 use the same command without `-XX:+UseCompactObjectHeaders`.

```java
import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.server.ArcadeDBServer;
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.json.JsonMode;
import org.bson.json.JsonWriterSettings;

import java.net.ServerSocket;
import java.util.ArrayList;
import java.util.List;

public class MongoNotEqualMissing {
  static final JsonWriterSettings J = JsonWriterSettings.builder().outputMode(JsonMode.EXTENDED).build();

  static String ids(Iterable<Document> docs) {
    StringBuilder sb = new StringBuilder();
    for (Document d : docs) sb.append(d.get("_id")).append(' ');
    return sb.toString().trim();
  }

  public static void main(String[] args) throws Exception {
    ArcadeDBServer server = null;
    MongoClient client;
    if (args.length > 1) {                                   // a real mongod on this port: no ArcadeDB server
      System.out.println("real mongod on port " + args[1]);
      client = MongoClients.create("mongodb://127.0.0.1:" + args[1] + "/?serverSelectionTimeoutMS=5000");
    } else {
      System.out.println("ArcadeDB " + Constants.getRawVersion() + " (" + Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
      ContextConfiguration config = new ContextConfiguration();
      config.setValue("arcadedb.server.rootPath", args[0]);
      config.setValue("arcadedb.server.rootPassword", "repro-password");
      config.setValue("arcadedb.server.plugins", "MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin");
      int port;
      try (ServerSocket s = new ServerSocket(0)) { port = s.getLocalPort(); }
      config.setValue("arcadedb.mongo.port", port);
      config.setValue("arcadedb.mongo.host", "127.0.0.1");
      server = new ArcadeDBServer(config);
      server.start();
      server.getOrCreateDatabase("mdb");
      // the plugin authenticates with SASL PLAIN only (documented)
      client = MongoClients.create(MongoClientSettings.builder()
          .applyConnectionString(new com.mongodb.ConnectionString("mongodb://127.0.0.1:" + port + "/?serverSelectionTimeoutMS=5000"))
          .credential(MongoCredential.createPlainCredential("root", "mdb", "repro-password".toCharArray())).build());
    }
    try {
      client.getDatabase("mdb").createCollection("c");      // the collection has to exist first: insertOne does not create it here
      MongoCollection<Document> c = client.getDatabase("mdb").getCollection("c");
      c.insertMany(List.of(
          Document.parse("{_id: 1, name: 'a', age: 30}"),
          Document.parse("{_id: 2, name: 'b', age: 25}"),
          Document.parse("{_id: 3, name: 'c', age: null}"),
          Document.parse("{_id: 4, name: 'd'}")));
      String[] filters = {
          "{age: {$ne: 30}}", "{age: {$nin: [25]}}", "{age: {$not: {$gt: 26}}}", "{age: {$not: {$eq: 30}}}",
          "{age: {$in: [25, null]}}", "{nosuch: {$ne: 1}}"};
      for (String f : filters)
        System.out.println("find " + f + " -> _id " + ids(c.find(Document.parse(f)).sort(Document.parse("{_id: 1}"))));
      System.out.println("deleteMany {age: {$ne: 30}} deleted " + c.deleteMany(Document.parse("{age: {$ne: 30}}")).getDeletedCount());
      System.out.println("left: _id " + ids(c.find().sort(Document.parse("{_id: 1}"))));
    } finally {
      client.close();
      if (server != null) server.stop();
    }
    System.exit(0);
  }
}
```

**Output** on main at `b22b5e9954`, Temurin 25:

```
ArcadeDB 26.10.1-SNAPSHOT (b22b5e99547576dc8ce804d22fe9cdca4573cf29), Java 25.0.4
find {age: {$ne: 30}} -> _id 2
find {age: {$nin: [25]}} -> _id 1
find {age: {$not: {$gt: 26}}} -> _id 2
find {age: {$not: {$eq: 30}}} -> _id 2
find {age: {$in: [25, null]}} -> _id 2
find {nosuch: {$ne: 1}} -> _id
deleteMany {age: {$ne: 30}} deleted 1
left: _id 1 3 4
```

**Output** on 26.9.1, Temurin 25:

```
ArcadeDB 26.9.1 (9cea8e848fa57d275b8d614328245508cd76614a), Java 25.0.4
find {age: {$ne: 30}} -> _id 2 3 4
find {age: {$nin: [25]}} -> _id 1
find {age: {$not: {$gt: 26}}} -> _id 2 3 4
find {age: {$not: {$eq: 30}}} -> _id 2 3 4
find {age: {$in: [25, null]}} -> _id 2
find {nosuch: {$ne: 1}} -> _id 1 2 3 4
deleteMany {age: {$ne: 30}} deleted 3
left: _id 1
```

**Control** (the same program against `mongo:7`; the first line names the client jars on the classpath):

```
real mongod on port 24398
find {age: {$ne: 30}} -> _id 2 3 4
find {age: {$nin: [25]}} -> _id 1 3 4
find {age: {$not: {$gt: 26}}} -> _id 2 3 4
find {age: {$not: {$eq: 30}}} -> _id 2 3 4
find {age: {$in: [25, null]}} -> _id 2 3 4
find {nosuch: {$ne: 1}} -> _id 1 2 3 4
deleteMany {age: {$ne: 30}} deleted 3
left: _id 1
```

**Repro 2, the SQL change alone** (`SqlNotEqualNull.java`, embedded, no server; same `lib/`)

```bash
javac -cp 'lib/*' -d cls SqlNotEqualNull.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' SqlNotEqualNull /tmp/SqlNotEqualNull-root
```

```java
import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Map;

public class SqlNotEqualNull {
  static String ids(Database db, String sql, Object... params) {
    StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.query("sql", sql, params)) {
      while (rs.hasNext()) sb.append(rs.next().<Object>getProperty("id")).append(' ');
    }
    return sb.toString().trim();
  }

  public static void main(String[] args) throws Exception {
    System.out.println("ArcadeDB " + Constants.getRawVersion() + " (" + Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
    try (DatabaseFactory f = new DatabaseFactory(args[0] + "/sqlne")) {
      Database db = f.create();
      db.getSchema().createDocumentType("T");
      db.transaction(() -> {
        db.command("sql", "INSERT INTO T SET id = 1, age = 30");
        db.command("sql", "INSERT INTO T SET id = 2, age = 25");
        db.command("sql", "INSERT INTO T SET id = 3, age = null");
        db.command("sql", "INSERT INTO T SET id = 4");
      });
      System.out.println("WHERE age <> 30            -> id " + ids(db, "SELECT FROM T WHERE age <> 30 ORDER BY id"));
      System.out.println("WHERE age <> :p (p = 30)   -> id " + ids(db, "SELECT FROM T WHERE age <> :p ORDER BY id", Map.of("p", 30)));
      System.out.println("WHERE NOT (age > 26)       -> id " + ids(db, "SELECT FROM T WHERE NOT (age > 26) ORDER BY id"));
      System.out.println("WHERE age NOT IN [25]      -> id " + ids(db, "SELECT FROM T WHERE age NOT IN [25] ORDER BY id"));
      System.out.println("WHERE NOT (age = 30)       -> id " + ids(db, "SELECT FROM T WHERE NOT (age = 30) ORDER BY id"));
      db.close();
    }
  }
}
```

**Output** on 26.9.1, Temurin 25:

```
ArcadeDB 26.9.1 (9cea8e848fa57d275b8d614328245508cd76614a), Java 25.0.4
WHERE age <> 30            -> id 2 3 4
WHERE age <> :p (p = 30)   -> id 2 3 4
WHERE NOT (age > 26)       -> id 2 3 4
WHERE age NOT IN [25]      -> id 1
WHERE NOT (age = 30)       -> id 2 3 4
```

**Output** on main `b22b5e9954`, Temurin 25:

```
ArcadeDB 26.10.1-SNAPSHOT (b22b5e99547576dc8ce804d22fe9cdca4573cf29), Java 25.0.4
WHERE age <> 30            -> id 2
WHERE age <> :p (p = 30)   -> id 2
WHERE NOT (age > 26)       -> id 2
WHERE age NOT IN [25]      -> id 1
WHERE NOT (age = 30)       -> id 2
```

**Versions affected:** Repro 1 prints the `main` lines on main `b22b5e9954` and main `cecb369df9` and the `26.9.1` lines on 26.9.1, and Temurin 21 prints the same lines as Temurin 25 for each build . Repro 2: same result on `cecb369df9` as on `b22b5e9954`, Temurin 21 identical to 25: True.

**Expected:** `$ne`, `$nin` and `$not` (and `$in` with null) return the documents whose field is null or missing, as MongoDB does, whatever the SQL engine does with `<>` and `NOT IN` on a null; for example by adding `OR field IS NULL` in the translator.

**Related:** #6748 (`$exists:false` inverted and `$not` emitting invalid SQL, closed; its fix produced the `NOT (...)` form used here), #6952 (a filter on a null-valued field never matched, closed; the equality-with-null case), #6745 (ObjectId `_id` filters, closed), #8151 (siblings without AND, closed). None of them covers the null or missing field under `$ne`, `$nin` or `$not`. Searches run: `mongo $ne`, `mongo $nin`, `mongo $not`, `mongo null`, `mongodb filter missing field`, `mongo three-valued null`, `<> null`, plus the full list of tracker titles containing `MongoDB` (15 issues) or `mongo` (5).
