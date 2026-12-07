In the MongoDB protocol plugin, `mongodbw`: `insertOne` of `{_id: 1}` after a document with `_id` 1 exists returns normally, and so does an `insertMany` that carries `_id` 2 twice; afterwards `countDocuments({_id: 1})` and `countDocuments({_id: 2})` are both 2 and the collection holds four documents. A real MongoDB 7 answers E11000 duplicate key for the single insert and a `MongoBulkWriteException` for the batch, and holds two documents (control below). `find()` returns both documents of each pair (last lines of the output).

`insertDocuments` creates a record for each document and saves it ([`MongoDBCollectionWrapper.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBCollectionWrapper.java#L225-L241)); nothing creates or checks a unique index on `_id`, and `createCollection` builds the type without one ([`MongoDBDatabaseWrapper.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBDatabaseWrapper.java#L332-L335)). The `createIndexes` path states that "ArcadeDB has no implicit _id index" ([`MongoDBDatabaseWrapper.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBDatabaseWrapper.java#L355-L356)); the server does map a duplicated-key failure to MongoDB error 11000 ([`MongoDBDatabaseWrapper.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBDatabaseWrapper.java#L225-L240)), so a unique index would have produced the expected error.

**Repro** (`MongoDuplicateId.java`; `lib/` holds the HA-free server jars of one build, `mongo-clib/` the MongoDB Java driver 5.2.1 jars where the repro uses it)

```bash
javac -cp 'lib/*:mongo-clib/*' -d cls MongoDuplicateId.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:mongo-clib/*:cls' MongoDuplicateId /tmp/MongoDuplicateId-root
```

The program starts the server in-process with the MongoDB plugin on a free port and connects the MongoDB Java driver 5.2.1 with SASL PLAIN (the plugin's documented mechanism); with a second argument it connects to the mongod on that port instead. On Temurin 21 use the same command without `-XX:+UseCompactObjectHeaders`.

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

public class MongoDuplicateId {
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
      c.insertOne(new Document("_id", 1).append("v", "first"));
      try {
        c.insertOne(new Document("_id", 1).append("v", "second"));
        System.out.println("insertOne with an existing _id: returned normally");
      } catch (Exception e) {
        System.out.println("insertOne with an existing _id: " + e.getClass().getSimpleName() + ": " + e.getMessage().split("\n")[0]);
      }
      try {
        c.insertMany(List.of(new Document("_id", 2).append("v", "a"), new Document("_id", 2).append("v", "b")));
        System.out.println("insertMany with one _id twice in the batch: returned normally");
      } catch (Exception e) {
        System.out.println("insertMany with one _id twice in the batch: " + e.getClass().getSimpleName());
      }
      System.out.println("documents with _id 1: " + c.countDocuments(new Document("_id", 1)));
      System.out.println("documents with _id 2: " + c.countDocuments(new Document("_id", 2)));
      System.out.println("total documents: " + c.countDocuments());
      List<Document> all = new ArrayList<>();
      c.find().into(all);
      for (Document d : all) System.out.println("  " + d.get("_id") + " " + d.get("v"));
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
insertOne with an existing _id: returned normally
insertMany with one _id twice in the batch: returned normally
documents with _id 1: 2
documents with _id 2: 2
total documents: 4
  1 first
  1 second
  2 a
  2 b
```

**Control**: the same program against `mongo:7` :

```
real mongod on port 27886
insertOne with an existing _id: MongoWriteException: Write operation error on server 127.0.0.1:27886. Write error: WriteError{code=11000, message='E11000 duplicate key error collection: mdb.c index: _id_ dup key: { _id: 1 }', details={}}.
insertMany with one _id twice in the batch: MongoBulkWriteException
documents with _id 1: 1
documents with _id 2: 1
total documents: 2
  1 first
  2 a
```

**Versions affected:** main `b22b5e9954` (engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), main `cecb369df9` (engine build stamp `04bb03ebec`), and the 26.9.1 release (stamp `9cea8e848f`), each on Temurin 25 with `-XX:+UseCompactObjectHeaders` and on Temurin 21: the six runs print identical lines apart from the version line.

**Expected:** the second insert of an existing `_id` fails with duplicate-key error 11000 and stores nothing.

**Related:** #6940 (an upsert filtered on `_id` discards the `_id` and inserts under a random one, so repeating it creates duplicates; closed, and about upsert, not about a plain insert), #6939 (non-ObjectId `_id` made reads throw, closed), #6955 (a plain-inserted 24-hex String `_id` comes back as an ObjectId, closed as a documented limitation), #6941 (insert count). Searches run: `mongo duplicate`, `mongodb duplicate key`, `mongo insert _id`, `mongo unique _id`, `MongoDB wire _id duplicate`, plus the full list of tracker titles containing `MongoDB` (15 issues) or `mongo` (5).
