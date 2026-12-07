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

public class MongoProjectionIgnored {
  static final JsonWriterSettings J = JsonWriterSettings.builder().outputMode(JsonMode.EXTENDED).build();

  static Document insertEmpty(MongoCollection<Document> c) {
    c.insertOne(new Document("_id", 99));
    return c.find(new Document("_id", 99)).first();
  }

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
      c.insertMany(List.of(Document.parse("{_id: 1, name: 'alice', age: 30, tags: ['a']}"), Document.parse("{_id: 2, name: 'bob', age: 25}")));
      System.out.println("find()                      -> " + c.find().sort(Document.parse("{_id: 1}")).first().toJson(J));
      System.out.println("projection {name: 1}        -> " + c.find().sort(Document.parse("{_id: 1}")).projection(Document.parse("{name: 1}")).first().toJson(J));
      System.out.println("projection {name: 1, _id: 0} -> " + c.find().sort(Document.parse("{_id: 1}")).projection(Document.parse("{name: 1, _id: 0}")).first().toJson(J));
      System.out.println("projection {age: 0, tags: 0} -> " + c.find().sort(Document.parse("{_id: 1}")).projection(Document.parse("{age: 0, tags: 0}")).first().toJson(J));
      System.out.println("keys of insertOne({}) read back: " + new java.util.TreeSet<>(insertEmpty(c).keySet()));    } finally {
      client.close();
      if (server != null) server.stop();
    }
    System.exit(0);
  }
}
