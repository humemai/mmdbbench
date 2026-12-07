import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.index.IndexCursor;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Whole-network LDBC SNB sf1 (the l2 lane's sf1full tier): load once, then time the lane's censored analytics queries
 * single-shot (first + warm call) with a hard wall limit per call.
 *
 *   java Golap load  <dbDir> <dataDir>
 *   java Golap run   <dbDir> <phase: nogav|gav> <q1,q2,...> [limitS=120]    (-Djfr=<q> -Dexplain=true)
 * Exit code 3 = a call hit the wall limit (halted; the driver restarts with the remaining queries).
 */
public class Golap {
  static Database db;
  static final Map<String, String> Q = new LinkedHashMap<>();
  static {
    // graph_common.py OLAP_QUERIES["triangles"] and LSQB_QUERIES, verbatim
    Q.put("triangles", "MATCH (a:Person)-[:KNOWS]-(b:Person)-[:KNOWS]-(c:Person)-[:KNOWS]-(a) "
        + "WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n");
    Q.put("lsqb_q1", "MATCH (:Country)<-[:IS_PART_OF]-(:City)<-[:IS_LOCATED_IN]-(:Person)"
        + "<-[:HAS_MEMBER]-(:Forum)-[:CONTAINER_OF]->(:Post)<-[:REPLY_OF]-(:Comment)"
        + "-[:HAS_TAG]->(:Tag)-[:HAS_TYPE]->(:TagClass) RETURN count(*) AS n");
    Q.put("lsqb_q2", "MATCH (person1:Person)-[:KNOWS]-(person2:Person), "
        + "(person1)<-[:HAS_CREATOR]-(comment:Comment)-[:REPLY_OF]->(post:Post)"
        + "-[:HAS_CREATOR]->(person2) RETURN count(*) AS n");
    Q.put("lsqb_q3", "MATCH (country:Country) "
        + "MATCH (person1:Person)-[:IS_LOCATED_IN]->(city1:City)-[:IS_PART_OF]->(country) "
        + "MATCH (person2:Person)-[:IS_LOCATED_IN]->(city2:City)-[:IS_PART_OF]->(country) "
        + "MATCH (person3:Person)-[:IS_LOCATED_IN]->(city3:City)-[:IS_PART_OF]->(country) "
        + "MATCH (person1)-[:KNOWS]-(person2)-[:KNOWS]-(person3)-[:KNOWS]-(person1) "
        + "RETURN count(*) AS n");
    Q.put("lsqb_q5", "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)"
        + "-[:HAS_TAG]->(tag2:Tag) WHERE tag1 <> tag2 RETURN count(*) AS n");
    Q.put("lsqb_q8", "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)"
        + "-[:HAS_TAG]->(tag2:Tag) WHERE NOT (comment)-[:HAS_TAG]->(tag1) "
        + "AND tag1 <> tag2 RETURN count(*) AS n");
  }

  static void out(final String s) { System.out.println(s); System.out.flush(); }

  public static void main(final String[] a) throws Exception {
    out("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", maxHeap " + (Runtime.getRuntime().maxMemory() >> 20) + " MiB");
    final DatabaseFactory f = new DatabaseFactory(a[1]);
    if (a[0].equals("load")) {
      if (f.exists()) f.open().drop();
      db = f.create();
      final long t0 = System.nanoTime();
      build(Path.of(a[2]));
      out(String.format("RESULT built in %.1f s: %s", (System.nanoTime() - t0) / 1e9, counts()));
      db.close();
      return;
    }
    db = f.open();
    final String phase = a[2];
    final double limit = a.length > 4 ? Double.parseDouble(a[4]) : 120;
    if (phase.equals("gav")) {
      // l2_graph._gav_ddl at the full network, verbatim
      db.command("sql", "DROP GRAPH ANALYTICAL VIEW IF EXISTS l2gav");
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW l2gav VERTEX TYPES (Person, Country, City, Forum, Post, Comment, Tag, TagClass) "
          + "EDGE TYPES (KNOWS, IS_LOCATED_IN, IS_PART_OF, HAS_MEMBER, CONTAINER_OF, REPLY_OF, HAS_TAG, HAS_TYPE, HAS_CREATOR, LIKES, HAS_INTEREST) "
          + "PROPERTIES (id, name, age, city) EDGE PROPERTIES (since) UPDATE MODE OFF");
      final long g0 = System.nanoTime();
      while (true) {
        String st;
        try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = ?", "l2gav")) {
          st = rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none";
        }
        if (st.equals("READY")) break;
        if (st.equals("FAILED") || st.equals("ERROR") || System.nanoTime() - g0 > 900_000_000_000L) throw new IllegalStateException(st);
        Thread.sleep(200);
      }
      out(String.format("RESULT view READY in %.2f s", (System.nanoTime() - g0) / 1e9));
    } else {
      db.command("sql", "DROP GRAPH ANALYTICAL VIEW IF EXISTS l2gav");
    }
    final String jfrQ = System.getProperty("jfr", "");
    for (final String q : a[3].split(",")) {
      if (Boolean.getBoolean("explain")) {
        try (ResultSet rs = db.query("opencypher", "EXPLAIN " + Q.get(q))) {
          out("EXPLAIN " + phase + " " + q + "\n" + rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("(no plan)"));
        } catch (final Exception e) { out("EXPLAIN failed " + e); }
      }
      for (int i = 0; i < 2; i++) {
        jdk.jfr.Recording rec = null;
        if (i == 1 && q.equals(jfrQ)) {
          rec = new jdk.jfr.Recording();
          rec.enable("jdk.ExecutionSample").withPeriod(Duration.ofMillis(10));
          rec.start();
        }
        final AtomicLong ans = new AtomicLong(-9);
        final String text = Q.get(q);
        final Thread t = new Thread(() -> {
          try (ResultSet rs = db.query("opencypher", text)) {
            while (rs.hasNext()) ans.set(firstLong(rs.next()));
          } catch (final Throwable e) { out("RESULT " + q + " ERROR " + e.toString().replace('\n', ' ')); ans.set(-2); }
        });
        t.setDaemon(true);
        final long s = System.nanoTime();
        t.start();
        t.join((long) (limit * 1000));
        final double ms = (System.nanoTime() - s) / 1e6;
        if (t.isAlive()) {
          out(String.format("RESULT %s %s %s TIMEOUT >%.0f s", phase, q, i == 0 ? "first" : "warm", limit));
          if (rec != null) rec.close();
          Runtime.getRuntime().halt(3);
        }
        if (rec != null) {
          rec.stop();
          Files.createDirectories(Path.of("/d/jfr"));
          rec.dump(Path.of("/d/jfr/" + phase + "-" + q + ".jfr"));
          rec.close();
        }
        out(String.format("RESULT %s %s %s ms %.1f answer %d", phase, q, i == 0 ? "first" : "warm", ms, ans.get()));
      }
    }
    db.close();
  }

  static long firstLong(final Result r) {
    for (final String p : r.getPropertyNames()) {
      final Object o = r.getProperty(p);
      if (o instanceof Number) return ((Number) o).longValue();
    }
    return -3;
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

}
