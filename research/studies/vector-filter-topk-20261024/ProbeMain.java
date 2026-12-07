import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.io.File;
import java.util.*;

/** Same probes as probe.py, through the Java API (engine jars of upstream main). */
public class ProbeMain {
  static Object[][] cases;
  static String tenantOf(Result r) {
    for (String k : new String[] { "record", "node", "n" }) {
      Object v = r.getProperty(k);
      if (v instanceof Document d && d.has("tenant")) return d.getString("tenant");
      if (v instanceof Result rr && rr.hasProperty("tenant")) return rr.getProperty("tenant");
    }
    return r.hasProperty("tenant") ? String.valueOf((Object) r.getProperty("tenant")) : null;
  }
  static List<Result> run(Database db, String lang, String stmt, Map<String, Object> p) {
    try (ResultSet rs = db.command(lang, stmt, p)) {
      List<Result> out = new ArrayList<>();
      while (rs.hasNext()) out.add(rs.next());
      return out;
    }
  }
  static String flat(Result r) { return r.toJSON().toString(); }
  static void del(File f) { if (f.isDirectory()) for (File c : f.listFiles()) del(c); f.delete(); }

  public static void main(String[] a) {
    File work = new File(a[0]); del(work); work.mkdirs();
    Random rnd = new Random(7);
    DatabaseFactory factory = new DatabaseFactory(new File(work, "vec").getPath());
    final Database vdb = factory.create();
    Database db = vdb;
    db.command("sql", "CREATE DOCUMENT TYPE Doc");
    db.command("sql", "CREATE PROPERTY Doc.tenant STRING");
    db.command("sql", "CREATE PROPERTY Doc.vector ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON Doc (vector) LSM_VECTOR METADATA {\"dimensions\": 4, \"similarity\": \"COSINE\"}");
    vdb.transaction(() -> {
      for (int i = 0; i < 900; i++) {
        float[] v = { 1f, (float) (rnd.nextDouble() * 0.4 - 0.2), (float) (rnd.nextDouble() * 0.4 - 0.2), (float) (rnd.nextDouble() * 0.4 - 0.2) };
        vdb.newDocument("Doc").set("tenant", "b", "vector", v).save();
      }
      for (int i = 0; i < 100; i++) {
        float[] v = { (float) (-rnd.nextDouble()), (float) (rnd.nextDouble() * 2 - 1), (float) (rnd.nextDouble() * 2 - 1), (float) (rnd.nextDouble() * 2 - 1) };
        vdb.newDocument("Doc").set("tenant", "a", "vector", v).save();
      }
    });
    Map<String, Object> P = Map.of("q", new float[] { 1f, 0f, 0f, 0f });
    System.out.println("tenant a has 100 records, tenant b 900; every b record is nearer to the query than every a record");
    String[][] vc = {
      { "V0 unfiltered k=10", "sql", "SELECT expand(`vector.neighbors`('Doc[vector]', :q, 10))" },
      { "V1 SQL vector.neighbors, WHERE after expand (post-filter), tenant a", "sql", "SELECT FROM (SELECT expand(`vector.neighbors`('Doc[vector]', :q, 10))) WHERE record.tenant = 'a'" },
      { "V2 SQL vector.neighbors, filter option (RID subquery), tenant a", "sql", "SELECT expand(`vector.neighbors`('Doc[vector]', :q, 10, {filter: (SELECT @rid FROM Doc WHERE tenant = 'a')}))" },
      { "V3 SQL vector.neighbors, where option (map), tenant a", "sql", "SELECT expand(`vector.neighbors`('Doc[vector]', :q, 10, {where: {tenant: 'a'}}))" },
      { "V4 legacy vectorNeighbors, WHERE after expand, tenant a", "sql", "SELECT FROM (SELECT expand(vectorNeighbors('Doc[vector]', :q, 10))) WHERE record.tenant = 'a'" },
      { "C1 Cypher db.index.vector.queryNodes ... YIELD ... WHERE tenant a", "opencypher", "CALL db.index.vector.queryNodes('Doc[vector]', 10, $q) YIELD node, score WHERE node.tenant = 'a' RETURN node.tenant AS tenant, score" },
      { "C2 Cypher queryNodes with a fourth (filter) argument", "opencypher", "CALL db.index.vector.queryNodes('Doc[vector]', 10, $q, {tenant: 'a'}) YIELD node, score RETURN node.tenant AS tenant, score" },
      { "C3 Cypher: vector.neighbors as a function with a filter option", "opencypher", "UNWIND `vector.neighbors`('Doc[vector]', $q, 10, {where: {tenant: 'a'}}) AS r RETURN r" },
      { "C3b Cypher: CALL vector.neighbors(...) with a filter option", "opencypher", "CALL `vector.neighbors`('Doc[vector]', $q, 10, {where: {tenant: 'a'}}) YIELD record RETURN record" },
      { "C4 Cypher queryNodes k=1000 then WHERE tenant a LIMIT 10 (over-fetch)", "opencypher", "CALL db.index.vector.queryNodes('Doc[vector]', 1000, $q) YIELD node, score WHERE node.tenant = 'a' RETURN node.tenant AS tenant, score LIMIT 10" },
    };
    for (String[] c : vc) {
      System.out.println(c[0]);
      try {
        List<Result> out = run(db, c[1], c[2], P);
        Map<String, Integer> t = new TreeMap<>();
        for (Result r : out) t.merge(String.valueOf(tenantOf(r)), 1, Integer::sum);
        System.out.println("    rows=" + out.size() + " by tenant=" + t);
      } catch (Exception e) { System.out.println("    ERROR: " + String.valueOf(e.getMessage()).replace("\n", " ")); }
    }
    db.close();

    String[][] lc = {
      { "L1 SET n:$(node.labels) (string property of a row map)", "UNWIND $nodes AS node MERGE (n:Entity {uuid: node.uuid}) SET n:$(node.labels) RETURN labels(n) AS l", "nodes" },
      { "L2 SET n:$($label) (parameter)", "MERGE (n:Entity {uuid: 'b'}) SET n:$($label) RETURN labels(n) AS l", "" },
      { "L3 SET n:$(list) (list of labels)", "MERGE (n:Entity {uuid: 'c'}) SET n:$($labels) RETURN labels(n) AS l", "" },
      { "L4 CREATE (n:$($label))", "CREATE (n:$($label) {uuid: 'd'}) RETURN labels(n) AS l", "" },
      { "L5 MERGE (n:$($label) {uuid})", "MERGE (n:$($label) {uuid: 'e'}) RETURN labels(n) AS l", "" },
      { "L5b read back: MATCH (n) WHERE n.uuid IN ['d','e'] RETURN n.uuid, labels(n)", "MATCH (n) WHERE n.uuid IN ['d','e'] RETURN n.uuid AS uuid, labels(n) AS l ORDER BY uuid", "" },
      { "L5c static control: CREATE (n:Finding {uuid:'g'}) / MERGE (n:Finding {uuid:'h'})", "CREATE (n:Finding {uuid: 'g'}) WITH n MERGE (m:Finding {uuid: 'h'}) RETURN labels(n) AS l, labels(m) AS m", "" },
      { "L6 MATCH (n:$($label))", "MATCH (n:$($label)) RETURN count(n) AS c", "" },
      { "L7 REMOVE n:$($label)", "MATCH (n:Entity {uuid: 'a'}) REMOVE n:$($label) RETURN labels(n) AS l", "" },
      { "L8 SET n:$label (bare parameter, no parentheses)", "MERGE (n:Entity {uuid: 'f'}) SET n:$label RETURN labels(n) AS l", "" },
      { "L9 WHERE n:$($label) (label predicate)", "MATCH (n:Entity) WHERE n:$($label) RETURN count(n) AS c", "" },
      { "L10 MATCH (n:Entity) WHERE $label IN labels(n)", "MATCH (n:Entity) WHERE $label IN labels(n) RETURN count(n) AS c", "" },
    };
    Map<String, Object> lp = new HashMap<>();
    lp.put("label", "Finding");
    lp.put("labels", List.of("Finding", "Person"));
    lp.put("nodes", List.of(Map.of("uuid", "a", "labels", "Finding")));
    db = new DatabaseFactory(new File(work, "lab").getPath()).create();
    for (String[] c : lc) {
      System.out.println(c[0]);
      try { System.out.println("    " + run(db, "opencypher", c[1], lp).stream().map(ProbeMain::flat).toList()); }
      catch (Exception e) { System.out.println("    ERROR: " + String.valueOf(e.getMessage()).replace("\n", " ")); }
    }
    List<String> types = new ArrayList<>();
    for (Result r : run(db, "sql", "SELECT name FROM schema:types", Map.of())) types.add(r.getProperty("name"));
    Collections.sort(types);
    System.out.println("schema types: " + types);
    db.close();
  }
}
