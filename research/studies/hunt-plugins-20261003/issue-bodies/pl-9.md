In the MongoDB protocol plugin, `mongodbw`: `updateOne({_id: 1}, {$set: {'addr.city': 'Z'}})` on `{addr: {city: 'X', zip: '1'}}` leaves `addr.city` at `X` and adds a second, top-level field whose name is the string `addr.city`; a filter on `{'addr.city': 'Z'}` then matches nothing and one on `'X'` still matches. On a document without `a`, `$set: {'a.b.c': 1}` stores a field named `a.b.c` instead of `{a: {b: {c: 1}}}`. A real MongoDB 7 updates the nested field and creates the nested path (control below). The plugin's page lists `$set` as a supported update operator.

`$set` is translated to `MERGE :p0` with the operand map bound whole ([`MongoDBDatabaseWrapper.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBDatabaseWrapper.java#L742-L745)), so the key `addr.city` is merged as one property name; `$unset` and `$inc` quote each segment through `quoteFieldPath` ([`MongoDBDatabaseWrapper.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBDatabaseWrapper.java#L746-L760)).

**Repro** (`MongoSetDottedPath.java`; `lib/` holds the HA-free server jars of one build, `mongo-clib/` the MongoDB Java driver 5.2.1 jars where the repro uses it)

```bash
javac -cp 'lib/*:mongo-clib/*' -d cls MongoSetDottedPath.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:mongo-clib/*:cls' MongoSetDottedPath /tmp/MongoSetDottedPath-root
```

The program starts the server in-process with the MongoDB plugin on a free port and connects the MongoDB Java driver 5.2.1 with SASL PLAIN; with a second argument it connects to the mongod on that port instead. On Temurin 21 use the same command without `-XX:+UseCompactObjectHeaders`.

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

public class MongoSetDottedPath {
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
      c.insertOne(Document.parse("{_id: 1, addr: {city: 'X', zip: '1'}}"));
      c.updateOne(new Document("_id", 1), Document.parse("{$set: {'addr.city': 'Z'}}"));
      System.out.println("after $set 'addr.city': " + c.find(new Document("_id", 1)).first().toJson(J).replaceAll(", \"@(cat|type|rid)\": \"[^\"]*\"", ""));
      System.out.println("find {'addr.city': 'Z'} -> " + c.countDocuments(Document.parse("{'addr.city': 'Z'}")));
      System.out.println("find {'addr.city': 'X'} -> " + c.countDocuments(Document.parse("{'addr.city': 'X'}")));
      c.insertOne(Document.parse("{_id: 2}"));
      c.updateOne(new Document("_id", 2), Document.parse("{$set: {'a.b.c': 1}}"));
      System.out.println("after $set 'a.b.c' on a document without 'a': " + c.find(new Document("_id", 2)).first().toJson(J).replaceAll(", \"@(cat|type|rid)\": \"[^\"]*\"", ""));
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
after $set 'addr.city': {"_id": {"$numberInt": "1"}, "addr": {"city": "X", "zip": "1"}, "addr.city": "Z"}
find {'addr.city': 'Z'} -> 0
find {'addr.city': 'X'} -> 1
after $set 'a.b.c' on a document without 'a': {"_id": {"$numberInt": "2"}, "a.b.c": {"$numberInt": "1"}}
```

**Control**: the same program against `mongo:7` :

```
real mongod on port 28624
after $set 'addr.city': {"_id": {"$numberInt": "1"}, "addr": {"city": "Z", "zip": "1"}}
find {'addr.city': 'Z'} -> 1
find {'addr.city': 'X'} -> 0
after $set 'a.b.c' on a document without 'a': {"_id": {"$numberInt": "2"}, "a": {"b": {"c": {"$numberInt": "1"}}}}
```

**Versions affected:** main `b22b5e9954` (engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), main `cecb369df9` (engine build stamp `04bb03ebec`), and the 26.9.1 release (stamp `9cea8e848f`), each on Temurin 25 with `-XX:+UseCompactObjectHeaders` and on Temurin 21: the six runs print identical lines apart from the version line.

**Expected:** `$set` on a dotted path updates (or creates) the nested field, as `$unset` and `$inc` do here.

**Related:** #6748 (`$exists:false`, `$not` SQL, closed), #6953 (upsert `_id` normalisation, closed). Searches run: `mongo update $set`, `mongo update dotted`, `mongo nested field update`, plus the tracker title lists for `MongoDB` and `mongo`.
