import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * GavLsqbShape DBDIR: does a Graph Analytical View still serve walks on an LSQB-shaped schema? (2026-10-09, sweep corpus)
 *
 * Why: upstream #9534. Since #9301 the view was handed a walk only when every vertex type of the schema was listed; LSQB's
 * abstract Message (parent of Post and Comment, no records of its own) is not listed, so the view was refused for every walk
 * and LSQB ran 10-60x slower on main, with correct answers. The 2026-10-09 regression sweep did not catch it because no repro
 * timed a view-backed query. This one prints a stable verdict per query (served yes/no, by the no-view / view time ratio), so
 * the sweep's stdout diff flags the regression; the raw times go to stderr.
 *
 * Phases: nogav (no view), gav (view over every concrete type, Message unlisted: must be served), and gav+msg (one vertex
 * created in Message itself, which the view does not cover: answers must stay right, #9301; served is reported, not required).
 */
public class GavLsqbShape {
  static Database db;
  static final int PERSONS = 4000, KNOWS_PER = 10, TAGS = 50, POSTS = 20000, COMMENTS = 20000, RUNS = 7;
  static final double SERVED_RATIO = 3.0;
  static final String[][] QUERIES = {
      { "knows2", "MATCH (a:Person)-[:KNOWS]->(b:Person)-[:KNOWS]->(c:Person) RETURN count(*) AS n" },
      { "tagcreator", "MATCH (t:Tag)<-[:HAS_TAG]-(m:Post)-[:HAS_CREATOR]->(p:Person) RETURN count(*) AS n" },
      { "replyknows", "MATCH (c:Comment)-[:REPLY_OF]->(m:Post)-[:HAS_CREATOR]->(p:Person)-[:KNOWS]->(q:Person) RETURN count(*) AS n" } };

  public static void main(final String[] args) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    try {
      load();
      final Map<String, Long> base = new LinkedHashMap<>();
      final Map<String, Double> baseMs = new LinkedHashMap<>();
      for (final String[] q : QUERIES) {
        base.put(q[0], count(q[1]));
        baseMs.put(q[0], timeMs(q[1]));
        System.out.println("RESULT nogav " + q[0] + " count=" + base.get(q[0]));
      }
      view();
      phase("gav", base, baseMs, true);
      db.transaction(() -> db.newVertex("Message").set("id", -1L).save());
      phase("gav+msg", base, baseMs, false);
    } finally {
      db.drop();
    }
  }

  static void phase(final String name, final Map<String, Long> base, final Map<String, Double> baseMs, final boolean requireServed) {
    for (final String[] q : QUERIES) {
      final long n = count(q[1]);
      final double ms = timeMs(q[1]);
      final double ratio = baseMs.get(q[0]) / ms;
      System.err.printf("TIME %s %s nogav %.2f ms view %.2f ms ratio %.1f%n", name, q[0], baseMs.get(q[0]), ms, ratio);
      System.out.println("RESULT " + name + " " + q[0] + " count=" + (n == base.get(q[0]) ? "same" : n + " vs " + base.get(q[0]))
          + (requireServed ? " served=" + (ratio >= SERVED_RATIO ? "yes" : "NO") : ""));
    }
  }

  static long count(final String cypher) {
    try (ResultSet rs = db.query("opencypher", cypher)) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }

  static double timeMs(final String cypher) {
    count(cypher); // warm-up
    final double[] t = new double[RUNS];
    for (int i = 0; i < RUNS; i++) {
      final long t0 = System.nanoTime();
      count(cypher);
      t[i] = (System.nanoTime() - t0) / 1e6;
    }
    Arrays.sort(t);
    return t[RUNS / 2];
  }

  static void load() {
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE VERTEX TYPE Tag");
    db.command("sql", "CREATE VERTEX TYPE Message");
    db.command("sql", "CREATE VERTEX TYPE Post EXTENDS Message");
    db.command("sql", "CREATE VERTEX TYPE Comment EXTENDS Message");
    for (final String e : new String[] { "KNOWS", "HAS_TAG", "HAS_CREATOR", "REPLY_OF" })
      db.command("sql", "CREATE EDGE TYPE " + e);
    final Random r = new Random(1);
    final List<MutableVertex> persons = new ArrayList<>(), tags = new ArrayList<>(), posts = new ArrayList<>();
    db.begin();
    for (int i = 0; i < PERSONS; i++)
      persons.add(db.newVertex("Person").set("id", (long) i).save());
    for (int i = 0; i < TAGS; i++)
      tags.add(db.newVertex("Tag").set("id", (long) i).save());
    db.commit();
    db.begin();
    for (int i = 0; i < PERSONS; i++)
      for (int k = 0; k < KNOWS_PER; k++)
        persons.get(i).newEdge("KNOWS", persons.get(r.nextInt(PERSONS)));
    db.commit();
    db.begin();
    for (int i = 0; i < POSTS; i++) {
      final MutableVertex p = db.newVertex("Post").set("id", (long) i).save();
      p.newEdge("HAS_CREATOR", persons.get(r.nextInt(PERSONS)));
      p.newEdge("HAS_TAG", tags.get(r.nextInt(TAGS)));
      posts.add(p);
      if (i % 5000 == 4999) {
        db.commit();
        db.begin();
      }
    }
    for (int i = 0; i < COMMENTS; i++) {
      final MutableVertex c = db.newVertex("Comment").set("id", (long) (POSTS + i)).save();
      c.newEdge("HAS_CREATOR", persons.get(r.nextInt(PERSONS)));
      c.newEdge("REPLY_OF", posts.get(r.nextInt(POSTS)));
      if (i % 5000 == 4999) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
  }

  static void view() throws InterruptedException {
    // every concrete type, Message unlisted, as l2_graph's full-network view and upstream's LSQB runner build it
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (Person, Tag, Post, Comment) "
        + "EDGE TYPES (KNOWS, HAS_TAG, HAS_CREATOR, REPLY_OF) PROPERTIES (id) UPDATE MODE OFF");
    final long g0 = System.nanoTime();
    while (true) {
      String status;
      try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) {
        status = rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none";
      }
      if (status.equals("READY"))
        break;
      if (status.equals("FAILED") || status.equals("ERROR") || System.nanoTime() - g0 > 300_000_000_000L)
        throw new IllegalStateException("view " + status);
      Thread.sleep(100);
    }
    System.out.println("RESULT view READY");
  }
}
