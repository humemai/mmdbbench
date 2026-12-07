// REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-graph-20261008 or validity-docs-ts-20261008)
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * A randomized differential for the LSQB-shaped count queries our benchmark runs (the nine texts of LSQB q1 to q9 as the benchmark sends them, and variants of them with
 * directed, undirected, and mixed hops, other anti-join directions, a chain of two and of four hops, a different edge type per hop), on small random LDBC-like graphs with
 * hubs, parallel edges, reciprocal edges and (on odd seeds) self loops. Each query is asked as written and, as the oracle, with the same predicate after a WITH (the row
 * pipeline: no COUNT push-down can match), in four situations: no Graph Analytical View, a narrow view (Person and KNOWS, what the benchmark's ArcadeDB adapter builds), a
 * wide view over every type, and the wide view again from several threads at once (the merged undirected views of PR #9284 are built once per snapshot and shared). With
 * -Dpressure=true a thread allocates and drops large arrays while the threads run, so the soft references that hold the cached views are cleared and rebuilt under load.
 *
 *   java LsqbDiff <empty directory> <seeds> <threads>
 *
 * Prints "MISMATCH" for every answer that differs from the oracle's (the first seeds), "ANS" lines (one per seed and query, all four answers; run on two builds and diff them),
 * and "SUMMARY" lines (mismatches per situation and query over all seeds, and how often the plan of the written query holds a count push-down).
 */
public class LsqbDiff {
  static final String[] LABELS = { "Country", "City", "Person", "Forum", "Post", "Comment", "Tag", "TagClass" };
  static final String[] EDGES = { "IS_PART_OF", "IS_LOCATED_IN", "HAS_MEMBER", "CONTAINER_OF", "REPLY_OF", "HAS_TAG", "HAS_TYPE", "KNOWS", "HAS_CREATOR", "LIKES", "HAS_INTEREST" };

  /** label, written text (null = built from the parts), oracle text parts */
  static final class Q {
    final String label, written, oracle;

    Q(final String label, final String written, final String oracle) {
      this.label = label;
      this.written = written;
      this.oracle = oracle;
    }
  }

  static final List<Q> QUERIES = new ArrayList<>();

  /** a query whose written form is `MATCH pattern WHERE where RETURN count(*)` and whose oracle moves the WHERE after a WITH of vars */
  static void q(final String label, final String pattern, final String where, final String vars) {
    QUERIES.add(new Q(label, "MATCH " + pattern + (where == null ? "" : " WHERE " + where) + " RETURN count(*) AS n",
        "MATCH " + pattern + " WITH " + vars + (where == null ? "" : " WHERE " + where) + " RETURN count(*) AS n"));
  }

  static {
    // the benchmark's own texts (graph_common.LSQB_QUERIES), the oracle names the anonymous nodes
    QUERIES.add(new Q("q1", "MATCH (:Country)<-[:IS_PART_OF]-(:City)<-[:IS_LOCATED_IN]-(:Person)<-[:HAS_MEMBER]-(:Forum)-[:CONTAINER_OF]->(:Post)<-[:REPLY_OF]-(:Comment)-[:HAS_TAG]->(:Tag)-[:HAS_TYPE]->(:TagClass) RETURN count(*) AS n",
        "MATCH (a1:Country)<-[:IS_PART_OF]-(a2:City)<-[:IS_LOCATED_IN]-(a3:Person)<-[:HAS_MEMBER]-(a4:Forum)-[:CONTAINER_OF]->(a5:Post)<-[:REPLY_OF]-(a6:Comment)-[:HAS_TAG]->(a7:Tag)-[:HAS_TYPE]->(a8:TagClass) WITH a1, a2, a3, a4, a5, a6, a7, a8 RETURN count(*) AS n"));
    QUERIES.add(new Q("q2", "MATCH (person1:Person)-[:KNOWS]-(person2:Person), (person1)<-[:HAS_CREATOR]-(comment:Comment)-[:REPLY_OF]->(post:Post)-[:HAS_CREATOR]->(person2) RETURN count(*) AS n",
        "MATCH (person1:Person)-[:KNOWS]-(person2:Person), (person1)<-[:HAS_CREATOR]-(comment:Comment)-[:REPLY_OF]->(post:Post)-[:HAS_CREATOR]->(person2) WITH person1, person2, comment, post RETURN count(*) AS n"));
    final String q3 = "MATCH (country:Country) MATCH (person1:Person)-[:IS_LOCATED_IN]->(city1:City)-[:IS_PART_OF]->(country) MATCH (person2:Person)-[:IS_LOCATED_IN]->(city2:City)-[:IS_PART_OF]->(country) "
        + "MATCH (person3:Person)-[:IS_LOCATED_IN]->(city3:City)-[:IS_PART_OF]->(country) MATCH (person1)-[:KNOWS]-(person2)-[:KNOWS]-(person3)-[:KNOWS]-(person1)";
    QUERIES.add(new Q("q3", q3 + " RETURN count(*) AS n", q3 + " WITH country, person1, person2, person3, city1, city2, city3 RETURN count(*) AS n"));
    QUERIES.add(new Q("q4", "MATCH (:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person), (message)<-[:LIKES]-(liker:Person), (message)<-[:REPLY_OF]-(comment:Comment) RETURN count(*) AS n",
        "MATCH (a1:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person), (message)<-[:LIKES]-(liker:Person), (message)<-[:REPLY_OF]-(comment:Comment) WITH a1, message, creator, liker, comment RETURN count(*) AS n"));
    QUERIES.add(new Q("q5", "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(tag2:Tag) WHERE tag1.id <> tag2.id RETURN count(*) AS n",
        "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(tag2:Tag) WITH tag1, message, comment, tag2 WHERE tag1.id <> tag2.id RETURN count(*) AS n"));
    QUERIES.add(new Q("q6", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag) WHERE person1.id <> person3.id RETURN count(*) AS n",
        "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag) WITH person1, person2, person3, tag WHERE person1.id <> person3.id RETURN count(*) AS n"));
    QUERIES.add(new Q("q7", "MATCH (:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person) OPTIONAL MATCH (message)<-[:LIKES]-(liker:Person) OPTIONAL MATCH (message)<-[:REPLY_OF]-(comment:Comment) RETURN count(*) AS n",
        "MATCH (a1:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person) WITH a1, message, creator OPTIONAL MATCH (message)<-[:LIKES]-(liker:Person) WITH a1, message, creator, liker OPTIONAL MATCH (message)<-[:REPLY_OF]-(comment:Comment) RETURN count(*) AS n"));
    QUERIES.add(new Q("q8", "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(tag2:Tag) WHERE NOT (comment)-[:HAS_TAG]->(tag1) AND tag1.id <> tag2.id RETURN count(*) AS n",
        "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(tag2:Tag) WITH tag1, message, comment, tag2 WHERE NOT (comment)-[:HAS_TAG]->(tag1) AND tag1.id <> tag2.id RETURN count(*) AS n"));
    QUERIES.add(new Q("q9", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag) WHERE NOT (person1)-[:KNOWS]-(person3) AND person1.id <> person3.id RETURN count(*) AS n",
        "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag) WITH person1, person2, person3, tag WHERE NOT (person1)-[:KNOWS]-(person3) AND person1.id <> person3.id RETURN count(*) AS n"));

    // directed, undirected and mixed variants
    final String v3 = "person1, person2, person3, tag";
    q("q6-dir", "(person1:Person)-[:KNOWS]->(person2:Person)-[:KNOWS]->(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "person1.id <> person3.id", v3);
    q("q6-in", "(person1:Person)<-[:KNOWS]-(person2:Person)<-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "person1.id <> person3.id", v3);
    q("q6-mixed", "(person1:Person)-[:KNOWS]->(person2:Person)<-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "person1.id <> person3.id", v3);
    q("q9-dir", "(person1:Person)-[:KNOWS]->(person2:Person)-[:KNOWS]->(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "NOT (person1)-[:KNOWS]->(person3) AND person1.id <> person3.id", v3);
    q("q9-dir-antirev", "(person1:Person)-[:KNOWS]->(person2:Person)-[:KNOWS]->(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "NOT (person3)-[:KNOWS]->(person1) AND person1.id <> person3.id", v3);
    q("q9-dir-antiundirected", "(person1:Person)-[:KNOWS]->(person2:Person)-[:KNOWS]->(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "NOT (person1)-[:KNOWS]-(person3) AND person1.id <> person3.id", v3);
    q("q9-undirected-antidir", "(person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "NOT (person1)-[:KNOWS]->(person3) AND person1.id <> person3.id", v3);
    q("q9-undirected-antirev", "(person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "NOT (person3)-[:KNOWS]->(person1) AND person1.id <> person3.id", v3);
    q("q9-in", "(person1:Person)<-[:KNOWS]-(person2:Person)<-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "NOT (person1)<-[:KNOWS]-(person3) AND person1.id <> person3.id", v3);
    q("q9-mixed", "(person1:Person)-[:KNOWS]->(person2:Person)<-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "NOT (person1)-[:KNOWS]-(person3) AND person1.id <> person3.id", v3);
    q("q9-vertex-inequality", "(person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "NOT (person1)-[:KNOWS]-(person3) AND person1 <> person3", v3);
    q("q9-no-inequality", "(person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "NOT (person1)-[:KNOWS]-(person3)", v3);
    q("q9-middle-unlabelled", "(person1:Person)-[:KNOWS]-(person2)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)", "NOT (person1)-[:KNOWS]-(person3) AND person1.id <> person3.id", v3);
    q("q9-two-hops", "(person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)", "NOT (person1)-[:KNOWS]-(person3) AND person1.id <> person3.id", "person1, person2, person3");
    q("q9-four-hops", "(person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag)-[:HAS_TYPE]->(class:TagClass)", "NOT (person1)-[:KNOWS]-(person3) AND person1.id <> person3.id",
        "person1, person2, person3, tag, class");
    q("q9-other-types", "(person:Person)-[:KNOWS]-(friend:Person)-[:LIKES]->(message:Message)-[:HAS_TAG]->(tag:Tag)", "NOT (person)-[:LIKES]->(message)", "person, friend, message, tag");
    q("q9-other-types-undirected-anti", "(person:Person)-[:KNOWS]-(friend:Person)-[:LIKES]->(message:Message)-[:HAS_TAG]->(tag:Tag)", "NOT (person)-[:LIKES]-(message)", "person, friend, message, tag");
    q("q9-other-types-created", "(person:Person)-[:KNOWS]-(friend:Person)-[:LIKES]->(message:Message)-[:HAS_TAG]->(tag:Tag)", "NOT (message)-[:HAS_CREATOR]->(person)", "person, friend, message, tag");
    q("q9-tail-label-post", "(person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:LIKES]->(post:Post)", "NOT (person1)-[:KNOWS]-(person3) AND person1.id <> person3.id", "person1, person2, person3, post");
    q("q9-tail-label-comment", "(person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:LIKES]->(comment:Comment)", "NOT (person1)-[:KNOWS]-(person3) AND person1.id <> person3.id", "person1, person2, person3, comment");
    q("q6-tail-label-post", "(person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:LIKES]->(post:Post)", "person1.id <> person3.id", "person1, person2, person3, post");
    q("q9-supertype-end", "(person1:Person)-[:KNOWS]-(person2:Person)-[:LIKES]->(message:Message)-[:HAS_TAG]->(tag:Tag)", "NOT (person1)-[:LIKES]->(message) AND person1.id <> message.id", "person1, person2, message, tag");
    q("q8-undirected", "(tag1:Tag)-[:HAS_TAG]-(message:Message)-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]-(tag2:Tag)", "NOT (comment)-[:HAS_TAG]-(tag1) AND tag1.id <> tag2.id", "tag1, message, comment, tag2");
    q("q8-undirected-anti", "(tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(tag2:Tag)", "NOT (comment)-[:HAS_TAG]-(tag1) AND tag1.id <> tag2.id", "tag1, message, comment, tag2");
    q("q8-anti-reversed", "(tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(tag2:Tag)", "NOT (tag1)<-[:HAS_TAG]-(comment) AND tag1.id <> tag2.id", "tag1, message, comment, tag2");
    q("q5-undirected", "(tag1:Tag)-[:HAS_TAG]-(message:Message)-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]-(tag2:Tag)", "tag1.id <> tag2.id", "tag1, message, comment, tag2");
    q("q2-dir-knows", "(person1:Person)-[:KNOWS]->(person2:Person), (person1)<-[:HAS_CREATOR]-(comment:Comment)-[:REPLY_OF]->(post:Post)-[:HAS_CREATOR]->(person2)", null, "person1, person2, comment, post");
    q("q2-undirected", "(person1:Person)-[:KNOWS]-(person2:Person), (person1)-[:HAS_CREATOR]-(comment:Comment)-[:REPLY_OF]-(post:Post)-[:HAS_CREATOR]-(person2)", null, "person1, person2, comment, post");
    q("q4-undirected", "(:Tag)-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]-(creator:Person), (message)-[:LIKES]-(liker:Person), (message)-[:REPLY_OF]-(comment:Comment)", null, "message, creator, liker, comment");
    q("q3-directed-cycle", "(person1:Person)-[:KNOWS]->(person2:Person)-[:KNOWS]->(person3:Person)-[:KNOWS]->(person1)", null, "person1, person2, person3");
    q("triangle-undirected", "(person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:KNOWS]-(person1)", null, "person1, person2, person3");
    q("q1-undirected", "(a1:Country)-[:IS_PART_OF]-(a2:City)-[:IS_LOCATED_IN]-(a3:Person)-[:HAS_MEMBER]-(a4:Forum)-[:CONTAINER_OF]-(a5:Post)-[:REPLY_OF]-(a6:Comment)-[:HAS_TAG]-(a7:Tag)-[:HAS_TYPE]-(a8:TagClass)", null,
        "a1, a2, a3, a4, a5, a6, a7, a8");
  }

  public static void main(final String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final int seeds = Integer.parseInt(args[1]), threads = Integer.parseInt(args[2]);
    final boolean pressure = Boolean.getBoolean("pressure");
    System.out.println("seeds " + seeds + ", threads " + threads + ", pressure " + pressure + ", simple graphs " + SIMPLE + ", queries " + QUERIES.size());
    // [situation][query] mismatches and exceptions over all seeds
    final String[] situations = { "no-view", "narrow-view", "wide-view", "wide-view-threads" };
    final int[][] mismatches = new int[4][QUERIES.size()];
    final int[][] exceptions = new int[4][QUERIES.size()];
    final int[] pushed = new int[QUERIES.size()];
    for (int seed = 1 + Integer.getInteger("seed0", 0); seed <= seeds + Integer.getInteger("seed0", 0); seed++) {
      final int sd = seed;
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/s" + seed);
      if (f.exists())
        f.open().drop();
      final Database db = f.create();
      build(db, seed);
      final String[] oracle = new String[QUERIES.size()];
      final String[][] answers = new String[4][QUERIES.size()];
      for (int i = 0; i < QUERIES.size(); i++) {
        oracle[i] = count(db, QUERIES.get(i).oracle);
        answers[0][i] = count(db, QUERIES.get(i).written);
      }
      createView(db, "narrow", "VERTEX TYPES (Person) EDGE TYPES (KNOWS) PROPERTIES (id) UPDATE MODE OFF");
      for (int i = 0; i < QUERIES.size(); i++)
        answers[1][i] = count(db, QUERIES.get(i).written);
      db.command("sql", "DROP GRAPH ANALYTICAL VIEW narrow");
      createView(db, "wide", "VERTEX TYPES (Country, City, Person, Forum, Post, Comment, Tag, TagClass" + (Boolean.getBoolean("withMessage") ? ", Message" : "") + ") EDGE TYPES (" + String.join(", ", EDGES) + ") PROPERTIES (id) UPDATE MODE OFF");
      for (int i = 0; i < QUERIES.size(); i++) {
        answers[2][i] = count(db, QUERIES.get(i).written);
        if (plan(db, QUERIES.get(i).written).contains("ANTI-JOIN") || plan(db, QUERIES.get(i).written).contains("Push-Down"))
          pushed[i]++;
      }
      // several threads, all queries, shuffled per thread, a few rounds; the answers of the thread that disagrees most are kept per query
      final String[] threaded = new String[QUERIES.size()];
      final AtomicBoolean stop = new AtomicBoolean();
      Thread pressureThread = null;
      if (pressure) {
        pressureThread = new Thread(() -> {
          final List<byte[]> window = new ArrayList<>();
          while (!stop.get()) {
            try {
              window.add(new byte[48 << 20]);
              if (window.size() > 6)
                window.remove(0);
            } catch (final OutOfMemoryError e) {
              window.clear();
            }
          }
        });
        pressureThread.setDaemon(true);
        pressureThread.start();
      }
      final ExecutorService pool = Executors.newFixedThreadPool(threads);
      final List<Future<List<String[]>>> futures = new ArrayList<>();
      for (int t = 0; t < threads; t++) {
        final int tt = t;
        futures.add(pool.submit(() -> {
          final List<String[]> out = new ArrayList<>();
          final Random r = new Random(sd * 31L + tt);
          for (int round = 0; round < 3; round++) {
            final List<Integer> order = new ArrayList<>();
            for (int i = 0; i < QUERIES.size(); i++)
              order.add(i);
            Collections.shuffle(order, r);
            for (final int i : order)
              out.add(new String[] { String.valueOf(i), count(db, QUERIES.get(i).written) });
          }
          return out;
        }));
      }
      for (final Future<List<String[]>> fu : futures)
        for (final String[] a : fu.get()) {
          final int i = Integer.parseInt(a[0]);
          if (!a[1].equals(oracle[i]) && (threaded[i] == null || threaded[i].equals(oracle[i])))
            threaded[i] = a[1];
          else if (threaded[i] == null)
            threaded[i] = a[1];
        }
      pool.shutdown();
      pool.awaitTermination(1, TimeUnit.MINUTES);
      stop.set(true);
      answers[3] = threaded;
      for (int i = 0; i < QUERIES.size(); i++) {
        for (int s = 0; s < 4; s++)
          if (answers[s][i].startsWith("EXC ")) {
            if (!oracle[i].startsWith("EXC "))
              exceptions[s][i]++;
          } else if (!answers[s][i].equals(oracle[i])) {
            mismatches[s][i]++;
            if (seed <= 3 || mismatches[s][i] <= 2)
              System.out.println("MISMATCH seed=" + seed + " " + situations[s] + " " + QUERIES.get(i).label + " | written " + answers[s][i] + " | oracle " + oracle[i]);
          }
        System.out.println("ANS seed=" + seed + " " + QUERIES.get(i).label + " | oracle " + oracle[i] + " | no-view " + answers[0][i] + " | narrow " + answers[1][i] + " | wide " + answers[2][i] + " | threads "
            + answers[3][i]);
      }
      db.close();
    }
    int total = 0;
    for (int s = 0; s < 4; s++)
      for (int i = 0; i < QUERIES.size(); i++)
        if (mismatches[s][i] > 0 || exceptions[s][i] > 0) {
          total += mismatches[s][i] + exceptions[s][i];
          System.out.println("SUMMARY " + situations[s] + " " + QUERIES.get(i).label + " | mismatches " + mismatches[s][i] + " of " + seeds + " | exceptions " + exceptions[s][i]);
        }
    final StringBuilder sb = new StringBuilder();
    for (int i = 0; i < QUERIES.size(); i++)
      sb.append(QUERIES.get(i).label).append('=').append(pushed[i]).append(' ');
    System.out.println("PUSHDOWN seeds with a count push-down in the plan (wide view): " + sb.toString().trim());
    System.out.println("TOTAL mismatches and exceptions " + total + " over " + seeds + " seeds x " + QUERIES.size() + " queries x 4 situations");
  }

  static void createView(final Database db, final String name, final String body) throws Exception {
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW " + name + " " + body);
    final long deadline = System.currentTimeMillis() + 120_000;
    while (System.currentTimeMillis() < deadline) {
      try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = ?", name)) {
        if (rs.hasNext()) {
          final Object status = rs.next().getProperty("status");
          if ("READY".equals(status))
            return;
          if ("FAILED".equals(status) || "ERROR".equals(status))
            throw new IllegalStateException("view " + name + " " + status);
        }
      }
      Thread.sleep(20);
    }
    throw new IllegalStateException("view " + name + " not ready");
  }

  static String count(final Database db, final String q) {
    try (ResultSet rs = db.query("opencypher", q)) {
      return String.valueOf(((Number) rs.next().getProperty("n")).longValue());
    } catch (final Exception e) {
      return "EXC " + e.getClass().getSimpleName();
    }
  }

  static String plan(final Database db, final String q) {
    try (ResultSet rs = db.query("opencypher", "EXPLAIN " + q)) {
      return rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("");
    } catch (final Exception e) {
      return "";
    }
  }

  static void build(final Database db, final int seed) {
    final Random r = new Random(seed * 7919L + 13);
    SEEN.clear();
    final boolean selfLoops = seed % 2 == 1;
    for (final String t : new String[] { "Country", "City", "Person", "Forum", "Tag", "TagClass", "Message" }) {
      db.command("sql", "CREATE VERTEX TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".id LONG");
    }
    db.command("sql", "CREATE VERTEX TYPE Post EXTENDS Message");
    db.command("sql", "CREATE VERTEX TYPE Comment EXTENDS Message");
    for (final String t : new String[] { "Country", "City", "Person", "Forum", "Tag", "TagClass", "Post", "Comment" })
      db.command("sql", "CREATE INDEX ON " + t + " (id) UNIQUE");
    for (final String e : EDGES)
      db.command("sql", "CREATE EDGE TYPE " + e);
    final int countries = 3, cities = 8, persons = 50 + r.nextInt(20), forums = 6, posts = 25, comments = 60, tags = 12, classes = 3;
    final RID[] country = new RID[countries], city = new RID[cities], person = new RID[persons], forum = new RID[forums], post = new RID[posts], comment = new RID[comments], tag = new RID[tags],
        tagClass = new RID[classes];
    db.transaction(() -> {
      for (int i = 0; i < countries; i++)
        country[i] = db.newVertex("Country").set("id", i).save().getIdentity();
      for (int i = 0; i < cities; i++)
        city[i] = db.newVertex("City").set("id", i).save().getIdentity();
      for (int i = 0; i < persons; i++)
        person[i] = db.newVertex("Person").set("id", i).save().getIdentity();
      for (int i = 0; i < forums; i++)
        forum[i] = db.newVertex("Forum").set("id", i).save().getIdentity();
      for (int i = 0; i < posts; i++)
        post[i] = db.newVertex("Post").set("id", 1000 + i).save().getIdentity();
      for (int i = 0; i < comments; i++)
        comment[i] = db.newVertex("Comment").set("id", 2000 + i).save().getIdentity();
      for (int i = 0; i < tags; i++)
        tag[i] = db.newVertex("Tag").set("id", i).save().getIdentity();
      for (int i = 0; i < classes; i++)
        tagClass[i] = db.newVertex("TagClass").set("id", i).save().getIdentity();
    });
    db.transaction(() -> {
      for (int i = 0; i < cities; i++)
        edge(city[i], "IS_PART_OF", country[r.nextInt(countries)]);
      for (int i = 0; i < persons; i++)
        edge(person[i], "IS_LOCATED_IN", city[r.nextInt(cities)]);
      for (int f = 0; f < forums; f++)
        for (int k = 0; k < 12; k++)
          edge(forum[f], "HAS_MEMBER", person[r.nextInt(persons)]);
      for (int i = 0; i < posts; i++)
        edge(forum[r.nextInt(forums)], "CONTAINER_OF", post[i]);
      for (int i = 0; i < comments; i++) {
        if (r.nextInt(10) < 6 || i == 0)
          edge(comment[i], "REPLY_OF", post[r.nextInt(posts)]);
        else
          edge(comment[i], "REPLY_OF", comment[r.nextInt(i)]);
      }
      for (int i = 0; i < posts + comments; i++) {
        final RID m = i < posts ? post[i] : comment[i - posts];
        final int nt = r.nextInt(4);
        for (int k = 0; k < nt; k++)
          edge(m, "HAS_TAG", tag[r.nextInt(tags)]);
        edge(m, "HAS_CREATOR", person[r.nextInt(persons)]);
      }
      for (int k = 0; k < 150; k++)
        edge(person[r.nextInt(persons)], "LIKES", r.nextBoolean() ? post[r.nextInt(posts)] : comment[r.nextInt(comments)]);
      for (int i = 0; i < persons; i++) {
        final int ni = r.nextInt(5);
        for (int k = 0; k < ni; k++)
          edge(person[i], "HAS_INTEREST", tag[r.nextInt(tags)]);
      }
      for (int i = 0; i < tags; i++)
        edge(tag[i], "HAS_TYPE", tagClass[r.nextInt(classes)]);
      // KNOWS: random pairs, reciprocal and parallel edges, a hub, self loops on odd seeds
      for (int k = 0; k < persons * 3; k++) {
        final int a = r.nextInt(persons), b = r.nextInt(persons);
        if (a == b && !(selfLoops && r.nextInt(10) == 0))
          continue;
        edge(person[a], "KNOWS", person[b]);
        if (r.nextInt(4) == 0)
          edge(person[b], "KNOWS", person[a]);
        if (r.nextInt(10) == 0)
          edge(person[a], "KNOWS", person[b]);
      }
      for (int k = 1; k <= Math.min(25, persons - 1); k++)
        if (r.nextBoolean())
          edge(person[0], "KNOWS", person[k]);
        else
          edge(person[k], "KNOWS", person[0]);
    });
  }

  /** with -Dsimple=true no edge is stored twice, no self loop, and a KNOWS pair is stored in one direction only: a simple graph, where the Cypher multigraph questions do not arise */
  static final boolean SIMPLE = Boolean.getBoolean("simple");
  static final java.util.HashSet<String> SEEN = new java.util.HashSet<>();

  static void edge(final RID from, final String type, final RID to) {
    if (SIMPLE) {
      final String k = from + "|" + type + "|" + to, rk = to + "|" + type + "|" + from;
      if (from.equals(to) || SEEN.contains(k) || (type.equals("KNOWS") && SEEN.contains(rk)))
        return;
      SEEN.add(k);
    }
    from.asVertex().newEdge(type, to).save();
  }
}
