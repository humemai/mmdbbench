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
