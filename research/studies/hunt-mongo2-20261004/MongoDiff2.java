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
public class MongoDiff2 {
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
  static String ids2(MongoCollection<Document> c, String f) { return fi(c, f); }
  static String ur(UpdateResult r) { return r.getMatchedCount() + "/" + r.getModifiedCount() + (r.getUpsertedId() != null ? " upserted=" + r.getUpsertedId() : ""); }
  static void tu(String label, String filter, String update) {
    t("update " + label, c -> { UpdateResult r = c.updateOne(D(filter), D(update)); return ur(r) + " " + all(c); });
  }
  static void ts(String label, List<Document> docs, String filter) {
    t(label + " " + filter, false, c -> { c.insertMany(docs); return fi(c, filter); });
  }
  static String sub(Throwable e) { String s = err(e); return s.length() > 90 ? s.substring(0, 90) : s; }

  static void runCases() {
    String which = System.getProperty("cases", "all");
    if (which.equals("all") || which.equals("nested")) nested();
    if (which.equals("all") || which.equals("update")) updates();
    if (which.equals("all") || which.equals("cursor")) cursors();
    if (which.equals("all") || which.equals("sort")) sorts();
    if (which.equals("all") || which.equals("id")) ids();
    if (which.equals("all") || which.equals("bulk")) bulk();
    if (which.equals("all") || which.equals("index")) indexes();
    if (which.equals("all") || which.equals("names")) names();
  }

  static void nested() {
    List<Document> nest = Arrays.asList(
        D("{_id:1, a:{b:1, c:{d:'x'}}}"), D("{_id:2, a:{b:2}}"), D("{_id:3, a:5}"), D("{_id:4, z:1}"), D("{_id:5, a:null}"), D("{_id:6, a:{}}"), D("{_id:7, a:{b:null}}"), D("{_id:8, a:[{b:1},{b:9}]}"));
    for (String f : new String[] {"{'a.b':1}", "{'a.b':{$exists:true}}", "{'a.b':{$exists:false}}", "{'a.b':null}", "{'a.b':{$ne:1}}", "{'a.b':{$gt:0}}", "{'a.c.d':'x'}", "{'a.c.d':{$exists:true}}", "{'a.c.d':{$exists:false}}",
        "{'a.c':{$exists:true}}", "{a:{$exists:true}}", "{a:{$exists:false}}", "{a:null}", "{'a.b':{$in:[1,2]}}", "{'a.b':{$nin:[1,2]}}", "{'a.c.d':{$ne:'x'}}"})
      ts("nested", nest, f);
    for (String s : new String[] {"{'a.b':1}", "{'a.b':-1}", "{'a.c.d':1}"})
      t("nested sort " + s, false, c -> { c.insertMany(nest); return ids(list(c.find().sort(D(s)))); });
  }

  static void updates() {
    tu("$inc int", "{_id:1}", "{$inc:{age:5}}");
    tu("$inc neg", "{_id:1}", "{$inc:{age:-40}}");
    tu("$inc double on int", "{_id:1}", "{$inc:{age:0.5}}");
    tu("$inc int on double", "{_id:1}", "{$inc:{score:1}}");
    tu("$inc bool field", "{_id:1}", "{$inc:{active:1}}");
    tu("$inc array field", "{_id:1}", "{$inc:{tags:1}}");
    tu("$inc doc field", "{_id:1}", "{$inc:{addr:1}}");
    tu("$inc zero", "{_id:1}", "{$inc:{age:0}}");
    tu("$inc two fields", "{_id:1}", "{$inc:{age:1, newf:2}}");
    tu("$inc nested missing parent", "{_id:1}", "{$inc:{'x.y.z':3}}");
    tu("$inc on _id", "{_id:1}", "{$inc:{_id:1}}");
    tu("$inc bool amount", "{_id:1}", "{$inc:{age:true}}");
    tu("$inc null amount", "{_id:1}", "{$inc:{age:null}}");
    tu("$inc long max", "{_id:1}", "{$inc:{age:9223372036854775807}}");
    tu("$inc int then long overflow", "{_id:6}", "{$inc:{age:9223372036854775800}}");
    tu("$set multiple", "{_id:1}", "{$set:{age:1, name:'z', 'addr.zip':'9'}}");
    tu("$set empty doc", "{_id:1}", "{$set:{addr:{}}}");
    tu("$set to array", "{_id:1}", "{$set:{age:[1,2]}}");
    tu("$set into scalar parent", "{_id:1}", "{$set:{'name.first':'a'}}");
    tu("$set into array index", "{_id:1}", "{$set:{'tags.0':'z'}}");
    tu("$set into array beyond", "{_id:1}", "{$set:{'tags.5':'z'}}");
    tu("$set to date", "{_id:1}", "{$set:{d:{$date:'2020-01-01T00:00:00Z'}}}");
    tu("$set long", "{_id:1}", "{$set:{n:{$numberLong:'5000000000'}}}");
    tu("$unset multiple", "{_id:1}", "{$unset:{age:'', name:'', nothere:''}}");
    tu("$unset whole sub doc", "{_id:1}", "{$unset:{addr:1}}");
    tu("$unset array elem", "{_id:1}", "{$unset:{'tags.0':1}}");
    tu("$unset nested of missing parent", "{_id:3}", "{$unset:{'a.b.c':1}}");
    tu("$unset _id", "{_id:1}", "{$unset:{_id:1}}");
    tu("$set and $inc same field", "{_id:1}", "{$set:{age:1}, $inc:{age:1}}");
    tu("$set and $unset same field", "{_id:1}", "{$set:{age:1}, $unset:{age:1}}");
    tu("$inc and $set different", "{_id:1}", "{$inc:{age:1}, $set:{name:'q'}}");
    tu("$set empty", "{_id:1}", "{$set:{}}");
    tu("empty update doc", "{_id:1}", "{}");
    tu("$rename", "{_id:1}", "{$rename:{name:'nm'}}");
    tu("$min", "{_id:1}", "{$min:{age:10}}");
    tu("$max", "{_id:1}", "{$max:{age:99}}");
    tu("$mul", "{_id:1}", "{$mul:{age:2}}");
    tu("$currentDate", "{_id:1}", "{$currentDate:{d:true}}");
    tu("$setOnInsert no-insert", "{_id:1}", "{$setOnInsert:{q:1}}");
    tu("$addToSet", "{_id:1}", "{$addToSet:{tags:'z'}}");
    tu("$pull", "{_id:1}", "{$pull:{tags:'a'}}");
    tu("$pop", "{_id:1}", "{$pop:{tags:1}}");
    tu("positional $", "{_id:1, tags:'a'}", "{$set:{'tags.$':'z'}}");
    tu("all positional $[]", "{_id:1}", "{$set:{'tags.$[]':'z'}}");
    t("update with pipeline", c -> { try { UpdateResult r = c.updateOne(D("{_id:1}"), Arrays.asList(D("{$set:{age:7}}"))); return ur(r) + " " + all(c); } catch (Exception e) { return err(e); } });
    t("updateMany $set all", c -> { UpdateResult r = c.updateMany(new Document(), D("{$set:{flag:1}}")); return ur(r) + " " + all(c); });
    t("updateMany none", c -> { UpdateResult r = c.updateMany(D("{_id:99}"), D("{$set:{flag:1}}")); return ur(r); });
    t("updateMany $inc score", c -> { UpdateResult r = c.updateMany(D("{score:{$exists:true}}"), D("{$inc:{score:1}}")); return ur(r) + " " + all(c); });
    t("updateOne first match no sort", c -> { UpdateResult r = c.updateOne(D("{age:{$gte:0}}"), D("{$set:{hit:1}}")); return ur(r) + " hits=" + fi(c, "{hit:1}"); });
    t("update by regex filter", c -> { UpdateResult r = c.updateMany(D("{name:{$regex:'^[ab]'}}"), D("{$set:{hit:1}}")); return ur(r) + " hits=" + fi(c, "{hit:1}"); });
    t("update replacement + $ key mix", c -> { try { UpdateResult r = c.updateOne(D("{_id:1}"), D("{name:'z', $set:{a:1}}")); return ur(r) + " " + all(c); } catch (Exception e) { return err(e); } });
    t("replaceOne with $ key", c -> { try { UpdateResult r = c.replaceOne(D("{_id:1}"), D("{$set:{a:1}}")); return ur(r); } catch (Exception e) { return err(e); } });
    t("replaceOne different _id", c -> { try { UpdateResult r = c.replaceOne(D("{_id:1}"), D("{_id:77, name:'x'}")); return ur(r) + " " + all(c); } catch (Exception e) { return err(e); } });
    t("replaceOne same _id", c -> { try { UpdateResult r = c.replaceOne(D("{_id:1}"), D("{_id:1, name:'x'}")); return ur(r) + " " + all(c); } catch (Exception e) { return err(e); } });
    t("replaceOne upsert", c -> { UpdateResult r = c.replaceOne(D("{_id:77}"), D("{name:'new'}"), new ReplaceOptions().upsert(true)); return ur(r) + " " + all(c); });
    t("replaceOne upsert w/o _id filter", c -> { UpdateResult r = c.replaceOne(D("{name:'nobody'}"), D("{name:'new', k:1}"), new ReplaceOptions().upsert(true)); return r.getMatchedCount() + "/" + r.getModifiedCount() + " n=" + c.countDocuments() + " found=" + c.countDocuments(D("{name:'new'}")); });
    t("upsert $inc on new", false, c -> { UpdateResult r = c.updateOne(D("{_id:'k'}"), D("{$inc:{n:1}}"), new UpdateOptions().upsert(true)); return ur(r) + " " + all(c); });
    t("upsert $setOnInsert", false, c -> { UpdateResult r = c.updateOne(D("{_id:'k'}"), D("{$set:{a:1}, $setOnInsert:{b:2}}"), new UpdateOptions().upsert(true)); return ur(r) + " " + all(c); });
    t("upsert filter ops seeded", false, c -> { UpdateResult r = c.updateOne(D("{k:{$gt:5}, j:1}"), D("{$set:{a:1}}"), new UpdateOptions().upsert(true)); Document d = c.find().first(); d.remove("_id"); return r.getMatchedCount() + "/" + r.getModifiedCount() + " " + js(d); });
    t("upsert filter nested seeded", false, c -> { UpdateResult r = c.updateOne(D("{'a.b':1, j:2}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true)); Document d = c.find().first(); d.remove("_id"); return js(d); });
    t("upsert $and filter", false, c -> { UpdateResult r = c.updateOne(D("{$and:[{j:2},{k:3}]}"), D("{$set:{z:1}}"), new UpdateOptions().upsert(true)); Document d = c.find().first(); d.remove("_id"); return js(d); });
    t("upsert twice same filter", false, c -> { for (int i = 0; i < 3; i++) c.updateOne(D("{k:'same'}"), D("{$inc:{n:1}}"), new UpdateOptions().upsert(true)); List<Document> l = list(c.find()); for (Document d : l) d.remove("_id"); return "n=" + c.countDocuments() + " " + js(l); });
    t("upsert _id in update", false, c -> { try { UpdateResult r = c.updateOne(D("{k:1}"), D("{$set:{_id:5, a:1}}"), new UpdateOptions().upsert(true)); return ur(r) + " " + all(c); } catch (Exception e) { return err(e); } });
    t("upsert generated _id type", false, c -> { UpdateResult r = c.updateOne(D("{k:1}"), D("{$set:{a:1}}"), new UpdateOptions().upsert(true)); return "idType=" + (r.getUpsertedId() == null ? "null" : r.getUpsertedId().getBsonType()) + " stored=" + c.find().first().get("_id").getClass().getSimpleName(); });
    t("upsertMany", c -> { UpdateResult r = c.updateMany(D("{_id:{$gt:100}}"), D("{$set:{a:1}}"), new UpdateOptions().upsert(true)); return r.getMatchedCount() + "/" + r.getModifiedCount() + " n=" + c.countDocuments(); });
    t("findOneAndUpdate return after", c -> js(c.findOneAndUpdate(D("{_id:2}"), D("{$set:{age:99}}"), new FindOneAndUpdateOptions().returnDocument(ReturnDocument.AFTER))));
    t("findOneAndUpdate upsert after", c -> js(c.findOneAndUpdate(D("{_id:50}"), D("{$set:{age:99}}"), new FindOneAndUpdateOptions().returnDocument(ReturnDocument.AFTER).upsert(true))));
    t("findOneAndUpdate sort", c -> js(c.findOneAndUpdate(D("{}"), D("{$set:{hit:1}}"), new FindOneAndUpdateOptions().sort(D("{_id:-1}")))));
    t("findOneAndUpdate no match", c -> js(c.findOneAndUpdate(D("{_id:99}"), D("{$set:{age:99}}"))));
    t("findOneAndDelete sort", c -> js(c.findOneAndDelete(D("{}"), new FindOneAndDeleteOptions().sort(D("{_id:-1}")))));
    t("findOneAndReplace after", c -> js(c.findOneAndReplace(D("{_id:2}"), D("{name:'r'}"), new FindOneAndReplaceOptions().returnDocument(ReturnDocument.AFTER))));
  }

  static void cursors() {
    t("countDocuments filter+skip+limit", c -> "" + c.countDocuments(D("{age:{$gte:25}}"), new CountOptions().skip(1).limit(2)));
    t("estimatedDocumentCount after deletes", c -> { c.deleteMany(D("{_id:{$lt:3}}")); return "" + c.estimatedDocumentCount() + "/" + c.countDocuments(); });
    t("distinct tags (array flatten)", c -> { List<Object> l = new ArrayList<>(); for (Object o : c.distinct("tags", Object.class)) l.add(o); l.sort(Comparator.comparing(String::valueOf)); return l.toString(); });
    t("distinct nested", c -> { List<Object> l = new ArrayList<>(); for (Object o : c.distinct("addr.city", Object.class)) l.add(o); l.sort(Comparator.comparing(String::valueOf)); return l.toString(); });
    t("distinct mixed numeric", false, c -> { c.insertMany(Arrays.asList(new Document("_id", 1).append("n", 1), new Document("_id", 2).append("n", 1L), new Document("_id", 3).append("n", 1.0), new Document("_id", 4).append("n", "1"))); List<Object> l = new ArrayList<>(); for (Object o : c.distinct("n", Object.class)) l.add(o + ":" + o.getClass().getSimpleName()); l.sort(Comparator.comparing(String::valueOf)); return l.toString(); });
    t("1000 docs default batch", false, c -> { List<Document> l = new ArrayList<>(); for (int i = 0; i < 1000; i++) l.add(new Document("_id", i).append("v", i % 7)); c.insertMany(l); int n = 0; long sum = 0; for (Document d : c.find().sort(D("{_id:1}"))) { n++; sum += d.getInteger("_id"); } return n + " " + sum; });
    t("1000 docs batchSize 7 filter", false, c -> { List<Document> l = new ArrayList<>(); for (int i = 0; i < 1000; i++) l.add(new Document("_id", i).append("v", i % 7)); c.insertMany(l); int n = 0; long sum = 0; for (Document d : c.find(D("{v:3}")).batchSize(7).sort(D("{_id:1}"))) { n++; sum += d.getInteger("_id"); } return n + " " + sum; });
    t("1000 docs batchSize 3 skip 10 limit 25", false, c -> { List<Document> l = new ArrayList<>(); for (int i = 0; i < 1000; i++) l.add(new Document("_id", i)); c.insertMany(l); int n = 0; long sum = 0; for (Document d : c.find().batchSize(3).skip(10).limit(25).sort(D("{_id:1}"))) { n++; sum += d.getInteger("_id"); } return n + " " + sum; });
    t("1000 docs no sort batch 50", false, c -> { List<Document> l = new ArrayList<>(); for (int i = 0; i < 1000; i++) l.add(new Document("_id", i)); c.insertMany(l); Set<Integer> s = new TreeSet<>(); int n = 0; for (Document d : c.find().batchSize(50)) { n++; s.add(d.getInteger("_id")); } return n + " distinct=" + s.size(); });
    t("find limit -3", c -> "" + list(c.find().sort(D("{_id:1}")).limit(-3)).size());
    t("find batchSize 1 limit 4", c -> "" + list(c.find().sort(D("{_id:1}")).batchSize(1).limit(4)).size());
    t("delete during iteration", false, c -> { List<Document> l = new ArrayList<>(); for (int i = 0; i < 300; i++) l.add(new Document("_id", i).append("v", 0)); c.insertMany(l); int n = 0; for (Document d : c.find().batchSize(10).sort(D("{_id:1}"))) { n++; if (n == 5) c.deleteMany(D("{_id:{$gte:100}}")); } return "iterated=" + n; });
    t("aggregate $match $count", c -> { try { return js(list2(c.aggregate(Arrays.asList(D("{$match:{age:{$gt:20}}}"), D("{$count:'n'}"))))); } catch (Exception e) { return err(e); } });
    t("aggregate $group $sum", c -> { try { return js(list2(c.aggregate(Arrays.asList(D("{$group:{_id:'$active', n:{$sum:1}}}"), D("{$sort:{_id:1}}"))))); } catch (Exception e) { return err(e); } });
    t("aggregate $sort $limit", c -> { try { return js(list2(c.aggregate(Arrays.asList(D("{$sort:{_id:-1}}"), D("{$limit:2}"), D("{$project:{_id:1}}"))))); } catch (Exception e) { return err(e); } });
    t("aggregate $unwind", c -> { try { return js(list2(c.aggregate(Arrays.asList(D("{$unwind:'$tags'}"), D("{$project:{_id:1, tags:1}}"), D("{$sort:{_id:1, tags:1}}"))))); } catch (Exception e) { return err(e); } });
    t("aggregate $addFields", c -> { try { return js(list2(c.aggregate(Arrays.asList(D("{$addFields:{z:1}}"), D("{$project:{_id:1, z:1}}"), D("{$sort:{_id:1}}"))))); } catch (Exception e) { return err(e); } });
    t("aggregate empty pipeline", c -> { try { return "n=" + list2(c.aggregate(new ArrayList<>())).size(); } catch (Exception e) { return err(e); } });
    t("aggregate unknown stage", c -> { try { return "n=" + list2(c.aggregate(Arrays.asList(D("{$bogusStage:{}}")))).size(); } catch (Exception e) { return err(e); } });
    t("aggregate $match only", c -> { try { return js(list2(c.aggregate(Arrays.asList(D("{$match:{age:{$gt:26}}}"), D("{$project:{_id:1}}"), D("{$sort:{_id:1}}"))))); } catch (Exception e) { return err(e); } });
    t("aggregate $skip", c -> { try { return js(list2(c.aggregate(Arrays.asList(D("{$sort:{_id:1}}"), D("{$skip:4}"), D("{$project:{_id:1}}"))))); } catch (Exception e) { return err(e); } });
  }
  static List<Document> list2(AggregateIterable<Document> f) { List<Document> l = new ArrayList<>(); for (Document d : f) l.add(d); return l; }

  static void sorts() {
    Object[] mix = {"b", 3, null, true, new Date(5), 2.5, "a", new ObjectId("507f1f77bcf86cd799439011"), Arrays.asList(1), new Document("x", 1), new Binary(new byte[] {1}), 7L, false};
    t("sort mixed types asc", false, c -> { int i = 0; for (Object v : mix) c.insertOne(new Document("_id", i++).append("v", v)); c.insertOne(new Document("_id", 99)); return ids(list(c.find().sort(D("{v:1, _id:1}")))); });
    t("sort mixed types desc", false, c -> { int i = 0; for (Object v : mix) c.insertOne(new Document("_id", i++).append("v", v)); c.insertOne(new Document("_id", 99)); return ids(list(c.find().sort(D("{v:-1, _id:1}")))); });
    t("sort strings case/unicode", false, c -> { String[] vs = {"b", "B", "a", "A", "é", "e", "Z", "z", "10", "9", "", " ", "ä", "😀"}; int i = 0; for (String v : vs) c.insertOne(new Document("_id", i++).append("v", v)); return ids(list(c.find().sort(D("{v:1}")))); });
    t("sort numbers int/long/double", false, c -> { Object[] vs = {5, 5L, 5.0, 4.9, 6, -1, 1e20, -0.0, 0, Double.NaN, Double.NEGATIVE_INFINITY}; int i = 0; for (Object v : vs) c.insertOne(new Document("_id", i++).append("v", v)); return ids(list(c.find().sort(D("{v:1, _id:1}")))); });
    t("sort multi key mixed dir", c -> ids(list(c.find().sort(D("{active:-1, age:1, _id:-1}")))));
    t("sort on missing field only", c -> ids(list(c.find().sort(D("{nothere:1, _id:1}")))));
    t("sort by _id mixed types", false, c -> { Object[] vs = {"b", 3, 2.5, new ObjectId("507f1f77bcf86cd799439011"), 7L, "a"}; for (Object v : vs) c.insertOne(new Document("_id", v)); return ids(list(c.find().sort(D("{_id:1}")))); });
    t("range compare bool/number/date/null", false, c -> { Object[] vs = {true, 0, 1, new Date(0), null, "0", false}; int i = 0; for (Object v : vs) c.insertOne(new Document("_id", i++).append("v", v)); return "gt0=" + fi(c, "{v:{$gt:0}}") + " lt1=" + fi(c, "{v:{$lt:1}}") + " gte_false=" + fi(c, "{v:{$gte:false}}") + " gtnull=" + fi(c, "{v:{$gt:null}}") + " ltedate=" + ids(list(c.find(new Document("v", new Document("$lte", new Date(0)))).sort(D("{_id:1}")))); });
  }

  static void ids() {
    for (Object[] tc : new Object[][] {{"int", 1}, {"long", 1L}, {"double", 1.0}, {"string", "1"}, {"bool", true}, {"null", null}, {"uuid-binary", new Binary((byte) 4, new byte[16])}, {"doc", new Document("a", 1)}, {"doc2", new Document("a", 1).append("b", 2)}, {"array", Arrays.asList(1, 2)}, {"date", new Date(1000)}, {"objectid", new ObjectId("507f1f77bcf86cd799439011")}, {"decimal", new Decimal128(1)}, {"emptystr", ""}}) {
      String lab = (String) tc[0]; Object id = tc[1];
      t("_id type " + lab, false, c -> {
        StringBuilder sb = new StringBuilder();
        try { c.insertOne(new Document("_id", id).append("v", 1)); } catch (Exception e) { return "insert " + err(e); }
        sb.append("ins ");
        Document byId = c.find(new Document("_id", id)).first(); sb.append("find=").append(byId == null ? "null" : js(byId));
        sb.append(" upd=").append(c.updateOne(new Document("_id", id), D("{$set:{w:2}}")).getMatchedCount());
        sb.append(" inq=").append(c.countDocuments(new Document("_id", new Document("$in", Arrays.asList(id)))));
        sb.append(" ne=").append(c.countDocuments(new Document("_id", new Document("$ne", id))));
        sb.append(" del=").append(c.deleteOne(new Document("_id", id)).getDeletedCount());
        return sb.toString(); });
    }
    t("_id 1 then 1L", false, c -> { c.insertOne(new Document("_id", 1)); try { c.insertOne(new Document("_id", 1L)); return "second ok n=" + c.countDocuments(); } catch (Exception e) { return sub(e); } });
    t("_id 1 then 1.0", false, c -> { c.insertOne(new Document("_id", 1)); try { c.insertOne(new Document("_id", 1.0)); return "second ok n=" + c.countDocuments(); } catch (Exception e) { return sub(e); } });
    t("_id 1 and '1' coexist, find 1", false, c -> { c.insertOne(new Document("_id", 1)); c.insertOne(new Document("_id", "1")); return "n=" + c.countDocuments() + " f1=" + fi(c, "{_id:1}") + " f'1'=" + ids(list(c.find(new Document("_id", "1")))); });
    t("_id find int vs long vs double", false, c -> { c.insertOne(new Document("_id", 5)); return "5L=" + c.countDocuments(new Document("_id", 5L)) + " 5.0=" + c.countDocuments(new Document("_id", 5.0)); });
    t("_id doc field order", false, c -> { c.insertOne(new Document("_id", D("{a:1,b:2}"))); return "ab=" + c.countDocuments(new Document("_id", D("{a:1,b:2}"))) + " ba=" + c.countDocuments(new Document("_id", D("{b:2,a:1}"))); });
    t("_id range", false, c -> { for (int i = 1; i <= 5; i++) c.insertOne(new Document("_id", i)); return fi(c, "{_id:{$gt:2}}") + "|" + fi(c, "{_id:{$gte:2,$lt:4}}") + "|" + fi(c, "{_id:{$nin:[1,2]}}") + "|" + fi(c, "{_id:{$ne:3}}"); });
    t("_id string range", false, c -> { for (String s : new String[] {"a", "b", "c", "d"}) c.insertOne(new Document("_id", s)); return ids(list(c.find(D("{_id:{$gt:'b'}}")).sort(D("{_id:1}")))) + "|" + ids(list(c.find(D("{_id:{$in:['a','d','zz']}}")).sort(D("{_id:1}")))); });
  }

  static void bulk() {
    t("bulkWrite ordered mid error", false, c -> { c.insertOne(new Document("_id", 2)); try { c.bulkWrite(Arrays.asList(new InsertOneModel<>(new Document("_id", 1)), new InsertOneModel<>(new Document("_id", 2)), new InsertOneModel<>(new Document("_id", 3)))); return "no error n=" + c.countDocuments(); } catch (MongoBulkWriteException e) { return "err inserted=" + e.getWriteResult().getInsertedCount() + " errs=" + e.getWriteErrors().stream().map(w -> w.getIndex() + ":" + w.getCode()).collect(Collectors.toList()) + " n=" + c.countDocuments() + " ids=" + ids(list(c.find().sort(D("{_id:1}")))); } });
    t("bulkWrite unordered mid error", false, c -> { c.insertOne(new Document("_id", 2)); try { c.bulkWrite(Arrays.asList(new InsertOneModel<>(new Document("_id", 1)), new InsertOneModel<>(new Document("_id", 2)), new InsertOneModel<>(new Document("_id", 3))), new BulkWriteOptions().ordered(false)); return "no error n=" + c.countDocuments(); } catch (MongoBulkWriteException e) { return "err inserted=" + e.getWriteResult().getInsertedCount() + " errs=" + e.getWriteErrors().stream().map(w -> w.getIndex() + ":" + w.getCode()).collect(Collectors.toList()) + " n=" + c.countDocuments() + " ids=" + ids(list(c.find().sort(D("{_id:1}")))); } });
    t("bulkWrite mixed ops", c -> { try { BulkWriteResult r = c.bulkWrite(Arrays.asList(new InsertOneModel<>(new Document("_id", 10)), new UpdateOneModel<>(D("{_id:1}"), D("{$set:{a:1}}")), new UpdateManyModel<>(D("{_id:{$lte:3}}"), D("{$inc:{b:1}}")), new DeleteOneModel<>(D("{_id:4}")), new DeleteManyModel<>(D("{_id:{$gte:5, $lt:10}}")), new ReplaceOneModel<>(D("{_id:3}"), D("{r:1}")), new UpdateOneModel<>(D("{_id:77}"), D("{$set:{u:1}}"), new UpdateOptions().upsert(true)))); return "ins=" + r.getInsertedCount() + " match=" + r.getMatchedCount() + " mod=" + r.getModifiedCount() + " del=" + r.getDeletedCount() + " ups=" + r.getUpserts().size() + " " + all(c); } catch (Exception e) { return sub(e); } });
    t("bulkWrite ordered update error mid", c -> { try { c.bulkWrite(Arrays.asList(new UpdateOneModel<>(D("{_id:1}"), D("{$set:{a:1}}")), new UpdateOneModel<>(D("{_id:2}"), D("{$bogus:{a:1}}")), new UpdateOneModel<>(D("{_id:3}"), D("{$set:{a:1}}")))); return "no error"; } catch (Exception e) { return sub(e).substring(0, 40) + " a-set=" + fi(c, "{a:1}"); } });
    t("insertMany ordered dup first", false, c -> { c.insertOne(new Document("_id", 1)); try { c.insertMany(Arrays.asList(new Document("_id", 1), new Document("_id", 2))); } catch (MongoBulkWriteException e) { return "n=" + c.countDocuments(); } return "none"; });
    t("insertMany same _id twice in batch", false, c -> { try { c.insertMany(Arrays.asList(new Document("_id", 1).append("v", 1), new Document("_id", 1).append("v", 2))); return "no error n=" + c.countDocuments(); } catch (MongoBulkWriteException e) { return "err n=" + c.countDocuments() + " v=" + js(list(c.find())); } });
    t("insertMany unordered two dups", false, c -> { c.insertOne(new Document("_id", 1)); try { c.insertMany(Arrays.asList(new Document("_id", 1), new Document("_id", 2), new Document("_id", 1), new Document("_id", 3)), new InsertManyOptions().ordered(false)); } catch (MongoBulkWriteException e) { return "errs=" + e.getWriteErrors().stream().map(w -> "" + w.getIndex()).collect(Collectors.toList()) + " n=" + c.countDocuments(); } return "none"; });
    t("insertMany 5000 batch", false, c -> { List<Document> l = new ArrayList<>(); for (int i = 0; i < 5000; i++) l.add(new Document("_id", i).append("s", "x".repeat(100))); c.insertMany(l); return "n=" + c.countDocuments(); });
    t("large doc 1MB string", false, c -> { c.insertOne(new Document("_id", 1).append("s", "x".repeat(1_000_000))); return "len=" + c.find().first().getString("s").length(); });
    t("large doc 10MB string", false, c -> { try { c.insertOne(new Document("_id", 1).append("s", "x".repeat(10_000_000))); return "len=" + c.find().first().getString("s").length(); } catch (Exception e) { return sub(e); } });
    t("doc over 16MB", false, c -> { try { c.insertOne(new Document("_id", 1).append("s", "x".repeat(17_000_000))); return "accepted n=" + c.countDocuments(); } catch (Exception e) { return sub(e); } });
    t("nesting depth 50", false, c -> { Document d = new Document("v", 1); for (int i = 0; i < 49; i++) d = new Document("n", d); c.insertOne(new Document("_id", 1).append("d", d)); Document r = c.find().first(); int dep = 0; Object o = r.get("d"); while (o instanceof Document dd) { dep++; o = dd.get("n") != null ? dd.get("n") : dd.get("v"); } return "depth=" + dep; });
    t("nesting depth 150", false, c -> { Document d = new Document("v", 1); for (int i = 0; i < 149; i++) d = new Document("n", d); try { c.insertOne(new Document("_id", 1).append("d", d)); return "accepted n=" + c.countDocuments(); } catch (Exception e) { return sub(e); } });
    t("500 fields doc", false, c -> { Document d = new Document("_id", 1); for (int i = 0; i < 500; i++) d.append("f" + i, i); c.insertOne(d); Document r = c.find().first(); return "keys=" + r.size() + " f499=" + r.get("f499"); });
    t("array 100000 ints", false, c -> { List<Integer> l = new ArrayList<>(); for (int i = 0; i < 100000; i++) l.add(i); c.insertOne(new Document("_id", 1).append("a", l)); return "len=" + ((List<?>) c.find().first().get("a")).size(); });
    t("field order preserved", false, c -> { c.insertOne(D("{_id:1, z:1, a:2, m:3}")); c.updateOne(D("{_id:1}"), D("{$set:{b:1, a:5}}")); return js(c.find().first()); });
  }

  static void indexes() {
    t("unique index dup insert", false, c -> { c.createIndex(D("{email:1}"), new IndexOptions().unique(true)); c.insertOne(new Document("_id", 1).append("email", "a")); try { c.insertOne(new Document("_id", 2).append("email", "a")); return "dup accepted n=" + c.countDocuments(); } catch (Exception e) { return sub(e) + " n=" + c.countDocuments(); } });
    t("unique index existing dups", false, c -> { c.insertMany(Arrays.asList(new Document("_id", 1).append("e", "a"), new Document("_id", 2).append("e", "a"))); try { c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); return "created"; } catch (Exception e) { return sub(e); } });
    t("unique index two missing", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); c.insertOne(new Document("_id", 1)); try { c.insertOne(new Document("_id", 2)); return "second missing accepted"; } catch (Exception e) { return sub(e); } });
    t("unique index two nulls", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); c.insertOne(new Document("_id", 1).append("e", null)); try { c.insertOne(new Document("_id", 2).append("e", null)); return "second null accepted"; } catch (Exception e) { return sub(e); } });
    t("unique sparse two missing", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true).sparse(true)); c.insertOne(new Document("_id", 1)); try { c.insertOne(new Document("_id", 2)); return "second missing accepted n=" + c.countDocuments(); } catch (Exception e) { return sub(e); } });
    t("unique compound", false, c -> { c.createIndex(D("{a:1,b:1}"), new IndexOptions().unique(true)); c.insertOne(D("{_id:1,a:1,b:1}")); c.insertOne(D("{_id:2,a:1,b:2}")); try { c.insertOne(D("{_id:3,a:1,b:1}")); return "dup accepted"; } catch (Exception e) { return sub(e) + " n=" + c.countDocuments(); } });
    t("unique index update to dup", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); c.insertOne(D("{_id:1,e:'a'}")); c.insertOne(D("{_id:2,e:'b'}")); try { c.updateOne(D("{_id:2}"), D("{$set:{e:'a'}}")); return "dup update accepted " + all(c); } catch (Exception e) { return sub(e) + " " + all(c); } });
    t("unique int vs long vs double vs string", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); c.insertOne(new Document("_id", 1).append("e", 5)); StringBuilder sb = new StringBuilder(); int k = 10; for (Object v : new Object[] {5L, 5.0, "5"}) { try { c.insertOne(new Document("_id", k++).append("e", v)); sb.append("ok;"); } catch (Exception e) { sb.append("dup;"); } } return sb.toString(); });
    t("unique replaced doc", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); c.insertOne(D("{_id:1,e:'a'}")); c.insertOne(D("{_id:2,e:'b'}")); try { c.replaceOne(D("{_id:2}"), D("{e:'a'}")); return "dup replace accepted"; } catch (Exception e) { return sub(e); } });
    t("unique upsert dup", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); c.insertOne(D("{_id:1,e:'a'}")); try { c.updateOne(D("{_id:2}"), D("{$set:{e:'a'}}"), new UpdateOptions().upsert(true)); return "dup upsert accepted n=" + c.countDocuments(); } catch (Exception e) { return sub(e) + " n=" + c.countDocuments(); } });
    t("unique delete then reinsert", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); c.insertOne(D("{_id:1,e:'a'}")); c.deleteOne(D("{_id:1}")); c.insertOne(D("{_id:2,e:'a'}")); return "n=" + c.countDocuments(); });
    String data = "[{_id:1,n:5},{_id:2,n:{$numberLong:'5'}},{_id:3,n:5.0},{_id:4,n:'5'},{_id:5,n:6}]";
    for (boolean idx : new boolean[] {true, false})
      t("numeric types query, index=" + idx, false, c -> { if (idx) c.createIndex(D("{n:1}")); c.insertMany(Arrays.asList(D("{_id:1,n:5}"), new Document("_id", 2).append("n", 5L), new Document("_id", 3).append("n", 5.0), D("{_id:4,n:'5'}"), D("{_id:5,n:6}"))); return "eq5=" + fi(c, "{n:5}") + " eq5.0=" + fi(c, "{n:5.0}") + " eq5L=" + ids(list(c.find(new Document("n", 5L)))) + " eqS=" + fi(c, "{n:'5'}") + " gt5=" + fi(c, "{n:{$gt:5}}") + " in=" + fi(c, "{n:{$in:[5,6]}}") + " lt6=" + fi(c, "{n:{$lt:6}}"); });
    t("index string field range", false, c -> { c.createIndex(D("{s:1}")); for (String s : new String[] {"10", "9", "100", "a", "B"}) c.insertOne(new Document("_id", s).append("s", s)); return "gt9=" + ids(list(c.find(D("{s:{$gt:'9'}}")).sort(D("{_id:1}")))) + " lt100=" + ids(list(c.find(D("{s:{$lt:'100'}}")).sort(D("{_id:1}")))); });
    t("index date field range", false, c -> { c.createIndex(D("{d:1}")); for (int i = 1; i <= 4; i++) c.insertOne(new Document("_id", i).append("d", new Date(i * 1000L))); return "gt=" + ids(list(c.find(new Document("d", new Document("$gt", new Date(2000L)))).sort(D("{_id:1}")))) + " eq=" + ids(list(c.find(new Document("d", new Date(3000L))))); });
    t("index double field range", false, c -> { c.createIndex(D("{x:1}")); for (int i = 1; i <= 5; i++) c.insertOne(new Document("_id", i).append("x", i == 3 ? -2.5 : i * 1.5)); return "gt0=" + fi(c, "{x:{$gt:0}}") + " lt0=" + fi(c, "{x:{$lt:0}}") + " gte1.5lte4.5=" + fi(c, "{x:{$gte:1.5,$lte:4.5}}"); });
    t("index negative ints range", false, c -> { c.createIndex(D("{x:1}")); for (int i = -3; i <= 3; i++) c.insertOne(new Document("_id", i + 10).append("x", i * 10)); return "lt0=" + fi(c, "{x:{$lt:0}}") + " gt-15=" + fi(c, "{x:{$gt:-15}}") + " in=" + fi(c, "{x:{$in:[-30,30]}}"); });
    t("index nested field", false, c -> { c.createIndex(D("{'a.b':1}")); c.insertMany(Arrays.asList(D("{_id:1,a:{b:1}}"), D("{_id:2,a:{b:2}}"), D("{_id:3,z:1}"))); return "eq1=" + fi(c, "{'a.b':1}") + " exists=" + fi(c, "{'a.b':{$exists:true}}"); });
    t("index sparse/ttl/partial create", false, c -> { StringBuilder sb = new StringBuilder(); try { c.createIndex(D("{a:1}"), new IndexOptions().sparse(true)); sb.append("sparse ok;"); } catch (Exception e) { sb.append("sparse ").append(sub(e), 0, 60).append(";"); } try { c.createIndex(D("{t:1}"), new IndexOptions().expireAfter(60L, java.util.concurrent.TimeUnit.SECONDS)); sb.append("ttl ok;"); } catch (Exception e) { sb.append("ttl ").append(sub(e), 0, 60).append(";"); } try { c.createIndex(D("{p:1}"), new IndexOptions().partialFilterExpression(D("{p:{$gt:1}}"))); sb.append("partial ok;"); } catch (Exception e) { sb.append("partial ").append(sub(e), 0, 60).append(";"); } return sb.toString(); });
    t("index list names", false, c -> { c.createIndex(D("{a:1}")); c.createIndex(D("{b:-1, c:1}"), new IndexOptions().name("bc_idx")); List<String> l = new ArrayList<>(); for (Document d : c.listIndexes()) l.add(d.getString("name") + d.get("key")); Collections.sort(l); return l.toString(); });
    t("index drop then dup insert", false, c -> { String nm = c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); try { c.dropIndex(nm); } catch (Exception e) { return "dropIndex " + sub(e); } c.insertOne(D("{_id:1,e:'a'}")); c.insertOne(D("{_id:2,e:'a'}")); return "n=" + c.countDocuments(); });
    t("index on array field then match elem", false, c -> { c.createIndex(D("{tags:1}")); c.insertMany(Arrays.asList(D("{_id:1,tags:['a','b']}"), D("{_id:2,tags:['b']}"))); return "a=" + fi(c, "{tags:'a'}") + " b=" + fi(c, "{tags:'b'}"); });
    t("index created after data, then query", false, c -> { for (int i = 0; i < 50; i++) c.insertOne(new Document("_id", i).append("k", i % 5)); c.createIndex(D("{k:1}")); return "k2=" + c.countDocuments(D("{k:2}")) + " gt2=" + c.countDocuments(D("{k:{$gt:2}}")); });
    t("index then update indexed field then query", false, c -> { c.createIndex(D("{k:1}")); for (int i = 0; i < 10; i++) c.insertOne(new Document("_id", i).append("k", i % 2)); c.updateMany(D("{k:1}"), D("{$set:{k:7}}")); c.updateOne(D("{_id:0}"), D("{$unset:{k:1}}")); return "k0=" + fi(c, "{k:0}") + " k1=" + fi(c, "{k:1}") + " k7=" + fi(c, "{k:7}") + " exists=" + fi(c, "{k:{$exists:true}}"); });
    t("index then delete then query", false, c -> { c.createIndex(D("{k:1}")); for (int i = 0; i < 10; i++) c.insertOne(new Document("_id", i).append("k", i % 2)); c.deleteMany(D("{k:1}")); return "k1=" + fi(c, "{k:1}") + " k0=" + fi(c, "{k:0}") + " n=" + c.countDocuments(); });
    t("create index on missing collection", false, c -> { return "listed=" + c.listIndexes().into(new ArrayList<>()).size(); });
  }

  static void names() {
    for (String key : new String[] {"a b", "a-b", "a`b", "a'b", "a\"b", "a;b", "a)b", "a=1 OR 1=1 --", "a\\b", "ü", "1a", "select", "from", "a%b", "a:b", "@x", "#1", ":p0"}) {
      t("field name [" + key + "]", false, c -> {
        StringBuilder sb = new StringBuilder();
        try { c.insertOne(new Document("_id", 1).append(key, 1)); c.insertOne(new Document("_id", 2).append("other", 2)); sb.append("ins;"); } catch (Throwable e) { return "insert " + sub(e); }
        try { sb.append("find=").append(ids(list(c.find(new Document(key, 1)).sort(D("{_id:1}"))))); } catch (Throwable e) { sb.append("find ").append(sub(e)); }
        try { sb.append(" upd=").append(ur(c.updateOne(new Document(key, 1), D("{$set:{q:1}}")))); } catch (Throwable e) { sb.append(" upd ").append(sub(e)); }
        try { sb.append(" set=").append(ur(c.updateOne(D("{_id:2}"), new Document("$set", new Document(key, 9))))); } catch (Throwable e) { sb.append(" set ").append(sub(e)); }
        try { sb.append(" n=").append(c.countDocuments()); sb.append(" ").append(js(list(c.find().sort(D("{_id:1}"))))); } catch (Throwable e) { sb.append(" read ").append(sub(e)); }
        return sb.toString(); });
    }
    for (String name : new String[] {"a b", "a-b", "a`b", "a'b", "a.b", "a$b", "x;y", "select", "Ünï", "UPPER", "system.x", "a/b", "0lead", "@x", "a)b", "a b WHERE 1=1"}) {
      for (MongoClient cl : new MongoClient[] {A, R}) {
        String o;
        try {
          MongoCollection<Document> c = cl.getDatabase("huntdb").getCollection(name);
          c.insertOne(new Document("_id", 1).append("k", name));
          c.insertOne(new Document("_id", 2).append("k", "other"));
          o = "n=" + c.countDocuments() + " find=" + fi(c, "{k:'other'}") + " upd=" + ur(c.updateOne(D("{_id:1}"), D("{$set:{z:1}}"))) + " del=" + c.deleteOne(D("{_id:2}")).getDeletedCount() + " n2=" + c.countDocuments();
        } catch (Throwable e) { o = sub(e); }
        System.out.println("coll[" + name + "] " + (cl == A ? "A=" : "R=") + o);
      }
    }
    for (MongoClient cl : new MongoClient[] {A, R}) {
      String o;
      try { List<String> l = new ArrayList<>(); for (String n : cl.getDatabase("huntdb").listCollectionNames()) l.add(n); Collections.sort(l); o = l.toString(); } catch (Throwable e) { o = sub(e); }
      System.out.println("collections after names " + (cl == A ? "A=" : "R=") + o);
    }
    t("case sensitive collection names", false, c -> "skip");
  }
}
