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

public class MongoImplicitCreate {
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
      String[] names = {"never_created_1", "never_created_2", "never_created_3", "never_created_4"};
      try {
        client.getDatabase("mdb").getCollection(names[0]).insertOne(new Document("_id", 1));
        System.out.println("insertOne into a collection that does not exist: returned normally, count = "
            + client.getDatabase("mdb").getCollection(names[0]).countDocuments());
      } catch (Exception e) {
        System.out.println("insertOne into a collection that does not exist: " + e.getClass().getSimpleName() + ": " + e.getMessage().split("\n")[0]);
      }
      try {
        client.getDatabase("mdb").getCollection(names[1]).insertMany(List.of(new Document("_id", 1), new Document("_id", 2)));
        System.out.println("insertMany into a collection that does not exist: returned normally");
      } catch (Exception e) {
        System.out.println("insertMany into a collection that does not exist: " + e.getClass().getSimpleName() + ": " + e.getMessage().split("\n")[0]);
      }
      try {
        System.out.println("find on a collection that does not exist: " + client.getDatabase("mdb").getCollection(names[2]).find().into(new ArrayList<>()).size() + " documents");
      } catch (Exception e) {
        System.out.println("find on a collection that does not exist: " + e.getClass().getSimpleName());
      }
      try {
        System.out.println("countDocuments on a collection that does not exist: " + client.getDatabase("mdb").getCollection(names[2]).countDocuments());
      } catch (Exception e) {
        System.out.println("countDocuments on a collection that does not exist: " + e.getClass().getSimpleName() + ": " + e.getMessage().split("\n")[0]);
      }
      try {
        var r = client.getDatabase("mdb").getCollection(names[3]).updateOne(new Document("_id", 1), new Document("$set", new Document("a", 1)),
            new com.mongodb.client.model.UpdateOptions().upsert(true));
        System.out.println("updateOne with upsert on a collection that does not exist: upsertedId " + r.getUpsertedId()
            + ", count = " + client.getDatabase("mdb").getCollection(names[3]).countDocuments());
      } catch (Exception e) {
        System.out.println("updateOne with upsert on a collection that does not exist: " + e.getClass().getSimpleName() + ": " + e.getMessage().split("\n")[0]);
      }
    } finally {
      client.close();
      if (server != null) server.stop();
    }
    System.exit(0);
  }
}
