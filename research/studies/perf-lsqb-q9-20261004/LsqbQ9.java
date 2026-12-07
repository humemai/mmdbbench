import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Identifiable;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.index.IndexCursor;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.DocumentType;

import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.*;

/**
 * LSQB q9 on the l2 analytics lane's capped slice, loaded the way the lane's ArcadeGraphEmbedded.build and build_messages
 * load it (same DDL, same Java calls, same 5,000-record commits), then answered several ways in one JVM.
 *
 *   java LsqbQ9 <dbDir> <dataDir> <rounds> <phases> <variants>
 *
 * phases: comma list of nogav, lanegav (the lane's view: Person + KNOWS), fullgav (Person, Tag + KNOWS, HAS_INTEREST),
 * allgav (every vertex and edge type of the corpus).
 * variants: comma list of the keys of Q below, plus java_floor and java_rows. Each variant runs once untimed-for-the-
 * ratio (its first touch, reported as cold) and then rounds times, interleaved across variants. A variant whose cold run
 * exceeds -Dcap seconds (default 90) gets no further runs. -Djfr=variant records a JFR (10 ms samples, 64 frames) over
 * that variant's timed runs only, dumped to /w/out. -Dexplain=true prints EXPLAIN for every Cypher/SQL variant once.
 */
public class LsqbQ9 {
  static final Map<String, String[]> Q = new LinkedHashMap<>(); // name -> {language, text}

  static void q(final String name, final String lang, final String text) {
    Q.put(name, new String[] { lang, text });
  }

  static {
    // the lane's text: benchmarks/experiments/graph_common.py LSQB_QUERIES["lsqb_q9"], concatenated as Python does
    q("cy_lane", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)"
        + "-[:HAS_INTEREST]->(tag:Tag) WHERE NOT (person1)-[:KNOWS]-(person3) "
        + "AND person1.id <> person3.id RETURN count(*) AS n");
    // LSQB's own cypher/q9.cypher (github.com/ldbc/lsqb at 242cb2fd31), byte for byte
    q("cy_lsqb", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)\n"
        + "WHERE NOT (person1)-[:KNOWS]-(person3)\n  AND person1 <> person3\nRETURN count(*) AS count\n");
    // the lane's text with one change: the node inequality as LSQB writes it
    q("cy_lane_nodeneq", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)"
        + "-[:HAS_INTEREST]->(tag:Tag) WHERE NOT (person1)-[:KNOWS]-(person3) "
        + "AND person1 <> person3 RETURN count(*) AS n");
    // inequality through id(), as LSQB's LadybugDB text spells it
    q("cy_lane_idfn", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)"
        + "-[:HAS_INTEREST]->(tag:Tag) WHERE NOT (person1)-[:KNOWS]-(person3) "
        + "AND id(person1) <> id(person3) RETURN count(*) AS n");
    // the lane's text with the two conjuncts swapped
    q("cy_lane_swap", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)"
        + "-[:HAS_INTEREST]->(tag:Tag) WHERE person1.id <> person3.id "
        + "AND NOT (person1)-[:KNOWS]-(person3) RETURN count(*) AS n");
    // the lane's text with every relationship named
    q("cy_lane_named", "opencypher", "MATCH (person1:Person)-[k1:KNOWS]-(person2:Person)-[k2:KNOWS]-(person3:Person)"
        + "-[h:HAS_INTEREST]->(tag:Tag) WHERE NOT (person1)-[:KNOWS]-(person3) "
        + "AND person1.id <> person3.id RETURN count(*) AS n");
    // the anti-join as an EXISTS subquery
    q("cy_lane_exists", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)"
        + "-[:HAS_INTEREST]->(tag:Tag) WHERE NOT EXISTS { MATCH (person1)-[:KNOWS]-(person3) } "
        + "AND person1.id <> person3.id RETURN count(*) AS n");
    // LSQB's own memgraph/q9.cypher (OPTIONAL MATCH + IS NULL), byte for byte
    q("cy_memgraph", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(mutualFriend:Person)-[:KNOWS]-(person2:Person)-[:HAS_INTEREST]->(tag:Tag)\n"
        + "WHERE person1 <> person2\nOPTIONAL MATCH (person1)-[k:KNOWS]-(person2)\nWITH person1, k\nWHERE k IS NULL\n"
        + "RETURN count(*) AS count\n");
    // the anti-join before the tag hop (same answer: one row per (person1, person2, person3) path survives)
    q("cy_pre_tag", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person) "
        + "WHERE NOT (person1)-[:KNOWS]-(person3) AND person1.id <> person3.id "
        + "MATCH (person3)-[:HAS_INTEREST]->(tag:Tag) RETURN count(*) AS n");
    // pairs first: count the two-hop paths per (person1, person3), test each pair once, then multiply by the tags
    q("cy_pairs", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(person3:Person) "
        + "WHERE person1.id <> person3.id WITH person1, person3, count(*) AS paths "
        + "WHERE NOT (person1)-[:KNOWS]-(person3) "
        + "MATCH (person3)-[:HAS_INTEREST]->(tag:Tag) RETURN sum(paths) AS n");
    // q6, the same chain with no anti-join: the lane's text and LSQB's (control for the anti-join's own cost)
    q("q6_lane", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)"
        + "-[:HAS_INTEREST]->(tag:Tag) WHERE person1.id <> person3.id RETURN count(*) AS n");
    q("q6_lsqb", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)\n"
        + "WHERE person1 <> person3\nRETURN count(*) AS count\n");
    // q5 and q8 carry the same rewrite (tag1.id <> tag2.id): the lane's texts, then the node inequality LSQB writes
    q("q5_lane", "opencypher", "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)"
        + "-[:HAS_TAG]->(tag2:Tag) WHERE tag1.id <> tag2.id RETURN count(*) AS n");
    q("q5_nodeneq", "opencypher", "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)"
        + "-[:HAS_TAG]->(tag2:Tag) WHERE tag1 <> tag2 RETURN count(*) AS n");
    q("q8_lane", "opencypher", "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)"
        + "-[:HAS_TAG]->(tag2:Tag) WHERE NOT (comment)-[:HAS_TAG]->(tag1) "
        + "AND tag1.id <> tag2.id RETURN count(*) AS n");
    q("q8_nodeneq", "opencypher", "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)"
        + "-[:HAS_TAG]->(tag2:Tag) WHERE NOT (comment)-[:HAS_TAG]->(tag1) "
        + "AND tag1 <> tag2 RETURN count(*) AS n");
    // ArcadeDB SQL MATCH with a NOT pattern
    q("sql_match", "sql", "SELECT count(*) AS n FROM (MATCH {type: Person, as: person1}.both('KNOWS'){type: Person, as: person2}"
        + ".both('KNOWS'){type: Person, as: person3, where: ($matched.person1 <> $currentMatch)}"
        + ".out('HAS_INTEREST'){type: Tag, as: tag}, NOT {as: person1}.both('KNOWS'){as: person3} "
        + "RETURN person1, person2, person3, tag)");
    // SQL MATCH, built up one hop at a time (to locate a disagreement)
    q("sql_m1", "sql", "SELECT count(*) AS n FROM (MATCH {type: Person, as: person1}.both('KNOWS'){type: Person, as: person2} "
        + "RETURN person1, person2)");
    q("sql_m2", "sql", "SELECT count(*) AS n FROM (MATCH {type: Person, as: person1}.both('KNOWS'){type: Person, as: person2}"
        + ".both('KNOWS'){type: Person, as: person3, where: ($matched.person1 <> $currentMatch)} RETURN person1, person2, person3)");
    q("sql_m3", "sql", "SELECT count(*) AS n FROM (MATCH {type: Person, as: person1}.both('KNOWS'){type: Person, as: person2}"
        + ".both('KNOWS'){type: Person, as: person3, where: ($matched.person1 <> $currentMatch)}"
        + ".out('HAS_INTEREST'){type: Tag, as: tag} RETURN person1, person2, person3, tag)");
    q("sql_m2not", "sql", "SELECT count(*) AS n FROM (MATCH {type: Person, as: person1}.both('KNOWS'){type: Person, as: person2}"
        + ".both('KNOWS'){type: Person, as: person3, where: ($matched.person1 <> $currentMatch)}, "
        + "NOT {as: person1}.both('KNOWS'){as: person3} RETURN person1, person2, person3)");
    q("cy_m2", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person) "
        + "WHERE person1 <> person3 RETURN count(*) AS n");
    q("cy_m2not", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person) "
        + "WHERE NOT (person1)-[:KNOWS]-(person3) AND person1 <> person3 RETURN count(*) AS n");
  }

  static Database db;
  static final StringBuilder LOG = new StringBuilder();

  static void out(final String s) {
    System.out.println(s);
    System.out.flush();
  }

  public static void main(final String[] args) throws Exception {
    final String dbDir = args[0];
    final Path data = Path.of(args[1]);
    final int rounds = Integer.parseInt(args[2]);
    final String[] phases = args[3].split(",");
    final String[] variants = args[4].split(",");
    final double capS = Double.parseDouble(System.getProperty("cap", "90"));
    final String jfrVariant = System.getProperty("jfr", "");

    out("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", cpus " + Runtime.getRuntime().availableProcessors() + ", maxHeap "
        + (Runtime.getRuntime().maxMemory() >> 20) + " MiB, data " + data.getFileName());

    final DatabaseFactory f = new DatabaseFactory(dbDir);
    if (f.exists())
      f.open().drop();
    db = f.create();
    final long t0 = System.nanoTime();
    build(data);
    out(String.format("RESULT built in %.1f s: %s", (System.nanoTime() - t0) / 1e9, counts()));

    for (final String phase : phases) {
      setPhase(phase);
      if (Boolean.getBoolean("explain"))
        for (final String v : variants)
          if (Q.containsKey(v))
            explain(phase, v);
      final Map<String, List<Double>> times = new LinkedHashMap<>();
      final Set<String> capped = new HashSet<>();
      for (final String v : variants) {
        final long s = System.nanoTime();
        final long ans = run(v);
        final double sec = (System.nanoTime() - s) / 1e9;
        out(String.format("RESULT %s %-16s cold %9.3f s answer %d", phase, v, sec, ans));
        times.put(v, new ArrayList<>());
        if (sec > capS)
          capped.add(v);
      }
      for (int r = 0; r < rounds; r++)
        for (final String v : variants) {
          if (capped.contains(v))
            continue;
          jdk.jfr.Recording rec = null;
          if (v.equals(jfrVariant)) {
            rec = new jdk.jfr.Recording();
            rec.enable("jdk.ExecutionSample").withPeriod(Duration.ofMillis(10));
            rec.enable("jdk.ObjectAllocationSample");
            rec.start();
          }
          final long s = System.nanoTime();
          final long ans = run(v);
          final double sec = (System.nanoTime() - s) / 1e9;
          if (rec != null) {
            rec.stop();
            Files.createDirectories(Path.of("/w/out"));
            rec.dump(Path.of("/w/out/" + phase + "-" + v + "-r" + r + ".jfr"));
            rec.close();
          }
          times.get(v).add(sec);
          out(String.format("RESULT %s %-16s run%d %9.3f s answer %d", phase, v, r, sec, ans));
        }
      for (final Map.Entry<String, List<Double>> e : times.entrySet()) {
        final List<Double> l = new ArrayList<>(e.getValue());
        Collections.sort(l);
        out(String.format("SUMMARY %s %-16s n=%d median %s min %s", phase, e.getKey(), l.size(),
            l.isEmpty() ? "-" : String.format("%.4f", l.get(l.size() / 2)), l.isEmpty() ? "-" : String.format("%.4f", l.get(0))));
      }
    }
    db.close();
  }

  // ------------------------------------------------------------------ load, as l2_graph.ArcadeGraphEmbedded does
  static void build(final Path data) throws Exception {
    for (final String ddl : new String[] { "CREATE VERTEX TYPE Person", "CREATE PROPERTY Person.id LONG", "CREATE PROPERTY Person.name STRING",
        "CREATE PROPERTY Person.age INTEGER", "CREATE PROPERTY Person.city STRING", "CREATE INDEX ON Person (id) UNIQUE",
        "CREATE EDGE TYPE KNOWS", "CREATE PROPERTY KNOWS.since INTEGER" })
      db.command("sql", ddl);
    final Map<Long, MutableVertex> verts = new HashMap<>();
    db.begin();
    int n = 0;
    try (BufferedReader r = Files.newBufferedReader(data.resolve("persons.tsv"))) {
      for (String line; (line = r.readLine()) != null; ) {
        final String[] c = line.split("\t", -1);
        final MutableVertex v = db.newVertex("Person");
        v.set("id", Long.parseLong(c[0]));
        v.set("name", c[1]);
        v.set("age", Long.parseLong(c[2]));
        v.set("city", c[3]);
        v.save();
        verts.put(Long.parseLong(c[0]), v);
        if (++n % 5000 == 0) {
          db.commit();
          db.begin();
        }
      }
    }
    db.commit();
    db.begin();
    n = 0;
    try (BufferedReader r = Files.newBufferedReader(data.resolve("knows.tsv"))) {
      for (String line; (line = r.readLine()) != null; ) {
        final String[] c = line.split("\t", -1);
        verts.get(Long.parseLong(c[0])).newEdge("KNOWS", verts.get(Long.parseLong(c[1])), "since", Long.parseLong(c[2]));
        if (++n % 5000 == 0) {
          db.commit();
          db.begin();
        }
      }
    }
    db.commit();
    // the message half: l2_graph._msg_schema_ddl and build_messages
    db.command("sql", "CREATE VERTEX TYPE Message");
    for (final String label : new String[] { "Country", "City", "Forum", "Post", "Comment", "Tag", "TagClass" }) {
      if (label.equals("Post") || label.equals("Comment"))
        db.command("sql", "CREATE VERTEX TYPE " + label + " EXTENDS Message");
      else
        db.command("sql", "CREATE VERTEX TYPE " + label);
      db.command("sql", "CREATE PROPERTY " + label + ".id LONG");
      db.command("sql", "CREATE INDEX ON " + label + " (id) UNIQUE");
    }
    for (final String rel : new String[] { "IS_LOCATED_IN", "IS_PART_OF", "HAS_MEMBER", "CONTAINER_OF", "REPLY_OF", "HAS_TAG", "HAS_TYPE",
        "HAS_CREATOR", "LIKES", "HAS_INTEREST" })
      db.command("sql", "CREATE EDGE TYPE " + rel);
    db.begin();
    n = 0;
    try (BufferedReader r = Files.newBufferedReader(data.resolve("msg_vertices.tsv"))) {
      for (String line; (line = r.readLine()) != null; ) {
        final String[] c = line.split("\t", -1);
        final MutableVertex v = db.newVertex(c[0]);
        v.set("id", Long.parseLong(c[1]));
        v.save();
        if (++n % 5000 == 0) {
          db.commit();
          db.begin();
        }
      }
    }
    db.commit();
    db.begin();
    n = 0;
    int skipped = 0;
    try (BufferedReader r = Files.newBufferedReader(data.resolve("msg_edges.tsv"))) {
      for (String line; (line = r.readLine()) != null; ) {
        final String[] c = line.split("\t", -1);
        final Vertex sv = lookup(c[1], Long.parseLong(c[3]));
        final Vertex dv = lookup(c[2], Long.parseLong(c[4]));
        if (sv == null || dv == null) {
          skipped++;
          continue;
        }
        sv.newEdge(c[0], dv);
        if (++n % 5000 == 0) {
          db.commit();
          db.begin();
        }
      }
    }
    db.commit();
    out("RESULT message edges " + n + ", skipped " + skipped);
  }

  static Vertex lookup(final String label, final long id) {
    final IndexCursor cur = db.lookupByKey(label, "id", id);
    return cur.hasNext() ? cur.next().getRecord().asVertex() : null;
  }

  static String counts() {
    final StringBuilder sb = new StringBuilder();
    for (final String t : new String[] { "Person", "KNOWS", "HAS_INTEREST", "Tag", "Message", "HAS_MEMBER", "HAS_CREATOR", "LIKES" })
      sb.append(t).append('=').append(db.countType(t, true)).append(' ');
    return sb.toString().trim();
  }

  // ------------------------------------------------------------------ views
  static void setPhase(final String phase) throws InterruptedException {
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW IF EXISTS l2gav");
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW IF EXISTS q9gav");
    String name = null;
    if (phase.equals("lanegav")) {
      name = "l2gav"; // l2_graph.ArcadeGraphEmbedded.post_build, verbatim
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW l2gav VERTEX TYPES (Person) EDGE TYPES (KNOWS) "
          + "PROPERTIES (id, name, age, city) EDGE PROPERTIES (since) UPDATE MODE OFF");
    } else if (phase.equals("fullgav")) {
      name = "q9gav";
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW q9gav VERTEX TYPES (Person, Tag) EDGE TYPES (KNOWS, HAS_INTEREST) "
          + "PROPERTIES (id) UPDATE MODE OFF");
    } else if (phase.equals("allgav")) {
      name = "q9gav"; // every vertex and edge type the corpus holds, as upstream's own LSQB runner builds its view
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW q9gav VERTEX TYPES (Country, City, TagClass, Tag, Person, Forum, Post, Comment) "
          + "EDGE TYPES (IS_PART_OF, IS_LOCATED_IN, HAS_MEMBER, CONTAINER_OF, REPLY_OF, HAS_TAG, HAS_TYPE, HAS_CREATOR, KNOWS, LIKES, "
          + "HAS_INTEREST) PROPERTIES (id) UPDATE MODE OFF");
    } else if (!phase.equals("nogav"))
      throw new IllegalArgumentException(phase);
    if (name == null)
      return;
    final long g0 = System.nanoTime();
    while (true) {
      String status;
      try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = ?", name)) {
        status = rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none";
      }
      if (status.equals("READY"))
        break;
      if (status.equals("FAILED") || status.equals("ERROR") || System.nanoTime() - g0 > 600_000_000_000L)
        throw new IllegalStateException("view " + name + " " + status);
      Thread.sleep(100);
    }
    out(String.format("RESULT view %s READY in %.2f s", name, (System.nanoTime() - g0) / 1e9));
  }

  static void explain(final String phase, final String v) {
    final String[] lt = Q.get(v);
    try (ResultSet rs = db.query(lt[0], "EXPLAIN " + lt[1])) {
      String plan = rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("(no plan)");
      out("EXPLAIN " + phase + " " + v + "\n" + plan);
    } catch (final Exception e) {
      out("EXPLAIN " + phase + " " + v + " failed: " + e);
    }
  }

  // ------------------------------------------------------------------ the variants
  static long run(final String v) {
    if (v.equals("java_floor"))
      return javaFloor();
    if (v.equals("java_rows"))
      return javaRows();
    if (v.startsWith("profile:")) {
      final String[] lt = Q.get(v.substring(8));
      try (ResultSet rs = db.query(lt[0], "PROFILE " + lt[1])) {
        long ans = -1;
        while (rs.hasNext())
          ans = firstLong(rs.next());
        out("PROFILE " + v + "\n" + rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("(no plan)"));
        return ans;
      }
    }
    final String[] lt = Q.get(v);
    if (lt == null)
      throw new IllegalArgumentException(v);
    try (ResultSet rs = db.query(lt[0], lt[1])) {
      long ans = -1;
      while (rs.hasNext())
        ans = firstLong(rs.next());
      return ans;
    } catch (final Exception e) {
      out("RESULT " + v + " ERROR " + e.toString().replace('\n', ' '));
      return -2;
    }
  }

  static long firstLong(final Result r) {
    for (final String p : r.getPropertyNames()) {
      final Object o = r.getProperty(p);
      if (o instanceof Number)
        return ((Number) o).longValue();
    }
    return -3;
  }

  static Set<Integer> buckets(final String type) {
    final Set<Integer> s = new HashSet<>();
    final DocumentType t = db.getSchema().getType(type);
    for (final var b : t.getBuckets(true))
      s.add(b.getFileId());
    return s;
  }

  /**
   * The hand-written floor over the engine API: for each person1, its KNOWS neighbours (both directions) once as the
   * anti-join set; walk person2, person3 by RID; skip person3 == person1 or a neighbour of person1; add person3's Tag
   * interests, counted once per person3 and remembered. Same answer as the Cypher, one row per (p1, p2, p3, tag).
   */
  static long javaFloor() {
    final Set<Integer> personB = buckets("Person"), tagB = buckets("Tag");
    final Map<RID, Integer> tags = new HashMap<>();
    long count = 0;
    for (final Iterator<? extends Identifiable> it = db.iterateType("Person", true); it.hasNext(); ) {
      final Vertex p1 = it.next().asVertex();
      final RID r1 = p1.getIdentity();
      final List<RID> n1 = new ArrayList<>();
      for (final RID r : p1.getConnectedVertexRIDs(Vertex.DIRECTION.BOTH, "KNOWS"))
        if (personB.contains(r.getBucketId()))
          n1.add(r);
      final Set<RID> anti = new HashSet<>(n1);
      for (final RID r2 : n1)
        for (final RID r3 : r2.asVertex().getConnectedVertexRIDs(Vertex.DIRECTION.BOTH, "KNOWS")) {
          if (!personB.contains(r3.getBucketId()) || r3.equals(r1) || anti.contains(r3))
            continue;
          Integer t = tags.get(r3);
          if (t == null) {
            int c = 0;
            for (final RID rt : r3.asVertex().getConnectedVertexRIDs(Vertex.DIRECTION.OUT, "HAS_INTEREST"))
              if (tagB.contains(rt.getBucketId()))
                c++;
            tags.put(r3, t = c);
          }
          count += t;
        }
    }
    return count;
  }

  /**
   * The same answer the way the Cypher pipeline shapes it, without Cypher: every (p1, p2, p3, tag) row is produced
   * through getVertices(), and the anti-join is tested on each row with isConnectedTo(p3, BOTH, KNOWS).
   */
  static long javaRows() {
    long count = 0;
    for (final Iterator<? extends Identifiable> it = db.iterateType("Person", true); it.hasNext(); ) {
      final Vertex p1 = it.next().asVertex();
      for (final Vertex p2 : p1.getVertices(Vertex.DIRECTION.BOTH, "KNOWS")) {
        if (!p2.getTypeName().equals("Person"))
          continue;
        for (final Vertex p3 : p2.getVertices(Vertex.DIRECTION.BOTH, "KNOWS")) {
          if (!p3.getTypeName().equals("Person"))
            continue;
          for (final Vertex t : p3.getVertices(Vertex.DIRECTION.OUT, "HAS_INTEREST")) {
            if (!t.getTypeName().equals("Tag"))
              continue;
            if (p1.isConnectedTo(p3, Vertex.DIRECTION.BOTH, "KNOWS") || p1.getIdentity().equals(p3.getIdentity()))
              continue;
            count++;
          }
        }
      }
    }
    return count;
  }
}
