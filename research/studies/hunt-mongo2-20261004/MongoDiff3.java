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
public class MongoDiff3 {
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
  static String all(MongoCollection<Document> c) { return js(list(c.find().sort(D("{_id:1}")))); }
  static String fi(MongoCollection<Document> c, String f) { return ids(list(c.find(D(f)).sort(D("{_id:1}")))); }
  static String ur(UpdateResult r) { return r.getMatchedCount() + "/" + r.getModifiedCount() + (r.getUpsertedId() != null ? " upserted=" + r.getUpsertedId() : ""); }
  static String sub(Throwable e) { String s = err(e); return s.length() > 110 ? s.substring(0, 110) : s; }
  static List<Document> ints(int... v) { List<Document> l = new ArrayList<>(); for (int i : v) l.add(new Document("_id", i).append("n", i)); return l; }

  static void runCases() {
    t("int _id sort order", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3, 1000)); return ids(list(c.find().sort(D("{_id:1}")))); });
    t("int _id sort desc", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3, 1000)); return ids(list(c.find().sort(D("{_id:-1}")))); });
    t("int _id $gt 9", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3, 1000)); return fi(c, "{_id:{$gt:9}}"); });
    t("int _id $gt 100", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3, 1000)); return fi(c, "{_id:{$gt:100}}"); });
    t("int _id $lt 20", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3, 1000)); return fi(c, "{_id:{$lt:20}}"); });
    t("int _id $in", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3, 1000)); return fi(c, "{_id:{$in:[10,1000]}}"); });
    t("int _id range both", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3, 1000)); return fi(c, "{_id:{$gte:10,$lte:100}}"); });
    t("int _id deleteMany $gt 100", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3, 1000)); long d = c.deleteMany(D("{_id:{$gt:100}}")).getDeletedCount(); return d + " left=" + ids(list(c.find().sort(D("{_id:1}")))); });
    t("int _id updateMany $lt 20", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3, 1000)); UpdateResult r = c.updateMany(D("{_id:{$lt:20}}"), D("{$set:{hit:1}}")); return ur(r) + " hits=" + fi(c, "{hit:1}"); });
    t("int _id skip/limit pages", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3, 1000)); return ids(list(c.find().sort(D("{_id:1}")).skip(2).limit(2))); });
    t("int _id negative", false, c -> { c.insertMany(ints(-5, 5, -10, 0, 7)); return ids(list(c.find().sort(D("{_id:1}")))) + "|" + fi(c, "{_id:{$lt:0}}"); });
    t("long _id sort", false, c -> { c.insertMany(Arrays.asList(new Document("_id", 5L), new Document("_id", 10L), new Document("_id", 100L), new Document("_id", 20L))); return ids(list(c.find().sort(D("{_id:1}")))) + "|" + fi(c, "{_id:{$gt:9}}"); });
    t("double _id sort", false, c -> { c.insertMany(Arrays.asList(new Document("_id", 5.5), new Document("_id", 10.5), new Document("_id", 100.5), new Document("_id", 20.5))); return ids(list(c.find().sort(D("{_id:1}")))) + "|" + fi(c, "{_id:{$gt:9}}"); });
    t("date _id range", false, c -> { c.insertMany(Arrays.asList(new Document("_id", new Date(5000)), new Document("_id", new Date(10000)), new Document("_id", new Date(100000)))); return ids(list(c.find(new Document("_id", new Document("$gt", new Date(6000)))).sort(D("{_id:1}")))); });
    t("int field sort/range same data", false, c -> { c.insertMany(ints(5, 10, 100, 20, 3, 1000)); return ids(list(c.find().sort(D("{n:1}")))) + "|" + fi(c, "{n:{$gt:9}}") + "|" + fi(c, "{n:{$lt:20}}"); });
    // type coercion
    t("n:5 vs '5' scan", false, c -> { c.insertMany(Arrays.asList(D("{_id:1,n:5}"), D("{_id:2,n:'5'}"), D("{_id:3,n:5.0}"), D("{_id:4,n:true}"), D("{_id:5,n:'true'}"))); return "n5=" + fi(c, "{n:5}") + " nS=" + fi(c, "{n:'5'}") + " in5=" + fi(c, "{n:{$in:[5]}}") + " inS=" + fi(c, "{n:{$in:['5']}}") + " ntrue=" + fi(c, "{n:true}") + " nStrue=" + fi(c, "{n:'true'}") + " ne5=" + fi(c, "{n:{$ne:5}}") + " nin5=" + fi(c, "{n:{$nin:[5]}}"); });
    t("delete n:5 removes string", false, c -> { c.insertMany(Arrays.asList(D("{_id:1,n:5}"), D("{_id:2,n:'5'}"))); long d = c.deleteMany(D("{n:5}")).getDeletedCount(); return d + " left=" + ids(list(c.find())); });
    t("update n:'5' touches number", false, c -> { c.insertMany(Arrays.asList(D("{_id:1,n:5}"), D("{_id:2,n:'5'}"))); UpdateResult r = c.updateMany(D("{n:'5'}"), D("{$set:{hit:1}}")); return ur(r) + " hits=" + fi(c, "{hit:1}"); });
    t("count n:5", false, c -> { c.insertMany(Arrays.asList(D("{_id:1,n:5}"), D("{_id:2,n:'5'}"), D("{_id:3,n:'abc'}"))); return "" + c.countDocuments(D("{n:5}")) + "/" + c.countDocuments(D("{n:'5'}")); });
    t("$gt number vs string", false, c -> { c.insertMany(Arrays.asList(D("{_id:1,n:5}"), D("{_id:2,n:'9'}"), D("{_id:3,n:'abc'}"), D("{_id:4,n:20}"))); return "gt6=" + fi(c, "{n:{$gt:6}}") + " lt100=" + fi(c, "{n:{$lt:100}}") + " gtS=" + fi(c, "{n:{$gt:'5'}}"); });
    t("$gt string vs numbers", false, c -> { c.insertMany(Arrays.asList(D("{_id:1,s:'10'}"), D("{_id:2,s:'9'}"), D("{_id:3,s:100}"), D("{_id:4,s:'b'}"))); return "gt'9'=" + fi(c, "{s:{$gt:'9'}}") + " lt'b'=" + fi(c, "{s:{$lt:'b'}}"); });
    t("date vs number", false, c -> { c.insertMany(Arrays.asList(new Document("_id", 1).append("d", new Date(5000)), new Document("_id", 2).append("d", 5000), new Document("_id", 3).append("d", 5000L))); return "eq=" + ids(list(c.find(new Document("d", new Date(5000))).sort(D("{_id:1}")))) + " gt=" + ids(list(c.find(new Document("d", new Document("$gt", new Date(1000)))).sort(D("{_id:1}")))); });
    t("bool vs number gt", false, c -> { c.insertMany(Arrays.asList(D("{_id:1,b:true}"), D("{_id:2,b:false}"), D("{_id:3,b:1}"), D("{_id:4,b:0}"))); return "b=true:" + fi(c, "{b:true}") + " b=1:" + fi(c, "{b:1}") + " b=false:" + fi(c, "{b:false}") + " b=0:" + fi(c, "{b:0}") + " gtm1=" + fi(c, "{b:{$gt:-1}}") + " lt1=" + fi(c, "{b:{$lt:1}}"); });
    // arrays
    List<Document> arr = Arrays.asList(D("{_id:1,tags:['a','b']}"), D("{_id:2,tags:['b']}"), D("{_id:3,tags:[]}"), D("{_id:4}"), D("{_id:5,tags:'a'}"), D("{_id:6,tags:[1,2,3]}"), D("{_id:7,tags:[{k:1},{k:2}]}"));
    for (String f : new String[] {"{tags:'a'}", "{tags:{$in:['a']}}", "{tags:{$nin:['a']}}", "{tags:{$ne:'a'}}", "{tags:{$all:['a','b']}}", "{tags:{$size:2}}", "{tags:{$size:0}}", "{tags:{$elemMatch:{$gt:1}}}", "{tags:{$gt:1}}", "{'tags.0':'a'}", "{'tags.k':1}", "{tags:['b']}", "{tags:{$exists:true}}", "{tags:{$not:{$size:0}}}", "{tags:2}", "{tags:{$lt:3}}"})
      t("array " + f, false, c -> { c.insertMany(arr); return fi(c, f); });
    t("deleteMany tags $ne a", false, c -> { c.insertMany(arr); long d = c.deleteMany(D("{tags:{$ne:'a'}}")).getDeletedCount(); return d + " left=" + ids(list(c.find().sort(D("{_id:1}")))); });
    t("deleteMany tags $nin [a]", false, c -> { c.insertMany(arr); long d = c.deleteMany(D("{tags:{$nin:['a']}}")).getDeletedCount(); return d + " left=" + ids(list(c.find().sort(D("{_id:1}")))); });
    t("updateMany tags a", false, c -> { c.insertMany(arr); UpdateResult r = c.updateMany(D("{tags:'a'}"), D("{$set:{hit:1}}")); return ur(r) + " hits=" + fi(c, "{hit:1}"); });
    // $inc on non numeric
    t("$inc string", false, c -> { c.insertOne(D("{_id:1,s:'abc', t:'5', b:true, a:[1], o:{x:1}, z:null}")); StringBuilder sb = new StringBuilder(); for (String f : new String[] {"s", "t", "b", "a", "o", "z"}) { try { c.updateOne(D("{_id:1}"), new Document("$inc", new Document(f, 1))); sb.append(f).append(" ok;"); } catch (Exception e) { sb.append(f).append(" err;"); } } return sb + " " + all(c); });
    t("$inc non-numeric amount", false, c -> { c.insertOne(D("{_id:1,n:5}")); StringBuilder sb = new StringBuilder(); for (String v : new String[] {"'x'", "null", "true", "[1]", "{a:1}"}) { try { c.updateOne(D("{_id:1}"), D("{$inc:{n:" + v + "}}")); sb.append(v).append(" ok;"); } catch (Exception e) { sb.append(v).append(" err;"); } } return sb + " " + all(c); });
    // $exists nested vs scalar parent
    t("exists on scalar parent", false, c -> { c.insertMany(Arrays.asList(D("{_id:1,a:5}"), D("{_id:2,a:{b:1}}"), D("{_id:3}"))); return "ab=" + fi(c, "{'a.b':{$exists:true}}") + " !ab=" + fi(c, "{'a.b':{$exists:false}}") + " ab=1:" + fi(c, "{'a.b':1}"); });
    t("exists nested plain docs", false, c -> { c.insertMany(Arrays.asList(D("{_id:1,a:{b:1}}"), D("{_id:2,a:{c:1}}"), D("{_id:3,a:{}}"))); return "ab=" + fi(c, "{'a.b':{$exists:true}}") + " !ab=" + fi(c, "{'a.b':{$exists:false}}"); });
    // upsert seeding
    t("upsert $and repeat", false, c -> { for (int i = 0; i < 3; i++) c.updateOne(D("{$and:[{j:2},{k:3}]}"), D("{$inc:{n:1}}"), new UpdateOptions().upsert(true)); return "n=" + c.countDocuments() + " matching=" + c.countDocuments(D("{j:2,k:3}")); });
    t("upsert nested key repeat", false, c -> { for (int i = 0; i < 3; i++) c.updateOne(D("{'a.b':1}"), D("{$inc:{n:1}}"), new UpdateOptions().upsert(true)); List<Document> l = list(c.find()); for (Document d : l) d.remove("_id"); return "n=" + c.countDocuments() + " " + js(l); });
    t("upsert $or filter", false, c -> { c.updateOne(D("{$or:[{j:2},{k:3}]}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true)); List<Document> l = list(c.find()); for (Document d : l) d.remove("_id"); return js(l); });
    t("upsert $gt filter then repeat", false, c -> { for (int i = 0; i < 2; i++) c.updateOne(D("{k:{$gt:5}}"), D("{$inc:{n:1}}"), new UpdateOptions().upsert(true)); List<Document> l = list(c.find()); for (Document d : l) d.remove("_id"); return js(l); });
    t("upsert $in filter", false, c -> { c.updateOne(D("{k:{$in:[5]}}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true)); List<Document> l = list(c.find()); for (Document d : l) d.remove("_id"); return js(l); });
    t("upsert eq-op filter", false, c -> { c.updateOne(D("{k:{$eq:5}}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true)); List<Document> l = list(c.find()); for (Document d : l) d.remove("_id"); return js(l); });
    // modified counts
    t("modified counts", c -> { StringBuilder sb = new StringBuilder(); String[][] us = {{"{_id:1}", "{$set:{age:30}}"}, {"{_id:1}", "{$set:{age:31}}"}, {"{_id:1}", "{$inc:{age:0}}"}, {"{_id:1}", "{$unset:{nothere:1}}"}, {"{_id:1}", "{$set:{name:'alice'}}"}, {"{_id:1}", "{$set:{tags:['a','b']}}"}, {"{_id:1}", "{$set:{addr:{city:'X',zip:'1'}}}"}, {"{_id:1}", "{$set:{'addr.city':'X'}}"}}; for (String[] u : us) sb.append(ur(c.updateOne(D(u[0]), D(u[1])))).append(' '); sb.append("replace-same=" + ur(c.replaceOne(D("{_id:2}"), D("{name:'bob',age:25,tags:['b'],addr:{city:'Y'},score:2.5,active:false}")))); return sb.toString(); });
    t("updateMany modified counts", c -> { UpdateResult a = c.updateMany(D("{}"), D("{$set:{flag:1}}")); UpdateResult b = c.updateMany(D("{}"), D("{$set:{flag:1}}")); return ur(a) + " then " + ur(b); });
  }
}
