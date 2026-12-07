In the MongoDB protocol plugin, `mongodbw`: `insertOne({_id: 2, v: Binary(0, [1,2,3])})` returns normally and the stored document has no `v`; the same happens for a BSON regular expression, a timestamp, MinKey, MaxKey and JavaScript code. A UUID-subtype binary survives. The server logs one `WARNING ... The property will be ignored` per dropped value (lines below); the client sees nothing. A real MongoDB 7 stores and returns all of them (control below). The same program shows two conversions that lose the type: a Decimal128 `12345678901234567890.12345` comes back as the double `1.2345678901234567E19`, and an ObjectId stored in a field other than `_id` comes back as the 24-character string. (The last line of the output is the bundled MongoDB library rejecting the deprecated Symbol type (`IllegalArgumentException: unknown type: 0xe` in the server's stderr); it is not part of this report.)

`insertDocuments` converts only `ObjectId` values and hands every other BSON object (`BinData`, `BsonRegularExpression`, `BsonTimestamp`, `MinKey`, `MaxKey`, `BsonJavaScript`) to `record.set` ([`MongoDBCollectionWrapper.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBCollectionWrapper.java#L225-L241)); the engine's serializer skips a property whose value type it does not know and logs a warning ([`BinarySerializer.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/serializer/BinarySerializer.java#L1100-L1108)). On the way out only `_id` is turned back into an ObjectId ([`MongoDBToSqlTranslator.java`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/mongodbw/src/main/java/com/arcadedb/mongo/MongoDBToSqlTranslator.java#L313-L319)).

**Repro** (`MongoBsonTypesDropped.java`; `lib/` holds the HA-free server jars of one build, `mongo-clib/` the MongoDB Java driver 5.2.1 jars where the repro uses it)

```bash
javac -cp 'lib/*:mongo-clib/*' -d cls MongoBsonTypesDropped.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:mongo-clib/*:cls' MongoBsonTypesDropped /tmp/MongoBsonTypesDropped-root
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

public class MongoBsonTypesDropped {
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
      Object[][] values = {
          {"string", "x"}, {"binary (subtype 0)", new org.bson.types.Binary((byte) 0, new byte[] {1, 2, 3})},
          {"binary (subtype 4)", new org.bson.types.Binary((byte) 4, new byte[16])},
          {"regex", new org.bson.BsonRegularExpression("^a", "i")}, {"timestamp", new org.bson.BsonTimestamp(1700000000, 5)},
          {"minKey", new org.bson.types.MinKey()}, {"maxKey", new org.bson.types.MaxKey()},
          {"javascript", new org.bson.types.Code("function(){}")},
          {"decimal128", new org.bson.types.Decimal128(new java.math.BigDecimal("12345678901234567890.12345"))},
          {"objectid", new org.bson.types.ObjectId("507f1f77bcf86cd799439011")},
      };
      int id = 0;
      for (Object[] v : values) {
        c.insertOne(new Document("_id", ++id).append("v", v[1]));
        Document back = c.find(new Document("_id", id)).first();
        System.out.println(v[0] + ": inserted; stored field v = " + (back.containsKey("v") ? back.toJson(J).replaceAll(", \"@(cat|type|rid)\": \"[^\"]*\"", "") : "<field missing>"));
      }
      try {
        c.insertOne(new Document("_id", 99).append("v", new org.bson.types.Symbol("sym")));
        System.out.println("symbol: inserted");
        System.out.println("symbol: stored " + c.find(new Document("_id", 99)).first().toJson(J));
      } catch (Exception e) {
        System.out.println("symbol: " + e.getClass().getSimpleName() + ": " + e.getMessage().split("\n")[0]);
      }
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
string: inserted; stored field v = {"_id": {"$numberInt": "1"}, "v": "x"}
binary (subtype 0): inserted; stored field v = <field missing>
binary (subtype 4): inserted; stored field v = {"_id": {"$numberInt": "3"}, "v": {"$binary": {"base64": "AAAAAAAAAAAAAAAAAAAAAA==", "subType": "04"}}}
regex: inserted; stored field v = <field missing>
timestamp: inserted; stored field v = <field missing>
minKey: inserted; stored field v = <field missing>
maxKey: inserted; stored field v = <field missing>
javascript: inserted; stored field v = <field missing>
decimal128: inserted; stored field v = {"_id": {"$numberInt": "9"}, "v": {"$numberDouble": "1.2345678901234567E19"}}
objectid: inserted; stored field v = {"_id": {"$numberInt": "10"}, "v": "507f1f77bcf86cd799439011"}
symbol: MongoSocketReadException: Prematurely reached end of stream
```

**Control**: the same program against `mongo:7` :

```
real mongod on port 30284
string: inserted; stored field v = {"_id": {"$numberInt": "1"}, "v": "x"}
binary (subtype 0): inserted; stored field v = {"_id": {"$numberInt": "2"}, "v": {"$binary": {"base64": "AQID", "subType": "00"}}}
binary (subtype 4): inserted; stored field v = {"_id": {"$numberInt": "3"}, "v": {"$binary": {"base64": "AAAAAAAAAAAAAAAAAAAAAA==", "subType": "04"}}}
regex: inserted; stored field v = {"_id": {"$numberInt": "4"}, "v": {"$regularExpression": {"pattern": "^a", "options": "i"}}}
timestamp: inserted; stored field v = {"_id": {"$numberInt": "5"}, "v": {"$timestamp": {"t": 1700000000, "i": 5}}}
minKey: inserted; stored field v = {"_id": {"$numberInt": "6"}, "v": {"$minKey": 1}}
maxKey: inserted; stored field v = {"_id": {"$numberInt": "7"}, "v": {"$maxKey": 1}}
javascript: inserted; stored field v = {"_id": {"$numberInt": "8"}, "v": {"$code": "function(){}"}}
decimal128: inserted; stored field v = {"_id": {"$numberInt": "9"}, "v": {"$numberDecimal": "12345678901234567890.12345"}}
objectid: inserted; stored field v = {"_id": {"$numberInt": "10"}, "v": {"$oid": "507f1f77bcf86cd799439011"}}
symbol: inserted
symbol: stored {"_id": {"$numberInt": "99"}, "v": {"$symbol": "sym"}}
```

**Versions affected:** main `b22b5e9954` (engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), main `cecb369df9` (engine build stamp `04bb03ebec`), and the 26.9.1 release (stamp `9cea8e848f`), each on Temurin 25 with `-XX:+UseCompactObjectHeaders` and on Temurin 21: the six runs print identical lines apart from the version line.

**Expected:** each value is stored and returned with its BSON type, or the insert fails with an error naming the unsupported type; not a success reply with the field missing.

**Related:** #4922 (OffsetDateTime silently dropped on write, closed; the same engine behaviour for another type), #4750 (unimplemented CRUD commands in the MongoDB plugin, closed), #6955 and #6939 (the `_id` type round trips, closed). Searches run: `mongo binary`, `mongo BSON`, `mongo decimal128`, `mongo ObjectId field`, `silently dropped property unsupported type`.

**Server log lines for the dropped values**:

```
WARNI [BinaryTypes] Cannot serialize property 'v' of type class de.bwaldvogel.mongo.bson.BinData, value de.bwaldvogel.mongo.bson.BinData@7861. The property will be ignored
WARNI [BinaryTypes] Cannot serialize property 'v' of type class de.bwaldvogel.mongo.bson.BsonRegularExpression, value {"$regex" : "^a", "$options" : "i"}. The property will be ignored
WARNI [BinaryTypes] Cannot serialize property 'v' of type class de.bwaldvogel.mongo.bson.BsonTimestamp, value BsonTimestamp[value=7301444403200000005, seconds=1700000000, inc=5]. The property will be ignored
WARNI [BinaryTypes] Cannot serialize property 'v' of type class de.bwaldvogel.mongo.bson.MinKey, value de.bwaldvogel.mongo.bson.MinKey@69b7875a. The property will be ignored
WARNI [BinaryTypes] Cannot serialize property 'v' of type class de.bwaldvogel.mongo.bson.MaxKey, value de.bwaldvogel.mongo.bson.MaxKey@4730e8fb. The property will be ignored
WARNI [BinaryTypes] Cannot serialize property 'v' of type class de.bwaldvogel.mongo.bson.BsonJavaScript, value de.bwaldvogel.mongo.bson.BsonJavaScript@f354a01a. The property will be ignored
```
