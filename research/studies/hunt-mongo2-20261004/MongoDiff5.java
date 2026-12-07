import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.server.ArcadeDBServer;
import com.mongodb.*;
import com.mongodb.client.*;
import com.mongodb.client.model.*;
import com.mongodb.client.result.*;
import com.mongodb.bulk.*;
import org.bson.*;
import org.bson.json.*;
import org.bson.types.*;

import java.net.ServerSocket;
import java.util.*;
import java.util.function.Function;
import java.util.stream.*;

/** Same driver calls against ArcadeDB's MongoDB plugin and a real mongo:7; prints canonical extended JSON of both results. */
public class MongoDiff5 {
  static final JsonWriterSettings J = JsonWriterSettings.builder().outputMode(JsonMode.EXTENDED).build();
  static int same = 0, diff = 0;
  static MongoClient A, R;
  static int seq = 0;
  static String pre;

  static String js(Document d) { return d == null ? "null" : d.toJson(J); }
  static String js(List<Document> l) { StringBuilder sb = new StringBuilder("["); for (Document d : l) { if (sb.length() > 1) sb.append(", "); sb.append(js(d)); } return sb.append("]").toString(); }
  static List<Document> list(FindIterable<Document> f) { List<Document> l = new ArrayList<>(); for (Document d : f) l.add(d); return l; }
  static String err(Throwable e) {
    String code = "";
    if (e instanceof MongoException me) code = " code=" + me.getCode();
    String m = String.valueOf(e.getMessage());
    return "ERROR " + e.getClass().getSimpleName() + code + " : " + (m.length() > 200 ? m.substring(0, 200) : m).replace('\n', ' ');
  }

  interface Body { String run(MongoCollection<Document> c) throws Exception; }
  static List<Document> seed() {
    List<Document> l = new ArrayList<>();
    l.add(Document.parse("{_id:1, name:'alice', age:30, tags:['a','b'], addr:{city:'X', zip:'1'}, score:1.5, active:true}"));
    l.add(Document.parse("{_id:2, name:'bob', age:25, tags:['b'], addr:{city:'Y'}, score:2.5, active:false}"));
    l.add(Document.parse("{_id:3, name:'carol', age:null, score:3.5}"));
    l.add(Document.parse("{_id:4, name:'dave', active:true}"));
    l.add(Document.parse("{_id:5, name:'Eve', age:'40'}"));
    l.add(new Document("_id", 6).append("name", "frank").append("age", 30L).append("tags", Arrays.asList()));
    return l;
  }
  /** a: run with the seeded collection */
  static void t(String label, Body b) { t(label, true, b); }
  static void t(String label, boolean seeded, Body b) {
    String name = "c" + (++seq);
    String[] r = new String[2];
    int i = 0;
    for (MongoClient cl : new MongoClient[] {A, R}) {
      String out;
      try {
        if (!label.startsWith("implicit")) cl.getDatabase("huntdb").createCollection(name);
        MongoCollection<Document> c = cl.getDatabase("huntdb").getCollection(name);
        if (seeded) c.insertMany(seed());
        out = b.run(c);
      } catch (Throwable e) { out = err(e); }
      r[i++] = out;
    }
    String tag;
    if (r[0].equals(r[1])) { tag = "SAME"; same++; }
    else if (r[0].startsWith("ERROR") && r[1].startsWith("ERROR")) { tag = "BOTHERR"; same++; }
    else { tag = "DIFF"; diff++; }
    System.out.println(tag + " " + label + "\n   A=" + r[0] + "\n   R=" + r[1]);
  }
  static String ids(List<Document> l) { StringBuilder sb = new StringBuilder(); for (Document d : l) sb.append(d.get("_id")).append(' '); return sb.toString().trim(); }
  static void q(String filter) { q(filter, null); }
  static void q(String filter, String sort) {
    t("find " + filter + (sort != null ? " sort " + sort : ""), c -> {
      FindIterable<Document> f = c.find(Document.parse(filter));
      f = sort != null ? f.sort(Document.parse(sort)) : f.sort(Document.parse("{_id:1}"));
      return "ids=" + ids(list(f));
    });
  }

  public static void main(String[] args) throws Exception {
    System.out.println("engine " + Constants.getRawVersion() + " " + Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    int realPort = Integer.parseInt(args[1]);
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "huntplug-pw-1234");
    config.setValue("arcadedb.server.httpIncomingPort", free());
    config.setValue("arcadedb.server.plugins", "MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin");
    int mport = free();
    config.setValue("arcadedb.mongo.port", mport);
    config.setValue("arcadedb.mongo.host", "127.0.0.1");
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    server.getOrCreateDatabase("huntdb");
    try {
      A = MongoClients.create(MongoClientSettings.builder()
          .applyConnectionString(new ConnectionString("mongodb://127.0.0.1:" + mport + "/?serverSelectionTimeoutMS=5000"))
          .credential(MongoCredential.createPlainCredential("root", "huntdb", "huntplug-pw-1234".toCharArray())).build());
      R = MongoClients.create("mongodb://127.0.0.1:" + realPort + "/?serverSelectionTimeoutMS=5000");
      for (MongoClient c : new MongoClient[0]) {}
      runCases();
    } finally {
      System.out.println("TOTAL same=" + same + " diff=" + diff);
      server.stop();
    }
    System.exit(0);
  }
  static int free() throws Exception { try (ServerSocket s = new ServerSocket(0)) { return s.getLocalPort(); } }
  static Document D(String s) { return Document.parse(s); }
  static String fi(MongoCollection<Document> c, String f) { return ids(list(c.find(D(f)).sort(D("{_id:1}")))); }
  static String ur(UpdateResult r) { return r.getMatchedCount() + "/" + r.getModifiedCount() + (r.getUpsertedId() != null ? " upserted=" + (r.getUpsertedId() instanceof BsonObjectId ? "oid" : r.getUpsertedId()) : ""); }
  static List<Document> ints(int... v) { List<Document> l = new ArrayList<>(); for (int i : v) l.add(new Document("_id", i).append("n", i)); return l; }
  static String idsT(MongoCollection<Document> c) { StringBuilder sb = new StringBuilder(); for (Document d : list(c.find())) { Object i = d.get("_id"); sb.append(i instanceof ObjectId ? "oid" : i + ":" + i.getClass().getSimpleName()).append(' '); } return sb.toString().trim(); }
  static void runCases() {
    t("ints then insert ObjectId doc: range", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3)); c.insertOne(new Document("n", "gen")); return "gt9=" + fi(c, "{_id:{$gt:9}}").replaceAll("[0-9a-f]{24}", "oid") + " lt20=" + fi(c, "{_id:{$lt:20}}") + " sort=" + ids(list(c.find().sort(D("{_id:1}")))).replaceAll("[0-9a-f]{24}", "oid") + " types=" + idsT(c).replaceAll("oid ", "").length(); });
    t("ints then upsert-generated ObjectId: range", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3)); UpdateResult r = c.updateOne(D("{n:999}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true)); return ur(r) + " gt9=" + fi(c, "{_id:{$gt:9}}").replaceAll("[0-9a-f]{24}", "oid") + " lt20=" + fi(c, "{_id:{$lt:20}}") + " sort=" + ids(list(c.find().sort(D("{_id:1}")))).replaceAll("[0-9a-f]{24}", "oid") + " byid5=" + fi(c, "{_id:5}") + " types=" + idsT(c); });
    t("ints then upsert-generated then delete _id $gt 9", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3)); c.updateOne(D("{n:999}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true)); long d = c.deleteMany(D("{_id:{$gt:9}}")).getDeletedCount(); return "deleted=" + d + " left=" + ids(list(c.find().sort(D("{_id:1}")))).replaceAll("[0-9a-f]{24}", "oid"); });
    t("ints then upsert-generated then update _id $gt 99 no match", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3)); c.updateOne(D("{n:999}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true)); UpdateResult r = c.updateMany(D("{_id:{$gt:99}}"), D("{$set:{hit:1}}")); return ur(r) + " hits=" + fi(c, "{hit:1}").replaceAll("[0-9a-f]{24}", "oid"); });
    t("ints then upsert _id 'str'", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3)); c.updateOne(D("{_id:'abc'}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true)); return "gt9=" + fi(c, "{_id:{$gt:9}}") + " sort=" + ids(list(c.find().sort(D("{_id:1}")))) + " types=" + idsT(c); });
    t("ints then insert string _id", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3)); c.insertOne(new Document("_id", "abc")); return "gt9=" + fi(c, "{_id:{$gt:9}}") + " sort=" + ids(list(c.find().sort(D("{_id:1}")))) + " types=" + idsT(c); });
    t("strings then insert int _id", false, c -> { c.insertMany(Arrays.asList(new Document("_id", "b"), new Document("_id", "a"))); c.insertOne(new Document("_id", 7)); return "gt'a'=" + fi(c, "{_id:{$gt:'a'}}") + " sort=" + ids(list(c.find().sort(D("{_id:1}")))) + " types=" + idsT(c); });
    t("mixed _id then find each", false, c -> { c.insertOne(new Document("_id", 7)); c.insertOne(new Document("_id", "7")); c.insertOne(new Document("_id", 7L)); return "n=" + c.countDocuments(); });
    t("update upsert doc ids after rebuild", false, c -> { c.insertMany(ints(1, 2, 3)); c.updateOne(D("{n:999}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true)); return "types=" + idsT(c) + " find2=" + fi(c, "{_id:2}") + " find2L=" + ids(list(c.find(new Document("_id", 2L)))) + " find'2'=" + ids(list(c.find(new Document("_id", "2")))); });
  }
}
