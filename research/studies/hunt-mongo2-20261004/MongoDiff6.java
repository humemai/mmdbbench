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
public class MongoDiff6 {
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
  static String sub(Throwable e) { String s = err(e); return s.length() > 110 ? s.substring(0, 110) : s; }
  static String tryIns(MongoCollection<Document> c, String doc) { try { c.insertOne(D(doc)); return "ok"; } catch (Exception e) { return "E" + (e instanceof MongoException me ? me.getCode() : "?"); } }
  static void runCases() {
    t("partial unique index", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true).partialFilterExpression(D("{active:true}"))); return tryIns(c, "{_id:1,e:'a',active:true}") + " " + tryIns(c, "{_id:2,e:'a',active:false}") + " " + tryIns(c, "{_id:3,e:'a',active:false}") + " " + tryIns(c, "{_id:4,e:'a',active:true}"); });
    t("unique missing/null variants", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); return tryIns(c, "{_id:1}") + " " + tryIns(c, "{_id:2}") + " " + tryIns(c, "{_id:3,e:null}") + " " + tryIns(c, "{_id:4,e:null}") + " " + tryIns(c, "{_id:5,e:'x'}") + " " + tryIns(c, "{_id:6,e:'x'}") + " n=" + c.countDocuments(); });
    t("unique sparse variants", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true).sparse(true)); return tryIns(c, "{_id:1}") + " " + tryIns(c, "{_id:2}") + " " + tryIns(c, "{_id:3,e:null}") + " " + tryIns(c, "{_id:4,e:null}") + " " + tryIns(c, "{_id:5,e:'x'}") + " " + tryIns(c, "{_id:6,e:'x'}") + " n=" + c.countDocuments(); });
    t("unique compound missing part", false, c -> { c.createIndex(D("{a:1,b:1}"), new IndexOptions().unique(true)); return tryIns(c, "{_id:1,a:1}") + " " + tryIns(c, "{_id:2,a:1}") + " " + tryIns(c, "{_id:3,b:1}") + " " + tryIns(c, "{_id:4,b:1}") + " n=" + c.countDocuments(); });
    t("unique string vs number", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); return tryIns(c, "{_id:1,e:5}") + " " + tryIns(c, "{_id:2,e:'5'}") + " " + tryIns(c, "{_id:3,e:true}") + " " + tryIns(c, "{_id:4,e:'true'}") + " n=" + c.countDocuments(); });
    t("unique case-sensitive strings", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true)); return tryIns(c, "{_id:1,e:'a'}") + " " + tryIns(c, "{_id:2,e:'A'}") + " n=" + c.countDocuments(); });
    t("unique case-insensitive collation", false, c -> { c.createIndex(D("{e:1}"), new IndexOptions().unique(true).collation(Collation.builder().locale("en").collationStrength(CollationStrength.SECONDARY).build())); return tryIns(c, "{_id:1,e:'a'}") + " " + tryIns(c, "{_id:2,e:'A'}") + " n=" + c.countDocuments(); });
    t("find collation case-insens", c -> ids(list(c.find(D("{name:'ALICE'}")).collation(Collation.builder().locale("en").collationStrength(CollationStrength.SECONDARY).build()))));
    t("find collation numericOrdering sort", false, c -> { for (String s : new String[] {"10", "9", "100"}) c.insertOne(new Document("_id", s).append("v", s)); return ids(list(c.find().sort(D("{v:1}")).collation(Collation.builder().locale("en").numericOrdering(true).build()))); });
    t("find hint", c -> { c.createIndex(D("{age:1}")); return ids(list(c.find(D("{age:30}")).hint(D("{age:1}")).sort(D("{_id:1}")))); });
    t("find maxTime comment", c -> ids(list(c.find(D("{age:30}")).maxTime(1000, java.util.concurrent.TimeUnit.MILLISECONDS).comment("x").sort(D("{_id:1}")))));
    t("collection a.b find all", false, c -> { return "skip"; });
    for (MongoClient cl : new MongoClient[] {A, R}) {
      String o;
      try {
        MongoCollection<Document> c = cl.getDatabase("huntdb").getCollection("dot.name");
        c.insertMany(Arrays.asList(D("{_id:1,k:'a'}"), D("{_id:2,k:'b'}")));
        o = "all=" + ids(list(c.find().sort(D("{_id:1}")))) + " k=b:" + fi(c, "{k:'b'}") + " id1:" + fi(c, "{_id:1}") + " cnt=" + c.countDocuments(D("{k:'b'}"));
      } catch (Throwable e) { o = sub(e); }
      System.out.println("dotted collection " + (cl == A ? "A=" : "R=") + o);
    }
  }
}
