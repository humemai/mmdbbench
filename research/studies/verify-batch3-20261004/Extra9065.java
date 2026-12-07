import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.server.ArcadeDBServer;
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

import java.net.ServerSocket;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;

/** Extras for #9065 (closing comment: "countDocuments and other reads on a collection that does not exist now return an empty result"):
 *  other reads and writes on a collection that does not exist, then the first insert into a new collection and reads of it. Same server setup as the filed
 *  MongoImplicitCreate. Usage: java Extra9065 ROOT [REAL_MONGO_PORT] */
public class Extra9065 {
  static String t(Callable<Object> c) {
    try {
      return String.valueOf(c.call());
    } catch (Exception e) {
      return e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
    }
  }

  public static void main(String[] args) throws Exception {
    ArcadeDBServer server = null;
    MongoClient client;
    if (args.length > 1) {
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
      client = MongoClients.create(MongoClientSettings.builder()
          .applyConnectionString(new com.mongodb.ConnectionString("mongodb://127.0.0.1:" + port + "/?serverSelectionTimeoutMS=5000"))
          .credential(MongoCredential.createPlainCredential("root", "mdb", "repro-password".toCharArray())).build());
    }
    try {
      MongoDatabase db = client.getDatabase("mdb");
      var m = db.getCollection("missing_x");
      System.out.println("on a collection that does not exist:");
      System.out.println("  estimatedDocumentCount()         " + t(m::estimatedDocumentCount));
      System.out.println("  runCommand({count: missing_x})   " + t(() -> db.runCommand(new Document("count", "missing_x")).toJson()));
      System.out.println("  countDocuments({a: 1})           " + t(() -> m.countDocuments(new Document("a", 1))));
      System.out.println("  find({a: 1})                     " + t(() -> m.find(new Document("a", 1)).into(new ArrayList<>()).size() + " documents"));
      System.out.println("  aggregate([$match {a: 1}])       " + t(() -> m.aggregate(List.of(new Document("$match", new Document("a", 1)))).into(new ArrayList<>()).size() + " documents"));
      System.out.println("  deleteMany({a: 1})               " + t(() -> "deleted " + m.deleteMany(new Document("a", 1)).getDeletedCount()));
      System.out.println("  updateMany({a: 1}, $set b)       " + t(() -> { var r = m.updateMany(new Document("a", 1), new Document("$set", new Document("b", 1))); return "matched " + r.getMatchedCount() + " modified " + r.getModifiedCount(); }));
      var c = db.getCollection("created_by_insert");
      System.out.println("insertOne({_id: 1, a: 1}) on a new collection: " + t(() -> { c.insertOne(new Document("_id", 1).append("a", 1)); return "ok"; }));
      System.out.println("  then find({a: 1})                " + t(() -> c.find(new Document("a", 1)).into(new ArrayList<>()).size() + " documents"));
      System.out.println("  then countDocuments()            " + t(c::countDocuments));
    } finally {
      client.close();
      if (server != null) server.stop();
    }
  }
}
