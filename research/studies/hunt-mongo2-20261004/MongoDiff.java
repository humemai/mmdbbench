import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.server.ArcadeDBServer;
import com.mongodb.*;
import com.mongodb.client.*;
import com.mongodb.client.model.*;
import com.mongodb.client.result.*;
import org.bson.*;
import org.bson.json.*;
import org.bson.types.*;

import java.net.ServerSocket;
import java.util.*;
import java.util.function.Function;

/** Same driver calls against ArcadeDB's MongoDB plugin and a real mongo:7; prints canonical extended JSON of both results. */
public class MongoDiff {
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

  static void runCases() {
    t("implicit create on insertOne", false, c -> { c.insertOne(new Document("_id", 1)); return "n=" + c.countDocuments(); });
    t("implicit create on updateOne upsert", false, c -> { c.updateOne(new Document("_id", 1), new Document("$set", new Document("a", 1)), new UpdateOptions().upsert(true)); return "n=" + c.countDocuments(); });
    t("implicit create find on missing collection", false, c -> "n=" + list(c.find()).size());
    t("implicit create count on missing collection", false, c -> "n=" + c.countDocuments());
    t("implicit create deleteMany on missing collection", false, c -> "n=" + c.deleteMany(new Document()).getDeletedCount());
    t("count seeded", c -> "" + c.countDocuments());
    t("estimatedDocumentCount", c -> "" + c.estimatedDocumentCount());
    // comparison operators
    q("{}");
    q("{age: 30}");
    q("{age: {$eq: 30}}");
    q("{age: {$ne: 30}}");
    q("{age: {$gt: 26}}");
    q("{age: {$gte: 25}}");
    q("{age: {$lt: 30}}");
    q("{age: {$lte: 25}}");
    q("{age: {$gt: 20, $lt: 31}}");
    q("{age: {$in: [25, 30]}}");
    q("{age: {$in: [25, null]}}");
    q("{age: {$nin: [25]}}");
    q("{age: {$nin: [25, null]}}");
    q("{age: null}");
    q("{age: {$eq: null}}");
    q("{age: {$ne: null}}");
    q("{age: {$exists: true}}");
    q("{age: {$exists: false}}");
    q("{age: {$exists: 1}}");
    q("{age: {$exists: 0}}");
    q("{age: {$not: {$gt: 26}}}");
    q("{age: {$not: {$eq: 30}}}");
    q("{age: {$not: {$exists: true}}}");
    q("{age: {$not: {$in: [25]}}}");
    q("{name: {$not: {$regex: '^a'}}}");
    q("{$and: [{age: {$gt: 20}}, {name: 'bob'}]}");
    q("{$or: [{age: 25}, {name: 'dave'}]}");
    q("{$or: [{age: 25}, {age: {$exists: false}}]}");
    q("{$nor: [{age: 25}, {name: 'dave'}]}");
    q("{$and: [{age: {$ne: 25}}, {age: {$ne: 30}}]}");
    q("{age: {$gt: 20}, name: {$ne: 'bob'}}");
    q("{age: {$gt: '30'}}");
    q("{age: '40'}");
    q("{age: {$lt: '50'}}");
    q("{age: {$gt: 29.5}}");
    q("{age: 30.0}");
    q("{age: NumberLong(30)}");
    q("{score: 1.5}");
    q("{score: {$gt: 1.5}}");
    q("{score: {$gte: NumberDecimal('1.5')}}");
    // strings and regex
    q("{name: 'Eve'}");
    q("{name: 'eve'}");
    q("{name: {$gt: 'bob'}}");
    q("{name: {$lt: 'bob'}}");
    q("{name: {$in: ['alice', 'BOB']}}");
    q("{name: {$regex: '^a'}}");
    q("{name: {$regex: '^e', $options: 'i'}}");
    q("{name: /^a/}");
    q("{name: /^e/i}");
    q("{name: {$regex: 'a.*e'}}");
    q("{name: {$regex: '[ac]'}}");
    // arrays and nested
    q("{tags: 'a'}");
    q("{tags: 'b'}");
    q("{tags: ['b']}");
    q("{tags: {$in: ['a']}}");
    q("{tags: {$nin: ['a']}}");
    q("{tags: {$size: 2}}");
    q("{tags: {$size: 0}}");
    q("{tags: {$all: ['a', 'b']}}");
    q("{tags: {$elemMatch: {$eq: 'a'}}}");
    q("{tags: {$exists: true}}");
    q("{tags: {$ne: 'a'}}");
    q("{'tags.0': 'a'}");
    q("{addr: {city: 'X', zip: '1'}}");
    q("{addr: {zip: '1', city: 'X'}}");
    q("{'addr.city': 'X'}");
    q("{'addr.city': {$ne: 'X'}}");
    q("{'addr.city': {$exists: false}}");
    q("{'addr.zip': {$exists: true}}");
    q("{'addr.nope.deeper': 1}");
    q("{active: true}");
    q("{active: {$ne: true}}");
    q("{active: false}");
    q("{active: {$in: [true, false]}}");
    q("{active: 1}");
    q("{_id: 3}");
    q("{_id: {$in: [1, 2, 99]}}");
    q("{_id: {$gt: 4}}");
    q("{_id: {$ne: 1}}");
    q("{nosuch: 1}");
    q("{nosuch: null}");
    q("{nosuch: {$ne: 1}}");
    q("{$expr: {$gt: ['$age', 26]}}");
    q("{$where: 'this.age > 26'}");
    q("{$bogus: 1}");
    q("{age: {$bogus: 1}}");
    q("{$or: []}");
    q("{$and: 5}");
    q("{age: {$in: 5}}");
    q("{age: {$type: 'string'}}");
    q("{age: {$type: 16}}");
    q("{age: {$mod: [5, 0]}}");
    // sort / skip / limit / projection
    q("{}", "{age: 1}");
    q("{}", "{age: -1}");
    q("{}", "{name: 1}");
    q("{}", "{name: -1}");
    q("{}", "{active: 1, _id: -1}");
    q("{}", "{score: -1, _id: 1}");
    q("{}", "{'addr.city': 1, _id: 1}");
    q("{}", "{tags: 1, _id: 1}");
    t("skip 2 limit 2", c -> "ids=" + ids(list(c.find().sort(Document.parse("{_id:1}")).skip(2).limit(2))));
    t("skip 10", c -> "ids=" + ids(list(c.find().sort(Document.parse("{_id:1}")).skip(10))));
    t("limit 0", c -> "ids=" + ids(list(c.find().sort(Document.parse("{_id:1}")).limit(0))));
    t("limit -2", c -> "ids=" + ids(list(c.find().sort(Document.parse("{_id:1}")).limit(-2))));
    t("limit 1 no sort count", c -> "n=" + list(c.find().limit(1)).size());
    t("skip 1 limit 3 filter", c -> "ids=" + ids(list(c.find(Document.parse("{age: {$gt: 0}}")).sort(Document.parse("{_id:1}")).skip(1).limit(3))));
    t("sort desc skip", c -> "ids=" + ids(list(c.find().sort(Document.parse("{name:-1}")).skip(1).limit(2))));
    t("projection include", c -> js(list(c.find().sort(Document.parse("{_id:1}")).projection(Document.parse("{name:1}")))));
    t("projection exclude", c -> js(list(c.find().sort(Document.parse("{_id:1}")).projection(Document.parse("{name:0, tags:0, addr:0}")))));
    t("projection no _id", c -> js(list(c.find().sort(Document.parse("{_id:1}")).projection(Document.parse("{name:1, _id:0}")))));
    t("projection nested", c -> js(list(c.find().sort(Document.parse("{_id:1}")).projection(Document.parse("{'addr.city':1}")))));
    t("projection missing field", c -> js(list(c.find().sort(Document.parse("{_id:1}")).projection(Document.parse("{age:1}")))));
    t("projection slice", c -> js(list(c.find().sort(Document.parse("{_id:1}")).projection(Document.parse("{tags:{$slice:1}, _id:0}")))));
    t("find one full docs", c -> js(list(c.find(Document.parse("{_id: {$lte: 2}}")).sort(Document.parse("{_id:1}")))));
    t("find one full doc 3,4", c -> js(list(c.find(Document.parse("{_id: {$in: [3,4,6]}}")).sort(Document.parse("{_id:1}")))));
    t("first()", c -> js(c.find(Document.parse("{_id: 2}")).first()));
    // counts
    t("count age>26", c -> "" + c.countDocuments(Document.parse("{age: {$gt: 26}}")));
    t("count age ne 30", c -> "" + c.countDocuments(Document.parse("{age: {$ne: 30}}")));
    t("count skip limit", c -> "" + c.countDocuments(new Document(), new CountOptions().skip(2).limit(2)));
    t("count limit 0?", c -> "" + c.countDocuments(Document.parse("{age: null}")));
    t("count exists false", c -> "" + c.countDocuments(Document.parse("{tags: {$exists: false}}")));
    t("count empty collection", false, c -> "" + c.countDocuments());
    t("count empty collection filter", false, c -> "" + c.countDocuments(Document.parse("{a: 1}")));
    t("find empty collection", false, c -> js(list(c.find())));
    t("find empty collection filter", false, c -> js(list(c.find(Document.parse("{a: 1}")))));
    // distinct
    t("distinct name", c -> { List<Object> l = new ArrayList<>(); for (Object o : c.distinct("name", Object.class)) l.add(o); Collections.sort((List) l, Comparator.comparing(String::valueOf)); return l.toString(); });
    t("distinct age", c -> { List<String> l = new ArrayList<>(); for (Object o : c.distinct("age", Object.class)) l.add(String.valueOf(o)); Collections.sort(l); return l.toString(); });
    t("distinct tags", c -> { List<String> l = new ArrayList<>(); for (Object o : c.distinct("tags", Object.class)) l.add(String.valueOf(o)); Collections.sort(l); return l.toString(); });
    t("distinct with filter", c -> { List<String> l = new ArrayList<>(); for (Object o : c.distinct("name", Document.parse("{age:{$gt:26}}"), Object.class)) l.add(String.valueOf(o)); Collections.sort(l); return l.toString(); });
    // updates
    t("updateOne $set", c -> { UpdateResult r = c.updateOne(Document.parse("{_id:2}"), Document.parse("{$set:{age:26, extra:'x'}}")); return r.getMatchedCount() + "/" + r.getModifiedCount() + " " + js(c.find(Document.parse("{_id:2}")).first()); });
    t("updateOne no match", c -> { UpdateResult r = c.updateOne(Document.parse("{_id:99}"), Document.parse("{$set:{age:26}}")); return r.getMatchedCount() + "/" + r.getModifiedCount() + " upsertedId=" + r.getUpsertedId(); });
    t("updateOne same value", c -> { UpdateResult r = c.updateOne(Document.parse("{_id:2}"), Document.parse("{$set:{age:25}}")); return r.getMatchedCount() + "/" + r.getModifiedCount(); });
    t("updateOne $inc", c -> { c.updateOne(Document.parse("{_id:2}"), Document.parse("{$inc:{age:5}}")); return js(c.find(Document.parse("{_id:2}")).first()); });
    t("updateOne $inc double", c -> { c.updateOne(Document.parse("{_id:2}"), Document.parse("{$inc:{age:0.5}}")); return js(c.find(Document.parse("{_id:2}")).first()); });
    t("updateOne $inc long", c -> { c.updateOne(Document.parse("{_id:2}"), Document.parse("{$inc:{age:NumberLong(5000000000)}}")); return js(c.find(Document.parse("{_id:2}")).first()); });
    t("updateOne $inc int overflow", c -> { c.updateOne(Document.parse("{_id:2}"), Document.parse("{$set:{age:2147483647}}")); c.updateOne(Document.parse("{_id:2}"), Document.parse("{$inc:{age:1}}")); return js(c.find(Document.parse("{_id:2}")).first()); });
    t("updateOne $inc missing field", c -> { c.updateOne(Document.parse("{_id:4}"), Document.parse("{$inc:{age:7}}")); return js(c.find(Document.parse("{_id:4}")).first()); });
    t("updateOne $inc null field", c -> { c.updateOne(Document.parse("{_id:3}"), Document.parse("{$inc:{age:7}}")); return js(c.find(Document.parse("{_id:3}")).first()); });
    t("updateOne $inc string field", c -> { c.updateOne(Document.parse("{_id:5}"), Document.parse("{$inc:{age:7}}")); return js(c.find(Document.parse("{_id:5}")).first()); });
    t("updateOne $inc string amount", c -> { c.updateOne(Document.parse("{_id:1}"), Document.parse("{$inc:{age:'7'}}")); return js(c.find(Document.parse("{_id:1}")).first()); });
    t("updateOne $unset", c -> { c.updateOne(Document.parse("{_id:1}"), Document.parse("{$unset:{age:''}}")); return js(c.find(Document.parse("{_id:1}")).first()); });
    t("updateOne $unset missing", c -> { UpdateResult r = c.updateOne(Document.parse("{_id:4}"), Document.parse("{$unset:{age:''}}")); return r.getMatchedCount() + "/" + r.getModifiedCount() + " " + js(c.find(Document.parse("{_id:4}")).first()); });
    t("updateOne $set nested", c -> { c.updateOne(Document.parse("{_id:1}"), Document.parse("{$set:{'addr.city':'Z'}}")); return js(c.find(Document.parse("{_id:1}")).first()); });
    t("updateOne $set nested new path", c -> { c.updateOne(Document.parse("{_id:4}"), Document.parse("{$set:{'a.b.c':1}}")); return js(c.find(Document.parse("{_id:4}")).first()); });
    t("updateOne $unset nested", c -> { c.updateOne(Document.parse("{_id:1}"), Document.parse("{$unset:{'addr.zip':''}}")); return js(c.find(Document.parse("{_id:1}")).first()); });
    t("updateOne $inc nested", c -> { c.updateOne(Document.parse("{_id:1}"), Document.parse("{$inc:{'addr.n':2}}")); return js(c.find(Document.parse("{_id:1}")).first()); });
    t("updateOne $set array", c -> { c.updateOne(Document.parse("{_id:1}"), Document.parse("{$set:{tags:['z']}}")); return js(c.find(Document.parse("{_id:1}")).first()); });
    t("updateOne $set null", c -> { c.updateOne(Document.parse("{_id:1}"), Document.parse("{$set:{age:null}}")); return js(c.find(Document.parse("{_id:1}")).first()); });
    t("updateOne $set _id", c -> { c.updateOne(Document.parse("{_id:1}"), Document.parse("{$set:{_id:100}}")); return js(c.find(Document.parse("{_id:1}")).first()); });
    t("updateOne $push", c -> { c.updateOne(Document.parse("{_id:1}"), Document.parse("{$push:{tags:'c'}}")); return js(c.find(Document.parse("{_id:1}")).first()); });
    t("updateOne bad op", c -> { c.updateOne(Document.parse("{_id:1}"), Document.parse("{$bogus:{tags:'c'}}")); return js(c.find(Document.parse("{_id:1}")).first()); });
    t("updateMany $set", c -> { UpdateResult r = c.updateMany(Document.parse("{age:{$gt:20}}"), Document.parse("{$set:{flag:1}}")); return r.getMatchedCount() + "/" + r.getModifiedCount() + " ids=" + ids(list(c.find(Document.parse("{flag:1}")).sort(Document.parse("{_id:1}")))); });
    t("updateMany all $inc", c -> { UpdateResult r = c.updateMany(new Document(), Document.parse("{$inc:{n:1}}")); return r.getMatchedCount() + "/" + r.getModifiedCount() + " " + js(list(c.find().sort(Document.parse("{_id:1}")).projection(Document.parse("{n:1}")))); });
    t("updateMany ne", c -> { UpdateResult r = c.updateMany(Document.parse("{age:{$ne:30}}"), Document.parse("{$set:{flag:1}}")); return r.getMatchedCount() + "/" + r.getModifiedCount(); });
    t("upsert new", c -> { UpdateResult r = c.updateOne(Document.parse("{_id:50, k:'v'}"), Document.parse("{$set:{z:1}}"), new UpdateOptions().upsert(true)); return r.getMatchedCount() + "/" + r.getModifiedCount() + " upserted=" + r.getUpsertedId() + " " + js(c.find(Document.parse("{_id:50}")).first()); });
    t("upsert existing", c -> { UpdateResult r = c.updateOne(Document.parse("{_id:1}"), Document.parse("{$set:{z:1}}"), new UpdateOptions().upsert(true)); return r.getMatchedCount() + "/" + r.getModifiedCount() + " upserted=" + r.getUpsertedId(); });
    t("replaceOne", c -> { UpdateResult r = c.replaceOne(Document.parse("{_id:2}"), Document.parse("{name:'bob2'}")); return r.getMatchedCount() + "/" + r.getModifiedCount() + " " + js(c.find(Document.parse("{_id:2}")).first()); });
    t("replaceOne no match", c -> { UpdateResult r = c.replaceOne(Document.parse("{_id:99}"), Document.parse("{name:'x'}")); return r.getMatchedCount() + "/" + r.getModifiedCount(); });
    t("findOneAndUpdate", c -> js(c.findOneAndUpdate(Document.parse("{_id:2}"), Document.parse("{$set:{age:99}}"))));
    t("findOneAndDelete", c -> js(c.findOneAndDelete(Document.parse("{_id:2}"))));
    t("findOneAndReplace", c -> js(c.findOneAndReplace(Document.parse("{_id:2}"), Document.parse("{name:'r'}"))));
    // deletes
    t("deleteOne", c -> { DeleteResult r = c.deleteOne(Document.parse("{age:{$gt:20}}")); return r.getDeletedCount() + " left=" + c.countDocuments(); });
    t("deleteOne no match", c -> { DeleteResult r = c.deleteOne(Document.parse("{_id:99}")); return r.getDeletedCount() + " left=" + c.countDocuments(); });
    t("deleteMany filter", c -> { DeleteResult r = c.deleteMany(Document.parse("{age:{$gt:20}}")); return r.getDeletedCount() + " left=" + ids(list(c.find().sort(Document.parse("{_id:1}")))); });
    t("deleteMany ne", c -> { DeleteResult r = c.deleteMany(Document.parse("{age:{$ne:30}}")); return r.getDeletedCount() + " left=" + ids(list(c.find().sort(Document.parse("{_id:1}")))); });
    t("deleteMany not", c -> { DeleteResult r = c.deleteMany(Document.parse("{age:{$not:{$gt:26}}}")); return r.getDeletedCount() + " left=" + ids(list(c.find().sort(Document.parse("{_id:1}")))); });
    t("deleteMany nin", c -> { DeleteResult r = c.deleteMany(Document.parse("{name:{$nin:['alice']}}")); return r.getDeletedCount() + " left=" + ids(list(c.find().sort(Document.parse("{_id:1}")))); });
    t("deleteMany all", c -> { DeleteResult r = c.deleteMany(new Document()); return r.getDeletedCount() + " left=" + c.countDocuments(); });
    t("deleteMany then insert same _id", c -> { c.deleteMany(new Document()); c.insertOne(new Document("_id", 1).append("n", 1)); return js(list(c.find())); });
    // inserts and types
    t("insertOne generated _id", false, c -> { Document d = new Document("a", 1); c.insertOne(d); return "hasId=" + (d.get("_id") instanceof ObjectId) + " stored=" + (c.find().first().get("_id") instanceof ObjectId) + " n=" + c.countDocuments(); });
    t("insertOne dup _id", c -> { c.insertOne(new Document("_id", 1).append("dup", true)); return "inserted"; });
    t("insertOne dup _id then count", c -> { try { c.insertOne(new Document("_id", 1)); } catch (Exception e) { } return "n=" + c.countDocuments(); });
    t("insertMany ordered dup in middle", c -> { try { c.insertMany(Arrays.asList(new Document("_id", 100), new Document("_id", 1), new Document("_id", 101))); } catch (MongoBulkWriteException e) { return "bulkerr n=" + c.countDocuments() + " ids=" + ids(list(c.find().sort(Document.parse("{_id:1}")))); } return "no error"; });
    t("insertMany unordered dup", c -> { try { c.insertMany(Arrays.asList(new Document("_id", 100), new Document("_id", 1), new Document("_id", 101)), new InsertManyOptions().ordered(false)); } catch (MongoBulkWriteException e) { return "bulkerr n=" + c.countDocuments() + " ids=" + ids(list(c.find().sort(Document.parse("{_id:1}")))); } return "no error"; });
    t("insertMany 500", false, c -> { List<Document> l = new ArrayList<>(); for (int i = 0; i < 500; i++) l.add(new Document("_id", i).append("v", i * 2)); c.insertMany(l); return "n=" + c.countDocuments() + " sum-check=" + c.countDocuments(Document.parse("{v:{$gte:500}}")); });
    t("insertMany empty list", false, c -> { try { c.insertMany(new ArrayList<>()); } catch (Exception e) { return err(e); } return "ok"; });
    t("insert empty doc", false, c -> { c.insertOne(new Document()); Document d = c.find().first(); return "keys=" + d.keySet().size(); });
    t("insert _id string", false, c -> { c.insertOne(new Document("_id", "abc").append("x", 1)); return js(c.find(Document.parse("{_id:'abc'}")).first()); });
    t("insert _id 24hex string", false, c -> { c.insertOne(new Document("_id", "abcdef0123456789abcdef01")); return js(c.find().first()); });
    t("insert _id double", false, c -> { c.insertOne(new Document("_id", 1.5)); return js(c.find().first()); });
    t("insert _id embedded doc", false, c -> { c.insertOne(new Document("_id", new Document("a", 1))); return js(c.find().first()); });
    t("insert _id long", false, c -> { c.insertOne(new Document("_id", 5000000000L)); return js(c.find().first()); });
    t("insert _id date", false, c -> { c.insertOne(new Document("_id", new Date(1700000000000L))); return js(c.find().first()); });
    for (Object[] tc : new Object[][] {
        {"int32", 7}, {"int32 min", Integer.MIN_VALUE}, {"int64", 7000000000L}, {"int64 small", 7L}, {"double", 1.25}, {"double nan", Double.NaN}, {"double inf", Double.POSITIVE_INFINITY}, {"double -0", -0.0},
        {"double big", 1e300}, {"float32 (as double)", (double) 0.1f},
        {"string", "héllo €"}, {"string empty", ""}, {"string nul", "a\u0000b"}, {"string emoji", "x😀y"}, {"bool", true}, {"null", null},
        {"date", new Date(1700000000123L)}, {"date neg", new Date(-1000L)}, {"date far", new Date(32503680000000L)},
        {"objectid", new ObjectId("507f1f77bcf86cd799439011")}, {"decimal128", new Decimal128(new java.math.BigDecimal("12345678901234567890.12345"))},
        {"binary", new Binary((byte) 0, new byte[] {1, 2, 3, 0, (byte) 255})}, {"binary subtype 4 (uuid)", new Binary((byte) 4, new byte[16])}, {"binary empty", new Binary(new byte[0])},
        {"array mixed", Arrays.asList(1, "a", null, 2.5, true)}, {"array empty", new ArrayList<>()}, {"array nested", Arrays.asList(Arrays.asList(1, 2), Arrays.asList(3))}, {"array of docs", Arrays.asList(new Document("a", 1), new Document("a", 2))},
        {"nested doc", new Document("a", new Document("b", new Document("c", 1)))}, {"nested empty doc", new Document()},
        {"regex", new BsonRegularExpression("^a", "i")}, {"timestamp", new BsonTimestamp(1700000000, 5)}, {"minkey", new MinKey()}, {"maxkey", new MaxKey()},
        {"javascript", new Code("function(){}")}, {"symbol", new Symbol("sym")},
    }) {
      String lab = (String) tc[0]; Object v = tc[1];
      t("type roundtrip " + lab, false, c -> { c.insertOne(new Document("_id", 1).append("v", v)); return js(c.find().first()); });
    }
    t("field names with dots (insert)", false, c -> { try { c.insertOne(new Document("_id", 1).append("a.b", 1)); return js(c.find().first()); } catch (Exception e) { return err(e); } });
    t("field name with dollar", false, c -> { try { c.insertOne(new Document("_id", 1).append("$a", 1)); return js(c.find().first()); } catch (Exception e) { return err(e); } });
    t("field name with space and unicode", false, c -> { c.insertOne(new Document("_id", 1).append("a b", 1).append("é", 2)); return js(c.find().first()); });
    t("field name empty", false, c -> { try { c.insertOne(new Document("_id", 1).append("", 1)); return js(c.find().first()); } catch (Exception e) { return err(e); } });
    t("field name @rid/@type", false, c -> { try { c.insertOne(new Document("_id", 1).append("@rid", "x").append("@type", "y")); return js(c.find().first()); } catch (Exception e) { return err(e); } });
    t("field name starting with underscore", false, c -> { c.insertOne(new Document("_id", 1).append("_x", 1)); return js(c.find().first()); });
    t("query by date", false, c -> { c.insertOne(new Document("_id", 1).append("d", new Date(1700000000123L))); return "eq=" + c.countDocuments(Document.parse("{d:{$date:'2023-11-14T22:13:20.123Z'}}")) + " gt=" + c.countDocuments(new Document("d", new Document("$gt", new Date(1600000000000L)))) + " lt=" + c.countDocuments(new Document("d", new Document("$lt", new Date(1600000000000L)))); });
    t("query by objectid", false, c -> { ObjectId o = new ObjectId("507f1f77bcf86cd799439011"); c.insertOne(new Document("_id", 1).append("o", o)); return "eq=" + c.countDocuments(new Document("o", o)) + " in=" + c.countDocuments(new Document("o", new Document("$in", Arrays.asList(o)))); });
    t("query by binary", false, c -> { Binary b = new Binary(new byte[] {1, 2}); c.insertOne(new Document("_id", 1).append("b", b)); return "eq=" + c.countDocuments(new Document("b", b)); });
    t("query by long vs int", false, c -> { c.insertOne(new Document("_id", 1).append("n", 5000000000L)); c.insertOne(new Document("_id", 2).append("n", 5)); return "gt=" + ids(list(c.find(new Document("n", new Document("$gt", 4))).sort(new Document("_id", 1)))) + " eq5L=" + ids(list(c.find(new Document("n", 5L)).sort(new Document("_id", 1)))); });
    t("query bool vs int", false, c -> { c.insertOne(new Document("_id", 1).append("n", true)); c.insertOne(new Document("_id", 2).append("n", 1)); return "eq1=" + ids(list(c.find(new Document("n", 1)).sort(new Document("_id", 1)))) + " eqtrue=" + ids(list(c.find(new Document("n", true)).sort(new Document("_id", 1)))); });
    t("string with quote / injection", false, c -> { c.insertOne(new Document("_id", 1).append("s", "it's \"q\" \\ ; drop")); return "eq=" + c.countDocuments(new Document("s", "it's \"q\" \\ ; drop")); });
    t("string with percent / wildcard", false, c -> { c.insertOne(new Document("_id", 1).append("s", "a%b_c")); c.insertOne(new Document("_id", 2).append("s", "aXbYc")); return "eq=" + c.countDocuments(new Document("s", "a%b_c")) + " regex=" + c.countDocuments(Document.parse("{s:{$regex:'^a.b.c$'}}")); });
    // db level
    for (MongoClient cl : new MongoClient[] {A, R}) {
      String o;
      try { MongoCollection<Document> m = cl.getDatabase("nosuchdb").getCollection("x"); o = "count=" + m.countDocuments() + " find=" + js(list(m.find())); } catch (Throwable e) { o = err(e); }
      System.out.println("db-missing " + (cl == A ? "A=" : "R=") + o);
      try { List<String> names = new ArrayList<>(); for (String n : cl.getDatabase("huntdb").listCollectionNames()) if (n.equals("c1") || n.equals("c2")) names.add(n); Collections.sort(names); o = names.toString(); } catch (Throwable e) { o = err(e); }
      System.out.println("listCollectionNames " + (cl == A ? "A=" : "R=") + o);
      try { cl.getDatabase("huntdb").createCollection("mk1"); o = "created"; try { cl.getDatabase("huntdb").createCollection("mk1"); o += " again-ok"; } catch (Exception e) { o += " again:" + err(e); } } catch (Throwable e) { o = err(e); }
      System.out.println("createCollection " + (cl == A ? "A=" : "R=") + o);
      try { cl.getDatabase("huntdb").getCollection("c1").drop(); o = "dropped n=" + cl.getDatabase("huntdb").getCollection("c1").countDocuments(); } catch (Throwable e) { o = err(e); }
      System.out.println("drop " + (cl == A ? "A=" : "R=") + o);
      try { o = cl.getDatabase("huntdb").runCommand(new Document("ping", 1)).toJson(J); } catch (Throwable e) { o = err(e); }
      System.out.println("ping " + (cl == A ? "A=" : "R=") + o);
    }
  }
}
