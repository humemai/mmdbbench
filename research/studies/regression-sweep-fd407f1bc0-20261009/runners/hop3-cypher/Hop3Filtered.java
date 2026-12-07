import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.*;
import java.nio.file.*;
import java.util.*;

/** The graph lane's filtered three-hop read, timed several ways on one database built by the lane's own loader
 *  (LDBC SNB SF1 persons + KNOWS), bound parameters throughout, answers compared per id.
 *    java -cp 'lib/*:cls' Hop3Filtered <dbPath> <idsFile> <rounds> */
public class Hop3Filtered {
  interface Op { long run(Database db, long id); }

  /** Load LDBC SNB persons + KNOWS from the official CsvCompositeMergeForeign-LongDateFormatter files the way our
   *  benchmark does: age = 2026 - birth year (birthday is epoch milliseconds), city = "city_" + place, since = the
   *  creation year; one directed KNOWS per file row; commits every 5,000 records. The start ids are passed in a file,
   *  so the repro times the same 500 starts the benchmark samples. */
  static void load(String csvDir, String dbPath) throws Exception {
    try (DatabaseFactory f = new DatabaseFactory(dbPath)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        for (String ddl : new String[] { "CREATE VERTEX TYPE Person", "CREATE PROPERTY Person.id LONG",
            "CREATE PROPERTY Person.name STRING", "CREATE PROPERTY Person.age INTEGER", "CREATE PROPERTY Person.city STRING",
            "CREATE INDEX ON Person (id) UNIQUE", "CREATE EDGE TYPE KNOWS", "CREATE PROPERTY KNOWS.since INTEGER" })
          db.command("sql", ddl);
        Map<Long, RID> byId = new HashMap<>();
        List<String> persons = Files.readAllLines(Path.of(csvDir, "person_0_0.csv"));
        List<String> h = Arrays.asList(persons.get(0).split("\\|", -1));
        int iId = h.indexOf("id"), iFn = h.indexOf("firstName"), iLn = h.indexOf("lastName"), iBd = h.indexOf("birthday"), iPl = h.indexOf("place");
        db.begin();
        int n = 0;
        for (String line : persons.subList(1, persons.size())) {
          String[] c = line.split("\\|", -1);
          int year = java.time.Instant.ofEpochMilli(Long.parseLong(c[iBd])).atZone(java.time.ZoneOffset.UTC).getYear();
          MutableVertex v = db.newVertex("Person").set("id", Long.parseLong(c[iId]), "name", c[iFn] + " " + c[iLn],
              "age", Math.max(0, 2026 - year), "city", "city_" + c[iPl]).save();
          byId.put(Long.parseLong(c[iId]), v.getIdentity());
          if (++n % 5000 == 0) { db.commit(); db.begin(); }
        }
        db.commit(); db.begin(); n = 0;
        List<String> knows = Files.readAllLines(Path.of(csvDir, "person_knows_person_0_0.csv"));
        for (String line : knows.subList(1, knows.size())) {
          String[] c = line.split("\\|", -1);
          int since = (int) (1970 + Long.parseLong(c[2]) / 31_557_600_000L);
          byId.get(Long.parseLong(c[0])).asVertex().newEdge("KNOWS", byId.get(Long.parseLong(c[1])), "since", since);
          if (++n % 5000 == 0) { db.commit(); db.begin(); }
        }
        db.commit();
        System.out.println("\nLOADED " + db.countType("Person", false) + " persons, " + db.countType("KNOWS", false) + " KNOWS; ages "
            + db.query("sql", "SELECT min(age) AS lo, max(age) AS hi FROM Person").next().toJSON());
      }
    }
  }

  public static void main(String[] a) throws Exception {
    if (a[0].equals("load")) { load(a[1], a[2]); return; }
    List<Long> ids = new ArrayList<>();
    for (String s : Files.readAllLines(Path.of(a[1]))) if (!s.isBlank()) ids.add(Long.parseLong(s.trim()));
    int rounds = Integer.parseInt(a[2]);
    try (DatabaseFactory f = new DatabaseFactory(a[0]); Database db = f.open()) {
      System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
      final int personType = -1;
      LinkedHashMap<String, Op> ops = new LinkedHashMap<>();
      ops.put("cypher, the lane's query (bound $id)", (d, id) -> count(d.query("opencypher",
          "MATCH (p:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(x:Person) WHERE p.id = $id AND x.age > 41 RETURN count(DISTINCT x) AS n",
          Map.of("id", id))));
      ops.put("cypher, no labels on the middle nodes", (d, id) -> count(d.query("opencypher",
          "MATCH (p:Person)-[:KNOWS]->()-[:KNOWS]->()-[:KNOWS]->(x:Person) WHERE p.id = $id AND x.age > 41 RETURN count(DISTINCT x) AS n",
          Map.of("id", id))));
      ops.put("cypher, no filter (visited set)", (d, id) -> count(d.query("opencypher",
          "MATCH (p:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(x:Person) WHERE p.id = $id RETURN count(DISTINCT x) AS n",
          Map.of("id", id))));
      ops.put("cypher, variable length [:KNOWS*3..3]", (d, id) -> count(d.query("opencypher",
          "MATCH (p:Person)-[:KNOWS*3..3]->(x:Person) WHERE p.id = $id AND x.age > 41 RETURN count(DISTINCT x) AS n",
          Map.of("id", id))));
      ops.put("sql MATCH, the same pattern", (d, id) -> count(d.query("sql",
          "SELECT count(*) AS n FROM (MATCH {type: Person, as: p, where: (id = :id)}.out('KNOWS'){as: a}.out('KNOWS'){as: b}"
              + ".out('KNOWS'){as: x, where: (age > 41 AND NOT ($matched.b.@rid = $matched.p.@rid AND @rid = $matched.a.@rid))} "
              + "RETURN DISTINCT x)",
          Map.of("id", id))));
      ops.put("API: getEdges x3 + getInVertex, filter per path", (d, id) -> {
        // What ExpandAll does per hop: iterate Edge objects and take each target from the edge, which loads the edge
        // record; the edge RIDs give relationship uniqueness exactly as Cypher defines it.
        Vertex p = d.lookupByKey("Person", "id", id).next().getRecord().asVertex();
        HashSet<RID> out = new HashSet<>();
        for (com.arcadedb.graph.Edge e1 : p.getEdges(Vertex.DIRECTION.OUT, "KNOWS")) {
          Vertex av = e1.getInVertex();
          for (com.arcadedb.graph.Edge e2 : av.getEdges(Vertex.DIRECTION.OUT, "KNOWS")) {
            if (e2.getIdentity().equals(e1.getIdentity())) continue;
            Vertex bv = e2.getInVertex();
            for (com.arcadedb.graph.Edge e3 : bv.getEdges(Vertex.DIRECTION.OUT, "KNOWS")) {
              if (e3.getIdentity().equals(e1.getIdentity()) || e3.getIdentity().equals(e2.getIdentity())) continue;
              Vertex xv = e3.getInVertex();
              if (xv.getInteger("age") > 41) out.add(xv.getIdentity());
            }
          }
        }
        return out.size();
      });
      ops.put("API: getVertices x3, filter per path", (d, id) -> {
        Vertex p = d.lookupByKey("Person", "id", id).next().getRecord().asVertex();
        HashSet<RID> out = new HashSet<>();
        for (Vertex av : p.getVertices(Vertex.DIRECTION.OUT, "KNOWS"))
          for (Vertex bv : av.getVertices(Vertex.DIRECTION.OUT, "KNOWS"))
            for (Vertex xv : bv.getVertices(Vertex.DIRECTION.OUT, "KNOWS")) {
              // relationship uniqueness: the only way to reuse an edge on this directed chain is p->a->p->a
              if (bv.getIdentity().equals(p.getIdentity()) && xv.getIdentity().equals(av.getIdentity())) continue;
              if (xv.getInteger("age") > 41) out.add(xv.getIdentity());
            }
        return out.size();
      });
      ops.put("API: getVertices x3, filter per distinct x", (d, id) -> {
        Vertex p = d.lookupByKey("Person", "id", id).next().getRecord().asVertex();
        HashSet<RID> seen = new HashSet<>();
        for (Vertex av : p.getVertices(Vertex.DIRECTION.OUT, "KNOWS"))
          for (Vertex bv : av.getVertices(Vertex.DIRECTION.OUT, "KNOWS"))
            for (Vertex xv : bv.getVertices(Vertex.DIRECTION.OUT, "KNOWS")) {
              if (bv.getIdentity().equals(p.getIdentity()) && xv.getIdentity().equals(av.getIdentity())) continue;
              seen.add(xv.getIdentity());
            }
        int n = 0;
        for (RID r : seen) if (r.asVertex().getInteger("age") > 41) n++;
        return n;
      });
      ops.put("API: frontier with a DISTINCT per hop", (d, id) -> {
        // What a pruning expand does for a DISTINCT endpoint: each hop expands each distinct node once. The only
        // path relationship uniqueness forbids here is p->a->p->a, so x = a is kept only if another path reaches it.
        Vertex p = d.lookupByKey("Person", "id", id).next().getRecord().asVertex();
        LinkedHashSet<RID> l1 = new LinkedHashSet<>();
        l1.addAll(ridsOut(p));
        HashMap<RID, Set<RID>> via2 = new HashMap<>();   // b -> the a's that reach it
        for (RID a1 : l1) for (RID b : ridsOut(a1.asVertex())) via2.computeIfAbsent(b, k -> new HashSet<>()).add(a1);
        HashSet<RID> x3 = new HashSet<>();
        for (Map.Entry<RID, Set<RID>> e : via2.entrySet()) {
          boolean bIsP = e.getKey().equals(p.getIdentity());
          for (RID x : ridsOut(e.getKey().asVertex())) {
            if (bIsP && e.getValue().size() == 1 && e.getValue().contains(x)) continue;   // only p->x->p->x reaches it
            x3.add(x);
          }
        }
        int n = 0;
        for (RID r : x3) if (r.asVertex().getInteger("age") > 41) n++;
        return n;
      });
      // answers first
      long[][] ans = new long[ops.size()][ids.size()];
      int k = 0;
      for (Op op : ops.values()) { for (int i = 0; i < ids.size(); i++) ans[k][i] = op.run(db, ids.get(i)); k++; }
      String[] names = ops.keySet().toArray(new String[0]);
      for (int j = 1; j < names.length; j++) {
        if (names[j].contains("no filter")) continue;   // the unfiltered visited count is a different answer
        int diff = 0; for (int i = 0; i < ids.size(); i++) if (ans[j][i] != ans[0][i]) diff++;
        System.out.println("answers " + names[j] + " vs the lane's: " + (diff == 0 ? "identical" : diff + " ids differ"));
      }
      long[] f0 = ans[0].clone(); Arrays.sort(f0);
      long zeros = Arrays.stream(f0).filter(x -> x == 0).count();
      System.out.println("\nANSWER the lane's filtered count: p50 " + f0[f0.length / 2] + " max " + f0[f0.length - 1] + ", zero for "
          + zeros + " of " + f0.length + " starts; ages " + db.query("sql", "SELECT min(age) AS lo, max(age) AS hi FROM Person").next().toJSON());
      long[] v = ans[Arrays.asList(names).indexOf("cypher, no filter (visited set)")].clone(); Arrays.sort(v);
      System.out.println("visited (distinct x, no filter) p50 " + v[v.length / 2] + " max " + v[v.length - 1]);
      Map<String, List<Double>> med = new LinkedHashMap<>();
      for (int r = 0; r < rounds; r++)
        for (Map.Entry<String, Op> e : ops.entrySet()) {
          double[] t = new double[ids.size()];
          for (int i = 0; i < ids.size(); i++) { long b = System.nanoTime(); e.getValue().run(db, ids.get(i)); t[i] = (System.nanoTime() - b) / 1e6; }
          Arrays.sort(t);
          med.computeIfAbsent(e.getKey(), x -> new ArrayList<>()).add(t[t.length / 2]);
        }
      for (Map.Entry<String, List<Double>> e : med.entrySet()) {
        List<Double> l = new ArrayList<>(e.getValue().subList(1, e.getValue().size())); Collections.sort(l);
        StringBuilder sb = new StringBuilder(); for (double x : e.getValue()) sb.append(String.format("%.2f ", x));
        System.out.printf("RESULT %-44s p50 %7.3f ms   (round p50s, first is warm-up: %s)%n", e.getKey(), l.get(l.size() / 2), sb.toString().trim());
      }
      long pick = ids.get(0);
      try (ResultSet rs = db.query("opencypher", "PROFILE MATCH (p:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(x:Person) WHERE p.id = $id AND x.age > 41 RETURN count(DISTINCT x) AS n", Map.of("id", pick))) {
        while (rs.hasNext()) { Result r = rs.next(); for (String p : r.getPropertyNames()) if (p.toLowerCase().contains("plan") || p.toLowerCase().contains("profile")) System.out.println(p + ":\n" + r.getProperty(p)); }
        rs.getExecutionPlan().ifPresent(pl -> System.out.println("PLAN\n" + pl.prettyPrint(0, 2)));
      }
    }
  }
  static List<RID> ridsOut(Vertex v) {
    List<RID> l = new ArrayList<>();
    for (Vertex w : v.getVertices(Vertex.DIRECTION.OUT, "KNOWS")) l.add(w.getIdentity());
    return l;
  }
  static long count(ResultSet rs) { try (rs) { return ((Number) rs.next().getProperty("n")).longValue(); } }
}
