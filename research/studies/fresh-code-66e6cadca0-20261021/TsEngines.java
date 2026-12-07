// REMOVE WHEN: see run.sh. TsEngines: reads of a TIMESERIES type through Gremlin, GraphQL and the MongoDB wire protocol, next to SQL over the same six samples.
// Each line: engine | statement | verdict (REFUSED = threw a message naming TIMESERIES, ROWS n, THROWS other) | SQL reference count.
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.server.ArcadeDBServer;
import com.mongodb.*;
import com.mongodb.client.*;
import com.mongodb.client.model.*;
import org.bson.Document;
import java.net.ServerSocket;
import java.util.*;

public class TsEngines {
  static final String SEED = "CREATE TIMESERIES TYPE Ev TIMESTAMP ts PRECISION MILLISECOND TAGS (k STRING) FIELDS (v DOUBLE);"
      + "INSERT INTO Ev SET ts = 1792396800000, k = 'a', v = 1.0; INSERT INTO Ev SET ts = 1792396860000, k = 'b', v = 2.0; INSERT INTO Ev SET ts = 1792396920000, k = 'a', v = 3.0;"
      + "INSERT INTO Ev SET ts = 1792396980000, k = 'b', v = 4.0; INSERT INTO Ev SET ts = 1792397040000, k = 'a', v = 5.0; INSERT INTO Ev SET ts = 1792397100000, k = 'b', v = 6.0;"
      + "CREATE VERTEX TYPE P; CREATE EDGE TYPE R;";
  static String msg(Throwable e) { Throwable r = e; String all = ""; while (r != null) { all += " " + r.getMessage(); r = r.getCause(); } all = all.replace('\n', ' '); return all.contains("TIMESERIES") ? "REFUSED" : "THROWS " + e.getClass().getSimpleName() + ":" + all.substring(0, Math.min(90, all.length())); }
  static String rows(Database db, String lang, String q) {
    try (ResultSet rs = db.query(lang, q)) { List<String> out = new ArrayList<>(); while (rs.hasNext()) { Result r = rs.next(); out.add(r.toJSON().toString().replaceAll("\"@[a-z]+\":\"?[^,}]*\"?,?", "")); } return "ROWS " + out.size() + (out.size() > 0 && out.size() <= 2 ? " " + out : ""); }
    catch (Throwable e) { return msg(e); }
  }
  static int free() throws Exception { try (ServerSocket s = new ServerSocket(0)) { return s.getLocalPort(); } }
  static void p(String eng, String stmt, String verdict, String ref) { System.out.println("RESULT " + eng + " | " + stmt + " | " + verdict + " | sql=" + ref); }
  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    // ---- Gremlin + GraphQL, embedded
    DatabaseFactory f = new DatabaseFactory(a[0] + "/emb"); if (f.exists()) f.open().drop(); Database db = f.create(); db.command("sqlscript", SEED).close(); db.close();
    ArcadeGraph g = ArcadeGraph.open(a[0] + "/emb"); Database d = (Database) g.getDatabase();
    d.transaction(() -> { var x = d.newVertex("P").set("name", "x").save(); var y = d.newVertex("P").set("name", "y").save(); x.newEdge("R", y).save(); });
    String[] gq = {"g.V().hasLabel('Ev').count()", "g.V().hasLabel('Ev')", "g.V().has(label, 'Ev').count()", "g.V().has(T.label, 'Ev').count()", "g.V().has(label, within('Ev')).count()", "g.V().has(label, eq('Ev')).count()",
      "g.V().has('Ev', 'k', 'a').count()", "g.V().hasLabel('Ev').has('k', 'a').count()", "g.V().filter(label().is('Ev')).count()", "g.V().where(label().is(eq('Ev'))).count()", "g.V().label().is('Ev').count()",
      "g.V().label().where(eq('Ev')).count()", "g.V().map(label()).is('Ev').count()", "g.V().hasLabel('P').out().label().is('Ev').count()", "g.V().hasLabel('P').outE().label().is('Ev').count()", "g.E().label().is('Ev').count()",
      "g.E().hasLabel('Ev').count()", "g.E().has(label, 'Ev').count()", "g.V().outE().has(label, 'Ev').count()", "g.V().out('Ev').count()", "g.V().bothE('Ev').count()", "g.V().inE('Ev').count()", "g.V().in('R', 'Ev').count()",
      "g.V().hasLabel(within('P', 'Ev')).count()", "g.V().hasLabel(neq('P')).count()", "g.V().hasLabel(without('P')).count()", "g.V().hasLabel(startingWith('E')).count()", "g.V().hasLabel(containing('v')).count()", "g.V().hasLabel(lt('F'), gt('D')).count()",
      "g.V().hasLabel(eq('Ev')).count()", "g.V().union(hasLabel('Ev'), hasLabel('P')).count()", "g.V().choose(hasLabel('Ev'), constant(1), constant(0)).count()", "g.V().coalesce(hasLabel('Ev'), hasLabel('P')).count()", "g.V().hasLabel('P').as('a').V().hasLabel('Ev').count()",
      "g.V().has('bucket:Ev').count()", "g.V().hasLabel('bucket:Ev').count()", "g.V().hasLabel('P').repeat(out()).times(1).hasLabel('Ev').count()", "g.V().hasLabel('Ev', 'Ev').count()", "g.V().hasLabel('ev').count()",
      "g.V().has(label, 'Ev').has('k', 'a').count()", "g.V().hasLabel(P.eq('Ev').or(P.eq('P'))).count()", "g.V().not(hasLabel('P')).count()", "g.V().hasLabel('P').limit(1)", "g.V().properties('ts').count()", "g.V().has('ts').count()", "g.V().has('ts', gt(0)).count()"};
    for (String q : gq) { String v; try (ResultSet rs = g.gremlin(q).execute()) { List<String> o = new ArrayList<>(); while (rs.hasNext()) o.add(rs.next().toJSON().toString().replaceAll("\"@[a-z]+\":\"?[^,}]*\"?,?", "")); v = "ROWS " + o.size() + (o.size() <= 2 ? " " + o : ""); } catch (Throwable e) { v = msg(e); } p("gremlin", q, v, "6"); }
    g.close();
    DatabaseFactory f2 = new DatabaseFactory(a[0] + "/gql"); if (f2.exists()) f2.open().drop(); Database gd = f2.create(); gd.command("sqlscript", SEED).close();
    gd.transaction(() -> { var x = gd.newVertex("P").set("name", "x").save(); var y = gd.newVertex("P").set("name", "y").save(); x.newEdge("R", y).save(); });
    String[] sch = {
      "type Query { allEvents: [Ev] eventsByK(k: String): [Ev] eventsByV(v: Float): [Ev] eventsByTs(ts: Long): [Ev] sinceSql(ts: Long): [Ev] @sql(statement: \"SELECT FROM Ev WHERE ts >= :ts\") evCountSql: [Ev] @sql(statement: \"SELECT FROM Ev\") ps: [P] } type Ev { ts: Long k: String v: Float } type P { name: String evOut: [Ev] @relationship(type: \"Ev\", direction: OUT) evIn: [Ev] @relationship(type: \"Ev\", direction: IN) evBoth: [Ev] @relationship(type: \"Ev\", direction: BOTH) r: [P] @relationship(type: \"R\", direction: OUT) }"};
    gd.command("graphql", sch[0]).close();
    String[][] gqls = {{"{ allEvents { k v } }", "SELECT FROM Ev"}, {"{ allEvents { ts k v } }", "SELECT FROM Ev"}, {"{ eventsByK(k: \"b\") { k v } }", "SELECT FROM Ev WHERE k = 'b'"}, {"{ eventsByV(v: 2.0) { k v } }", "SELECT FROM Ev WHERE v = 2.0"},
      {"{ eventsByTs(ts: 1792396860000) { k v } }", "SELECT FROM Ev WHERE ts = 1792396860000"}, {"{ sinceSql(ts: 1792396980000) { k v } }", "SELECT FROM Ev WHERE ts >= 1792396980000"}, {"{ evCountSql { k } }", "SELECT FROM Ev"},
      {"{ ps { name evOut { k } } }", null}, {"{ ps { name evIn { k } } }", null}, {"{ ps { name evBoth { k } } }", null}, {"{ ps { name r { name } } }", null}, {"{ ps { name } }", null}};
    for (String[] q : gqls) p("graphql", q[0], rows(gd, "graphql", q[0]), q[1] == null ? "-" : rows(gd, "sql", q[1]));
    gd.close();
    // ---- Mongo
    ContextConfiguration config = new ContextConfiguration(); config.setValue("arcadedb.server.rootPath", a[0] + "/srv"); config.setValue("arcadedb.server.rootPassword", "huntplug-pw-1234"); config.setValue("arcadedb.server.httpIncomingPort", free());
    config.setValue("arcadedb.server.plugins", "MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin"); int mport = free(); config.setValue("arcadedb.mongo.port", mport); config.setValue("arcadedb.mongo.host", "127.0.0.1");
    ArcadeDBServer server = new ArcadeDBServer(config); server.start(); Database sd = server.getOrCreateDatabase("tsdb"); sd.command("sqlscript", SEED).close();
    try (MongoClient mc = MongoClients.create(MongoClientSettings.builder().applyConnectionString(new ConnectionString("mongodb://127.0.0.1:" + mport + "/?serverSelectionTimeoutMS=5000")).credential(MongoCredential.createPlainCredential("root", "tsdb", "huntplug-pw-1234".toCharArray())).build())) {
      MongoCollection<Document> c = mc.getDatabase("tsdb").getCollection("Ev");
      Map<String, java.util.function.Supplier<Object>> ops = new LinkedHashMap<>();
      ops.put("find()", () -> c.find().into(new ArrayList<>()).size()); ops.put("find({})", () -> c.find(new Document()).into(new ArrayList<>()).size()); ops.put("find({k:'b'})", () -> c.find(new Document("k", "b")).into(new ArrayList<>()).size());
      ops.put("find({v:{$gt:2}})", () -> c.find(Document.parse("{v:{$gt:2}}")).into(new ArrayList<>()).size()); ops.put("find({ts:1792396860000})", () -> c.find(new Document("ts", 1792396860000L)).into(new ArrayList<>()).size());
      ops.put("find({ts:{$gte:1792396980000}})", () -> c.find(Document.parse("{ts:{$gte:1792396980000}}")).into(new ArrayList<>()).size()); ops.put("find({$or:[{k:'a'},{v:6}]})", () -> c.find(Document.parse("{$or:[{k:'a'},{v:6}]}")).into(new ArrayList<>()).size());
      ops.put("find({k:{$in:['a']}})", () -> c.find(Document.parse("{k:{$in:['a']}}")).into(new ArrayList<>()).size()); ops.put("find().sort({v:-1})", () -> c.find().sort(Sorts.descending("v")).into(new ArrayList<>()).size());
      ops.put("find().sort({v:-1}).first v", () -> c.find().sort(Sorts.descending("v")).first()); ops.put("find().limit(2)", () -> c.find().limit(2).into(new ArrayList<>()).size()); ops.put("find().skip(4)", () -> c.find().skip(4).into(new ArrayList<>()).size());
      ops.put("find().projection({k:1})", () -> c.find().projection(Projections.include("k")).into(new ArrayList<>()).size()); ops.put("find({k:'a'}).sort({ts:1}).limit(2)", () -> c.find(new Document("k", "a")).sort(Sorts.ascending("ts")).limit(2).into(new ArrayList<>()).size());
      ops.put("countDocuments()", () -> c.countDocuments()); ops.put("countDocuments({k:'a'})", () -> c.countDocuments(new Document("k", "a"))); ops.put("countDocuments({v:{$gt:2}})", () -> c.countDocuments(Document.parse("{v:{$gt:2}}")));
      ops.put("estimatedDocumentCount()", () -> c.estimatedDocumentCount()); ops.put("distinct(k)", () -> c.distinct("k", String.class).into(new ArrayList<>()));
      ops.put("aggregate([$match k a])", () -> c.aggregate(List.of(Document.parse("{$match:{k:'a'}}"))).into(new ArrayList<>()).size()); ops.put("aggregate([$group k count])", () -> c.aggregate(List.of(Document.parse("{$group:{_id:'$k', n:{$sum:1}}}"))).into(new ArrayList<>()));
      ops.put("findOne()", () -> c.find().first()); ops.put("find({_id:..})", () -> c.find(new Document("_id", "x")).into(new ArrayList<>()).size());
      ops.put("updateMany({k:'a'},$set)", () -> c.updateMany(new Document("k", "a"), Document.parse("{$set:{z:1}}")).getModifiedCount()); ops.put("deleteMany({k:'a'})", () -> c.deleteMany(new Document("k", "a")).getDeletedCount());
      ops.put("insertOne", () -> { c.insertOne(new Document("ts", 1792397200000L).append("k", "c").append("v", 7.0)); return "inserted"; });
      for (var e : ops.entrySet()) { String v; try { v = String.valueOf(e.getValue().get()); } catch (Throwable t) { v = msg(t); } v = v.replaceAll("Document\\{\\{|\\}\\}", ""); p("mongo", e.getKey(), v.substring(0, Math.min(150, v.length())), String.valueOf(rows(sd, "sql", "SELECT FROM Ev").replaceAll(" \\[.*", ""))); }
    }
    server.stop(); System.exit(0);
  }
}
