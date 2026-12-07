import com.arcadedb.ContextConfiguration;
import com.arcadedb.server.ArcadeDBServer;
import com.mongodb.*;
import com.mongodb.client.*;
import com.mongodb.client.model.*;
import com.mongodb.client.result.*;
import org.bson.*;
import org.bson.types.*;

import java.net.ServerSocket;
import java.util.*;

/** Documents inserted by an upsert whose filter is not a flat equality. Usage: java MongoUpsertFilterSeeding DB_ROOT [REAL_MONGO_PORT]. Runs the ArcadeDB MongoDB plugin in-process; with a port it also runs a real MongoDB 7 and prints both. */
public class MongoUpsertFilterSeeding {
  static Document D(String s) { return Document.parse(s); }
  static String ids(Iterable<Document> it) { StringBuilder sb = new StringBuilder(); for (Document d : it) sb.append(d.get("_id") instanceof ObjectId ? "<oid>" : String.valueOf(d.get("_id"))).append(' '); return sb.toString().trim(); }
  static String find(MongoCollection<Document> c, String filter) { return "[" + ids(c.find(D(filter)).sort(D("{_id:1}"))) + "]"; }
  static String all(MongoCollection<Document> c) { List<Document> l = c.find().sort(D("{_id:1}")).into(new ArrayList<>()); for (Document d : l) if (d.get("_id") instanceof ObjectId) d.put("_id", "<oid>"); return l.toString(); }
  static String res(UpdateResult r) { return "matched=" + r.getMatchedCount() + " modified=" + r.getModifiedCount(); }
  static String stripIds(Iterable<Document> it) { List<Document> l = new ArrayList<>(); for (Document d : it) { d.remove("_id"); l.add(d); } return l.toString(); }
  static String tryInsert(MongoCollection<Document> c, String doc) { try { c.insertOne(D(doc)); return "ok"; } catch (Exception e) { return "ERROR " + (e instanceof MongoException me ? me.getCode() : 0); } }
  static com.arcadedb.database.Database engineDb;
  static boolean isArcade;
  /** the same SQL straight on the ArcadeDB database behind the plugin, only in the ArcadeDB pass */
  static void sql(String label, String q) {
    if (!isArcade) return;
    StringBuilder sb = new StringBuilder();
    try (com.arcadedb.query.sql.executor.ResultSet rs = engineDb.query("sql", q)) {
      while (rs.hasNext()) sb.append(String.valueOf(rs.next().<Object>getProperty("_id"))).append(' ');
    }
    System.out.println("  " + label + " -> [" + sb.toString().trim() + "]");
  }
  static int free() throws Exception { try (ServerSocket s = new ServerSocket(0)) { return s.getLocalPort(); } }

  public static void main(String[] args) throws Exception {
    System.out.println("java " + System.getProperty("java.version") + ", " + com.arcadedb.Constants.getRawVersion());
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "mongo-repro-pw-1234");
    config.setValue("arcadedb.server.httpIncomingPort", free());
    config.setValue("arcadedb.server.plugins", "MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin");
    int port = free();
    config.setValue("arcadedb.mongo.port", port);
    config.setValue("arcadedb.mongo.host", "127.0.0.1");
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    engineDb = server.getOrCreateDatabase("repro");
    try {
      Map<String, MongoClient> clients = new LinkedHashMap<>();
      clients.put("ArcadeDB", MongoClients.create(MongoClientSettings.builder()
          .applyConnectionString(new ConnectionString("mongodb://127.0.0.1:" + port + "/?serverSelectionTimeoutMS=5000"))
          .credential(MongoCredential.createPlainCredential("root", "repro", "mongo-repro-pw-1234".toCharArray())).build()));
      if (args.length > 1)
        clients.put("MongoDB 7", MongoClients.create("mongodb://127.0.0.1:" + args[1] + "/?serverSelectionTimeoutMS=5000"));
      for (Map.Entry<String, MongoClient> e : clients.entrySet()) {
        System.out.println("== " + e.getKey());
        isArcade = e.getKey().equals("ArcadeDB");
        MongoDatabase db = e.getValue().getDatabase("repro");
        try {
          run(db);
        } catch (Throwable t) {
          System.out.println("  EXCEPTION " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0]);
        }
      }
    } finally {
      server.stop();
    }
    System.exit(0);
  }

  static MongoCollection<Document> fresh(MongoDatabase db, String name) {
    db.createCollection(name);
    return db.getCollection(name);
  }

  static void run(MongoDatabase db) {
    MongoCollection<Document> c = fresh(db, "u1");
    for (int i = 0; i < 3; i++)
      c.updateOne(D("{$and:[{j:2},{k:3}]}"), D("{$inc:{n:1}}"), new UpdateOptions().upsert(true));
    System.out.println("  3 x upsert {$and:[{j:2},{k:3}]} $inc n -> " + c.countDocuments() + " documents: " + stripIds(c.find()));
    c = fresh(db, "u2");
    for (int i = 0; i < 3; i++)
      c.updateOne(D("{'a.b':1}"), D("{$inc:{n:1}}"), new UpdateOptions().upsert(true));
    System.out.println("  3 x upsert {'a.b':1} $inc n           -> " + c.countDocuments() + " documents: " + stripIds(c.find()));
    c = fresh(db, "u3");
    c.updateOne(D("{k:{$in:[5]}}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true));
    System.out.println("  upsert {k:{$in:[5]}} $set z            -> " + stripIds(c.find()));
    c = fresh(db, "u4");
    c.updateOne(D("{k:5, j:{$gt:1}}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true));
    System.out.println("  upsert {k:5, j:{$gt:1}} $set z         -> " + stripIds(c.find()));
  }
}
