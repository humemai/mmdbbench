// REMOVE WHEN: see run.sh. TsEngines2: the same MongoDB driver calls and the same GraphQL queries against a TIMESERIES type (Ev) and against a DOCUMENT type (Pl) holding the same six rows;
// any answer that differs between the two is a gap of the time-series path. Prints DIFF lines and a total.
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.server.ArcadeDBServer;
import com.mongodb.*;
import com.mongodb.client.*;
import com.mongodb.client.model.*;
import org.bson.Document;
import java.net.ServerSocket;
import java.util.*;
import java.util.function.Function;

public class TsEngines2 {
  static int same, diff;
  static String SEED(String t, String extra) { StringBuilder sb = new StringBuilder(); for (int i = 0; i < 6; i++) sb.append("INSERT INTO ").append(t).append(" SET ts = ").append(t.equals("Pl") ? "'" + java.time.LocalDateTime.ofEpochSecond((1792396800000L + i * 60000L) / 1000, 0, java.time.ZoneOffset.UTC).toString().replace('T', ' ') + ":00'" : String.valueOf(1792396800000L + i * 60000L)).append(", k = '").append(i % 2 == 0 ? "a" : "b").append("', v = ").append(i + 1).append(".0;"); return sb.toString(); }
  static String msg(Throwable e) { String m = String.valueOf(e.getMessage()).replace('\n', ' '); return "THROWS " + e.getClass().getSimpleName() + ":" + m.substring(0, Math.min(80, m.length())); }
  static String norm(Object o, String name) { return String.valueOf(o).replace(name, "T"); }
  static void cmp(String eng, String label, Function<String, Object> op) {
    String a, b; try { a = norm(op.apply("Ev"), "Ev"); } catch (Throwable e) { a = msg(e).replace("Ev", "T"); } try { b = norm(op.apply("Pl"), "Pl"); } catch (Throwable e) { b = msg(e).replace("Pl", "T"); }
    if (a.equals(b)) same++; else { diff++; System.out.println("RESULT DIFF " + eng + " | " + label + " | timeseries: " + a.substring(0, Math.min(200, a.length())) + " | document: " + b.substring(0, Math.min(200, b.length()))); }
  }
  static List<String> docs(FindIterable<Document> f, boolean sorted) { List<String> l = new ArrayList<>(); for (Document d : f) { d.remove("_id"); d.remove("@rid"); d.remove("@type"); l.add(new TreeMap<>(d).toString()); } if (!sorted) Collections.sort(l); return l; }
  static int free() throws Exception { try (ServerSocket s = new ServerSocket(0)) { return s.getLocalPort(); } }
  static String rows(Database db, String lang, String q) {
    try (ResultSet rs = db.query(lang, q)) { List<String> out = new ArrayList<>(); while (rs.hasNext()) { Result r = rs.next(); out.add(r.toJSON().toString().replaceAll("\"@[a-z]+\":\"?[^,}]*\"?,?", "")); } Collections.sort(out); return out.toString(); } catch (Throwable e) { return msg(e); }
  }
  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    String SETUP = "CREATE TIMESERIES TYPE Ev TIMESTAMP ts PRECISION MILLISECOND TAGS (k STRING) FIELDS (v DOUBLE); CREATE DOCUMENT TYPE Pl; CREATE PROPERTY Pl.ts DATETIME; CREATE PROPERTY Pl.k STRING; CREATE PROPERTY Pl.v DOUBLE;"; String INS = SEED("Ev", "") + SEED("Pl", "");
    // ---- GraphQL
    DatabaseFactory f2 = new DatabaseFactory(a[0] + "/gql"); if (f2.exists()) f2.open().drop(); Database gd = f2.create(); gd.command("sqlscript", SETUP).close(); gd.transaction(() -> gd.command("sqlscript", INS).close());
    StringBuilder q = new StringBuilder("type Query {"); for (String t : new String[] {"Ev", "Pl"}) q.append(" all" + t + ": [" + t + "] by" + t + "K(k: String): [" + t + "] by" + t + "V(v: Float): [" + t + "] by" + t + "Ts(ts: Long): [" + t + "] by" + t + "KV(k: String, v: Float): [" + t + "] by" + t + "Sql(ts: Long): [" + t + "] @sql(statement: \"SELECT FROM " + t + " WHERE ts >= :ts ORDER BY ts\")");
    q.append(" } "); for (String t : new String[] {"Ev", "Pl"}) q.append("type " + t + " { ts: Long k: String v: Float } "); gd.command("graphql", q.toString()).close();
    String[][] gql = {{"all%s { ts k v }", ""}, {"all%s { k }", ""}, {"all%s { ts }", ""}, {"by%sK(k: \"b\") { ts k v }", ""}, {"by%sV(v: 2.0) { ts k v }", ""}, {"by%sKV(k: \"a\", v: 3.0) { k v }", ""}, {"by%sTs(ts: 1792396860) { k v }", ""}, {"by%sTs(ts: 5) { k v }", ""}, {"by%sSql(ts: 100) { k v }", ""}, {"by%sK(k: \"zz\") { k }", ""}};
    for (String[] g : gql) cmp("graphql", g[0], t -> rows(gd, "graphql", "{ " + String.format(g[0], t) + " }"));
    gd.close();
    // ---- Mongo
    ContextConfiguration config = new ContextConfiguration(); config.setValue("arcadedb.server.rootPath", a[0] + "/srv"); config.setValue("arcadedb.server.rootPassword", "huntplug-pw-1234"); config.setValue("arcadedb.server.httpIncomingPort", free());
    config.setValue("arcadedb.server.plugins", "MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin"); int mport = free(); config.setValue("arcadedb.mongo.port", mport); config.setValue("arcadedb.mongo.host", "127.0.0.1");
    ArcadeDBServer server = new ArcadeDBServer(config); server.start(); Database sd = server.getOrCreateDatabase("tsdb"); sd.command("sqlscript", SETUP).close(); sd.transaction(() -> sd.command("sqlscript", INS).close());
    Date d3 = new Date(1792396800000L + 3 * 60000L);
    try (MongoClient mc = MongoClients.create(MongoClientSettings.builder().applyConnectionString(new ConnectionString("mongodb://127.0.0.1:" + mport + "/?serverSelectionTimeoutMS=5000")).credential(MongoCredential.createPlainCredential("root", "tsdb", "huntplug-pw-1234".toCharArray())).build())) {
      MongoDatabase m = mc.getDatabase("tsdb"); Function<String, MongoCollection<Document>> C = t -> m.getCollection(t);
      String[] filters = {"{}", "{k:'b'}", "{k:{$ne:'b'}}", "{v:{$gt:2}}", "{v:{$gte:2,$lte:4}}", "{v:{$in:[1,3,9]}}", "{v:{$nin:[1,3]}}", "{$or:[{k:'a'},{v:6}]}", "{$and:[{k:'a'},{v:{$gt:1}}]}", "{$nor:[{k:'a'}]}", "{k:{$exists:true}}", "{z:{$exists:true}}", "{z:{$exists:false}}", "{k:{$regex:'^a'}}",
        "{k:{$not:{$eq:'a'}}}", "{v:{$type:'double'}}", "{ts:{$type:'date'}}", "{k:null}", "{z:null}", "{v:{$mod:[2,0]}}", "{$expr:{$gt:['$v',3]}}", "{ts:{$gte:new Date(1792396980000)}}"};
      for (String fl : filters) {
        Document F; try { F = Document.parse(fl.replace("new Date(1792396980000)", "{$date:1792396980000}")); } catch (Throwable e) { continue; }
        cmp("mongo", "find " + fl, t -> docs(C.apply(t).find(F), false)); cmp("mongo", "countDocuments " + fl, t -> C.apply(t).countDocuments(F)); cmp("mongo", "count " + fl, t -> m.runCommand(new Document("count", t).append("query", F)).get("n"));
        cmp("mongo", "find " + fl + " sort v desc skip1 limit3", t -> docs(C.apply(t).find(F).sort(Sorts.descending("v")).skip(1).limit(3), true)); }
      cmp("mongo", "find ts == Date", t -> docs(C.apply(t).find(new Document("ts", d3)), false)); cmp("mongo", "find ts > Date", t -> docs(C.apply(t).find(new Document("ts", new Document("$gt", d3))), false));
      cmp("mongo", "find ts <= Date sort ts", t -> docs(C.apply(t).find(new Document("ts", new Document("$lte", d3))).sort(Sorts.ascending("ts")), true)); cmp("mongo", "sort ts desc limit 2", t -> docs(C.apply(t).find().sort(Sorts.descending("ts")).limit(2), true));
      cmp("mongo", "sort k asc v desc", t -> docs(C.apply(t).find().sort(Sorts.orderBy(Sorts.ascending("k"), Sorts.descending("v"))), true)); cmp("mongo", "projection k", t -> docs(C.apply(t).find().projection(Projections.include("k")), false));
      cmp("mongo", "projection exclude ts", t -> docs(C.apply(t).find().projection(Projections.exclude("ts")), false)); cmp("mongo", "projection fields only v no id", t -> docs(C.apply(t).find().projection(Projections.fields(Projections.include("v"), Projections.excludeId())), false));
      cmp("mongo", "distinct k", t -> new TreeSet<>(C.apply(t).distinct("k", String.class).into(new ArrayList<>()))); cmp("mongo", "distinct v filter", t -> new TreeSet<>(C.apply(t).distinct("v", Document.parse("{k:'a'}"), Double.class).into(new ArrayList<>())));
      cmp("mongo", "estimatedDocumentCount", t -> C.apply(t).estimatedDocumentCount()); cmp("mongo", "findOne sort v", t -> docs(C.apply(t).find().sort(Sorts.ascending("v")).limit(1), true));
      String[] pipes = {"[{$group:{_id:'$k', n:{$sum:1}, s:{$sum:'$v'}, mx:{$max:'$v'}, mn:{$min:'$v'}, av:{$avg:'$v'}}},{$sort:{_id:1}}]", "[{$match:{k:'a'}},{$count:'n'}]", "[{$sort:{v:-1}},{$limit:2},{$project:{k:1,v:1,_id:0}}]", "[{$group:{_id:null, n:{$sum:1}}}]",
        "[{$match:{v:{$gt:1}}},{$group:{_id:'$k', n:{$sum:1}}},{$sort:{_id:1}}]", "[{$skip:4}]", "[{$addFields:{w:{$multiply:['$v',2]}}},{$project:{_id:0,w:1}},{$sort:{w:1}}]", "[{$sortByCount:'$k'},{$sort:{_id:1}}]", "[{$group:{_id:'$k', first:{$first:'$v'}, last:{$last:'$v'}, all:{$push:'$v'}}},{$sort:{_id:1}}]", "[{$unwind:'$k'},{$count:'n'}]"};
      for (String p : pipes) { List<Document> pl = new ArrayList<>(); Document wrap = Document.parse("{p:" + p + "}"); for (Object o : (List<?>) wrap.get("p")) pl.add((Document) o);
        cmp("mongo", "aggregate " + p, t -> { List<String> out = new ArrayList<>(); for (Document d : C.apply(t).aggregate(pl)) { d.remove("_id".equals("") ? "" : "@rid"); out.add(new TreeMap<>(d).toString()); } return out; }); }
    }
    server.stop();
    System.out.println("RESULT TOTAL same=" + same + " diff=" + diff);
    System.exit(0);
  }
}
