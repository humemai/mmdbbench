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

/** createIndex options: partialFilterExpression, collation, and keys of different BSON types. Usage: java MongoIndexOptions DB_ROOT [REAL_MONGO_PORT]. Runs the ArcadeDB MongoDB plugin in-process; with a port it also runs a real MongoDB 7 and prints both. */
public class MongoIndexOptions {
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
    MongoCollection<Document> c = fresh(db, "x1");
    c.createIndex(D("{e:1}"), new IndexOptions().unique(true).partialFilterExpression(D("{active:true}")));
    System.out.println("  unique partial index on e where active:true");
    for (String d : new String[] {"{_id:1, e:'a', active:true}", "{_id:2, e:'a', active:false}", "{_id:3, e:'a', active:false}", "{_id:4, e:'a', active:true}"})
      System.out.println("    insert " + d + " -> " + tryInsert(c, d));
    c = fresh(db, "x2");
    c.createIndex(D("{e:1}"), new IndexOptions().unique(true));
    System.out.println("  unique index on e");
    for (String d : new String[] {"{_id:1, e:5}", "{_id:2, e:'5'}", "{_id:3, e:true}", "{_id:4, e:'true'}"})
      System.out.println("    insert " + d + " -> " + tryInsert(c, d));
    c = fresh(db, "x3");
    c.createIndex(D("{e:1}"), new IndexOptions().unique(true).collation(Collation.builder().locale("en").collationStrength(CollationStrength.SECONDARY).build()));
    System.out.println("  unique index on e, collation en strength 2 (case-insensitive)");
    for (String d : new String[] {"{_id:1, e:'a'}", "{_id:2, e:'A'}"})
      System.out.println("    insert " + d + " -> " + tryInsert(c, d));
    c = fresh(db, "x4");
    c.insertMany(Arrays.asList(D("{_id:1, name:'alice'}"), D("{_id:2, name:'Bob'}")));
    Collation ci = Collation.builder().locale("en").collationStrength(CollationStrength.SECONDARY).build();
    System.out.println("  find({name:'ALICE'}) with collation en strength 2 -> " + ids(c.find(D("{name:'ALICE'}")).collation(ci)));
    c = fresh(db, "x5");
    for (String s : new String[] {"10", "9", "100"})
      c.insertOne(new Document("_id", s).append("v", s));
    System.out.println("  sort v with collation numericOrdering -> " + ids(c.find().sort(D("{v:1}")).collation(Collation.builder().locale("en").numericOrdering(true).build())));
  }
}
