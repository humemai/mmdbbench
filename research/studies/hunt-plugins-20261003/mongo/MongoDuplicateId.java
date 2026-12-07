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
