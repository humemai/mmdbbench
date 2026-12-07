import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;

/**
 * LsqbScale: the nine LSQB texts of the graph lane (graph_common.LSQB_QUERIES, verbatim) on LDBC-shaped random graphs of 1,500 to 6,000 persons (the earlier LSQB differentials used 50 to 70), with an independent Java
 * oracle written from the query semantics (typed edge lists, per-vertex multiplicities, Cypher relationship uniqueness inside a MATCH clause, node inequality on nodes). Shapes:
 *   skew    Pareto KNOWS degrees, a few heavy messages (many tags, likes, replies), tags and persons with many interests
 *   dupes   parallel edges of every type, reciprocal and self-loop KNOWS, a comment that replies to itself, persons with 0 or 2 cities, a city in 0 or 2 countries
 *   sparse  mostly isolated vertices, a handful of edges, two edge types without any edge
 *   empty   no vertex at all (the nine over empty types)
 * Arms: no view; the lane's view (all eight vertex types, all eleven edge types, UPDATE MODE OFF); after close and reopen.
 *
 *   java LsqbScale <empty directory> <shape|all> <persons> <seed>
 * Output: MISMATCH lines, ANS lines (the answers, to see a degenerate one), TOTAL line.
 * REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed.
 */
public class LsqbScale {
  static final String[] Q = {
      "MATCH (:Country)<-[:IS_PART_OF]-(:City)<-[:IS_LOCATED_IN]-(:Person)<-[:HAS_MEMBER]-(:Forum)-[:CONTAINER_OF]->(:Post)<-[:REPLY_OF]-(:Comment)-[:HAS_TAG]->(:Tag)-[:HAS_TYPE]->(:TagClass) RETURN count(*) AS n",
      "MATCH (person1:Person)-[:KNOWS]-(person2:Person), (person1)<-[:HAS_CREATOR]-(comment:Comment)-[:REPLY_OF]->(post:Post)-[:HAS_CREATOR]->(person2) RETURN count(*) AS n",
      "MATCH (country:Country) MATCH (person1:Person)-[:IS_LOCATED_IN]->(city1:City)-[:IS_PART_OF]->(country) MATCH (person2:Person)-[:IS_LOCATED_IN]->(city2:City)-[:IS_PART_OF]->(country) "
          + "MATCH (person3:Person)-[:IS_LOCATED_IN]->(city3:City)-[:IS_PART_OF]->(country) MATCH (person1)-[:KNOWS]-(person2)-[:KNOWS]-(person3)-[:KNOWS]-(person1) RETURN count(*) AS n",
      "MATCH (:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person), (message)<-[:LIKES]-(liker:Person), (message)<-[:REPLY_OF]-(comment:Comment) RETURN count(*) AS n",
      "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(tag2:Tag) WHERE tag1 <> tag2 RETURN count(*) AS n",
      "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag) WHERE person1 <> person3 RETURN count(*) AS n",
      "MATCH (:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person) OPTIONAL MATCH (message)<-[:LIKES]-(liker:Person) OPTIONAL MATCH (message)<-[:REPLY_OF]-(comment:Comment) RETURN count(*) AS n",
      "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(tag2:Tag) WHERE NOT (comment)-[:HAS_TAG]->(tag1) AND tag1 <> tag2 RETURN count(*) AS n",
      "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag) WHERE NOT (person1)-[:KNOWS]-(person3) AND person1 <> person3 RETURN count(*) AS n" };

  static final String[] VT = { "Country", "City", "Person", "Forum", "Post", "Comment", "Tag", "TagClass" };
  static final String[] ET = { "IS_PART_OF", "IS_LOCATED_IN", "HAS_MEMBER", "CONTAINER_OF", "REPLY_OF", "HAS_TAG", "HAS_TYPE", "KNOWS", "HAS_CREATOR", "LIKES", "HAS_INTEREST" };

  // vertices are numbered 0..N-1 across types; ranges per type
  int[] cnt = new int[VT.length];
  int[] base = new int[VT.length];
  int total;
  final Map<String, List<int[]>> E = new HashMap<>();   // edge type -> {src, dst}

  int idx(final String t, final int i) {
    for (int k = 0; k < VT.length; k++)
      if (VT[k].equals(t))
        return base[k] + i;
    throw new IllegalArgumentException(t);
  }

  void sizes(final int country, final int city, final int person, final int forum, final int post, final int comment, final int tag, final int cls) {
    cnt = new int[] { country, city, person, forum, post, comment, tag, cls };
    int b = 0;
    for (int k = 0; k < VT.length; k++) {
      base[k] = b;
      b += cnt[k];
    }
    total = b;
    for (final String e : ET)
      E.put(e, new ArrayList<>());
  }

  String typeOf(final int v) {
    for (int k = VT.length - 1; k >= 0; k--)
      if (v >= base[k])
        return VT[k];
    return null;
  }

  void add(final String et, final int a, final int b) {
    E.get(et).add(new int[] { a, b });
  }

  int pick(final Random r, final String t) {
    final int k = java.util.Arrays.asList(VT).indexOf(t);
    return cnt[k] == 0 ? -1 : base[k] + r.nextInt(cnt[k]);
  }

  int pickSkew(final Random r, final String t) {
    final int k = java.util.Arrays.asList(VT).indexOf(t);
    if (cnt[k] == 0)
      return -1;
    final double u = r.nextDouble();
    return base[k] + (int) Math.min(cnt[k] - 1, Math.floor(cnt[k] * Math.pow(u, 3)));   // heavy at low indexes
  }

  void gen(final String shape, final int persons, final long seed) {
    final Random r = new Random(seed * 7919L + shape.hashCode());
    switch (shape) {
    case "empty" -> sizes(0, 0, 0, 0, 0, 0, 0, 0);
    case "sparse" -> {
      sizes(5, 20, persons, 30, persons, persons, 40, 6);
      for (int i = 0; i < 120; i++) {
        add("IS_PART_OF", pick(r, "City"), pick(r, "Country"));
        add("KNOWS", pick(r, "Person"), pick(r, "Person"));
        add("IS_LOCATED_IN", pick(r, "Person"), pick(r, "City"));
        add("HAS_TAG", pick(r, "Comment"), pick(r, "Tag"));
        add("HAS_TAG", pick(r, "Post"), pick(r, "Tag"));
        add("REPLY_OF", pick(r, "Comment"), r.nextBoolean() ? pick(r, "Post") : pick(r, "Comment"));
        add("HAS_CREATOR", pick(r, "Post"), pick(r, "Person"));
        add("HAS_CREATOR", pick(r, "Comment"), pick(r, "Person"));
        add("HAS_TYPE", pick(r, "Tag"), pick(r, "TagClass"));
        add("HAS_MEMBER", pick(r, "Forum"), pick(r, "Person"));
        add("CONTAINER_OF", pick(r, "Forum"), pick(r, "Post"));
      }
      // LIKES and HAS_INTEREST stay empty
    }
    case "skew", "uniform" -> {
      sizes(8, 60, persons, Math.max(5, persons / 10), persons * 2 / 3, persons * 2, 200, 20);
      final boolean skew = shape.equals("skew");
      for (int c = 0; c < cnt[1]; c++)
        add("IS_PART_OF", base[1] + c, pick(r, "Country"));
      for (int p = 0; p < persons; p++)
        add("IS_LOCATED_IN", base[2] + p, skew ? pickSkew(r, "City") : pick(r, "City"));
      for (int t = 0; t < cnt[6]; t++)
        add("HAS_TYPE", base[6] + t, pick(r, "TagClass"));
      for (int f = 0; f < cnt[3]; f++)
        for (int k = 0; k < 12; k++)
          add("HAS_MEMBER", base[3] + f, skew ? pickSkew(r, "Person") : pick(r, "Person"));
      for (int p = 0; p < cnt[4]; p++)
        add("CONTAINER_OF", pick(r, "Forum"), base[4] + p);
      for (int p = 0; p < persons; p++) {
        final int od = skew ? Math.min(250, Math.max(1, (int) Math.pow(1 - r.nextDouble(), -1 / 1.2))) : 1 + r.nextInt(8);
        final Set<Integer> seen = new HashSet<>();
        for (int k = 0; k < od + (skew ? 2 : 0); k++) {
          final int d = skew && k % 3 == 0 ? pickSkew(r, "Person") : pick(r, "Person");
          if (d != base[2] + p && seen.add(d))
            add("KNOWS", base[2] + p, d);
        }
        for (int k = 0; k < 3; k++)
          add("HAS_INTEREST", base[2] + p, skew ? pickSkew(r, "Tag") : pick(r, "Tag"));
      }
      for (int m = 0; m < cnt[4] + cnt[5]; m++) {
        final int msg = m < cnt[4] ? base[4] + m : base[5] + (m - cnt[4]);
        final int nt = skew && m % 40 == 0 ? 25 : 1 + r.nextInt(3);
        for (int k = 0; k < nt; k++)
          add("HAS_TAG", msg, skew ? pickSkew(r, "Tag") : pick(r, "Tag"));
        add("HAS_CREATOR", msg, skew ? pickSkew(r, "Person") : pick(r, "Person"));
        final int nl = skew && m % 40 == 0 ? 60 : r.nextInt(3);
        for (int k = 0; k < nl; k++)
          add("LIKES", pick(r, "Person"), msg);
      }
      for (int c = 0; c < cnt[5]; c++) {
        final int tgt = r.nextInt(3) == 0 ? base[5] + r.nextInt(cnt[5]) : (skew ? pickSkew(r, "Post") : pick(r, "Post"));
        if (tgt != base[5] + c)
          add("REPLY_OF", base[5] + c, tgt);
      }
    }
    case "dupes" -> {
      sizes(4, 12, persons, 10, persons / 2, persons, 30, 5);
      for (int c = 0; c < cnt[1]; c++) {
        add("IS_PART_OF", base[1] + c, pick(r, "Country"));
        if (c % 4 == 0)
          add("IS_PART_OF", base[1] + c, pick(r, "Country"));   // a city in two countries (or the same one twice)
        if (c % 5 == 1)
          continue;
      }
      for (int p = 0; p < persons; p++) {
        if (p % 7 != 0)
          add("IS_LOCATED_IN", base[2] + p, pick(r, "City"));
        if (p % 9 == 0)
          add("IS_LOCATED_IN", base[2] + p, pick(r, "City"));
        add("HAS_INTEREST", base[2] + p, pick(r, "Tag"));
        add("HAS_INTEREST", base[2] + p, pick(r, "Tag"));
      }
      for (int t = 0; t < cnt[6]; t++)
        add("HAS_TYPE", base[6] + t, pick(r, "TagClass"));
      for (int f = 0; f < cnt[3]; f++)
        for (int k = 0; k < 25; k++)
          add("HAS_MEMBER", base[3] + f, pick(r, "Person"));
      for (int p = 0; p < cnt[4]; p++) {
        add("CONTAINER_OF", pick(r, "Forum"), base[4] + p);
        if (p % 5 == 0)
          add("CONTAINER_OF", pick(r, "Forum"), base[4] + p);
      }
      for (int k = 0; k < persons * 4; k++) {
        final int a = pick(r, "Person"), b = r.nextInt(8) == 0 ? a : pick(r, "Person");
        add("KNOWS", a, b);
        add("KNOWS", a, b);
        if (r.nextBoolean())
          add("KNOWS", b, a);
      }
      for (int m = 0; m < cnt[4] + cnt[5]; m++) {
        final int msg = m < cnt[4] ? base[4] + m : base[5] + (m - cnt[4]);
        final int tg = pick(r, "Tag");
        add("HAS_TAG", msg, tg);
        if (r.nextBoolean())
          add("HAS_TAG", msg, tg);
        if (r.nextBoolean())
          add("HAS_TAG", msg, pick(r, "Tag"));
        final int cr = pick(r, "Person");
        add("HAS_CREATOR", msg, cr);
        if (m % 6 == 0)
          add("HAS_CREATOR", msg, cr);
        for (int k = r.nextInt(4); k > 0; k--) {
          final int lk = pick(r, "Person");
          add("LIKES", lk, msg);
          if (k == 2)
            add("LIKES", lk, msg);
        }
      }
      for (int c = 0; c < cnt[5]; c++) {
        final int tgt = r.nextInt(3) == 0 ? base[5] + r.nextInt(cnt[5]) : pick(r, "Post");
        add("REPLY_OF", base[5] + c, tgt);   // may be the comment itself
        if (c % 4 == 0)
          add("REPLY_OF", base[5] + c, tgt);
      }
    }
    default -> throw new IllegalArgumentException(shape);
    }
  }

  // ------------------------------------------------------------ oracle (query semantics, per vertex multiplicities)
  long[] outCount(final String et) {   // number of edges leaving each vertex
    final long[] c = new long[total];
    for (final int[] e : E.get(et))
      c[e[0]]++;
    return c;
  }

  long[] inCount(final String et) {
    final long[] c = new long[total];
    for (final int[] e : E.get(et))
      c[e[1]]++;
    return c;
  }

  boolean is(final int v, final String t) {
    return typeOf(v).equals(t);
  }

  long q1() {
    final long[] tagC = outCount("HAS_TYPE");    // Tag -> TagClass
    final long[] comC = new long[total];
    for (final int[] e : E.get("HAS_TAG"))
      if (is(e[0], "Comment"))
        comC[e[0]] += tagC[e[1]];
    final long[] postC = new long[total];
    for (final int[] e : E.get("REPLY_OF"))
      if (is(e[0], "Comment") && is(e[1], "Post"))
        postC[e[1]] += comC[e[0]];
    final long[] forumC = new long[total];
    for (final int[] e : E.get("CONTAINER_OF"))
      forumC[e[0]] += postC[e[1]];
    final long[] perC = new long[total];
    for (final int[] e : E.get("HAS_MEMBER"))
      perC[e[1]] += forumC[e[0]];
    final long[] cityC = new long[total];
    for (final int[] e : E.get("IS_LOCATED_IN"))
      cityC[e[1]] += perC[e[0]];
    long t = 0;
    for (final int[] e : E.get("IS_PART_OF"))
      t += cityC[e[0]];
    return t;
  }

  /** per vertex: incident KNOWS entries {edge index, other end}, a self loop once */
  List<List<int[]>> knowsInc() {
    final List<List<int[]>> inc = new ArrayList<>();
    for (int i = 0; i < total; i++)
      inc.add(new ArrayList<>());
    final List<int[]> ks = E.get("KNOWS");
    for (int i = 0; i < ks.size(); i++) {
      final int[] e = ks.get(i);
      if (e[0] == e[1])
        inc.get(e[0]).add(new int[] { i, e[0] });
      else {
        inc.get(e[0]).add(new int[] { i, e[1] });
        inc.get(e[1]).add(new int[] { i, e[0] });
      }
    }
    return inc;
  }

  long q2() {
    // W[p1][p2] = sum over comments c, replies c->post: creator(c,p1) * creator(post,p2)
    final Map<Integer, List<Integer>> creators = new HashMap<>();
    for (final int[] e : E.get("HAS_CREATOR"))
      creators.computeIfAbsent(e[0], k -> new ArrayList<>()).add(e[1]);
    final Map<Long, Long> w = new HashMap<>();
    for (final int[] e : E.get("REPLY_OF")) {
      if (!is(e[0], "Comment") || !is(e[1], "Post"))
        continue;
      for (final int p1 : creators.getOrDefault(e[0], List.of()))
        for (final int p2 : creators.getOrDefault(e[1], List.of()))
          w.merge(((long) p1 << 32) | p2, 1L, Long::sum);
    }
    long t = 0;
    for (final int[] e : E.get("KNOWS")) {
      t += w.getOrDefault(((long) e[0] << 32) | e[1], 0L);
      if (e[0] != e[1])
        t += w.getOrDefault(((long) e[1] << 32) | e[0], 0L);
    }
    return t;
  }

  long q3() {
    // country multiplicity per person: (IS_LOCATED_IN, IS_PART_OF) pairs
    final Map<Integer, List<Integer>> cityCountries = new HashMap<>();
    for (final int[] e : E.get("IS_PART_OF"))
      cityCountries.computeIfAbsent(e[0], k -> new ArrayList<>()).add(e[1]);
    final Map<Integer, Map<Integer, Long>> pc = new HashMap<>();   // person -> country -> multiplicity
    for (final int[] e : E.get("IS_LOCATED_IN"))
      for (final int c : cityCountries.getOrDefault(e[1], List.of()))
        pc.computeIfAbsent(e[0], k -> new HashMap<>()).merge(c, 1L, Long::sum);
    final List<List<int[]>> inc = knowsInc();
    long t = 0;
    for (int p1 = 0; p1 < total; p1++) {
      final Map<Integer, Long> m1 = pc.get(p1);
      if (m1 == null || !is(p1, "Person"))
        continue;
      for (final int[] a : inc.get(p1))
        for (final int[] b : inc.get(a[1])) {
          if (b[0] == a[0])
            continue;
          for (final int[] c : inc.get(b[1])) {
            if (c[0] == a[0] || c[0] == b[0] || c[1] != p1)
              continue;
            final Map<Integer, Long> m2 = pc.get(a[1]), m3 = pc.get(b[1]);
            if (m2 == null || m3 == null)
              continue;
            for (final Map.Entry<Integer, Long> e : m1.entrySet())
              t += e.getValue() * m2.getOrDefault(e.getKey(), 0L) * m3.getOrDefault(e.getKey(), 0L);
          }
        }
    }
    return t;
  }

  long q4() {
    final long[] tag = outCount("HAS_TAG"), cre = outCount("HAS_CREATOR"), likes = inCount("LIKES"), rep = new long[total];
    for (final int[] e : E.get("REPLY_OF"))
      if (is(e[0], "Comment"))
        rep[e[1]]++;
    long t = 0;
    for (int m = 0; m < total; m++)
      if (is(m, "Post") || is(m, "Comment"))
        t += tag[m] * cre[m] * likes[m] * rep[m];
    return t;
  }

  Map<Integer, Map<Integer, Long>> tagsOf() {
    final Map<Integer, Map<Integer, Long>> m = new HashMap<>();
    for (final int[] e : E.get("HAS_TAG"))
      m.computeIfAbsent(e[0], k -> new HashMap<>()).merge(e[1], 1L, Long::sum);
    return m;
  }

  long q5() {
    final Map<Integer, Map<Integer, Long>> tg = tagsOf();
    long t = 0;
    for (final int[] e : E.get("REPLY_OF")) {
      if (!is(e[0], "Comment"))
        continue;
      final Map<Integer, Long> mt = tg.getOrDefault(e[1], Map.of()), ct = tg.getOrDefault(e[0], Map.of());
      long all = 0, same = 0, ca = 0;
      for (final long v : mt.values())
        all += v;
      for (final long v : ct.values())
        ca += v;
      for (final Map.Entry<Integer, Long> x : mt.entrySet())
        same += x.getValue() * ct.getOrDefault(x.getKey(), 0L);
      t += all * ca - same;
    }
    return t;
  }

  long q8() {
    final Map<Integer, Map<Integer, Long>> tg = tagsOf();
    long t = 0;
    for (final int[] e : E.get("REPLY_OF")) {
      if (!is(e[0], "Comment"))
        continue;
      final Map<Integer, Long> mt = tg.getOrDefault(e[1], Map.of()), ct = tg.getOrDefault(e[0], Map.of());
      long ca = 0;
      for (final long v : ct.values())
        ca += v;
      for (final Map.Entry<Integer, Long> x : mt.entrySet())
        if (!ct.containsKey(x.getKey()))
          t += x.getValue() * ca;
    }
    return t;
  }

  long q6(final boolean anti) {
    final long[] interest = outCount("HAS_INTEREST");
    final List<List<int[]>> inc = knowsInc();
    final List<Set<Integer>> adj = new ArrayList<>();
    for (int i = 0; i < total; i++) {
      final Set<Integer> s = new HashSet<>();
      for (final int[] x : inc.get(i))
        s.add(x[1]);
      adj.add(s);
    }
    long t = 0;
    for (int p1 = 0; p1 < total; p1++) {
      if (!is(p1, "Person"))
        continue;
      for (final int[] a : inc.get(p1))
        for (final int[] b : inc.get(a[1])) {
          if (b[0] == a[0] || b[1] == p1)
            continue;
          if (anti && adj.get(p1).contains(b[1]))
            continue;
          t += interest[b[1]];
        }
    }
    return t;
  }

  long q7() {
    final long[] tag = outCount("HAS_TAG"), cre = outCount("HAS_CREATOR"), likes = inCount("LIKES"), rep = new long[total];
    for (final int[] e : E.get("REPLY_OF"))
      if (is(e[0], "Comment"))
        rep[e[1]]++;
    long t = 0;
    for (int m = 0; m < total; m++)
      if (is(m, "Post") || is(m, "Comment"))
        t += tag[m] * cre[m] * Math.max(1, likes[m]) * Math.max(1, rep[m]);
    return t;
  }

  long[] oracle() {
    if (total == 0)
      return new long[9];
    return new long[] { q1(), q2(), q3(), q4(), q5(), q6(false), q7(), q8(), q6(true) };
  }

  // ------------------------------------------------------------ engine
  Database load(final DatabaseFactory f) {
    final Database db = f.create();
    for (final String t : new String[] { "Country", "City", "Person", "Forum", "Tag", "TagClass", "Message" }) {
      db.command("sql", "CREATE VERTEX TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".id LONG");
    }
    db.command("sql", "CREATE VERTEX TYPE Post EXTENDS Message");
    db.command("sql", "CREATE VERTEX TYPE Comment EXTENDS Message");
    for (final String t : VT)
      db.command("sql", "CREATE INDEX ON " + t + " (id) UNIQUE");
    for (final String e : ET)
      db.command("sql", "CREATE EDGE TYPE " + e);
    final RID[] rid = new RID[total];
    db.transaction(() -> {
      for (int k = 0; k < VT.length; k++)
        for (int i = 0; i < cnt[k]; i++)
          rid[base[k] + i] = db.newVertex(VT[k]).set("id", (long) (k * 1_000_000 + i)).save().getIdentity();
    });
    if (Boolean.getBoolean("batch")) {      // the lane's load path: GraphBatch with WAL, edges buffered
      try (com.arcadedb.graph.GraphBatch gb = db.batch().withWAL(true).build()) {
        for (final String et : ET)
          for (final int[] e : E.get(et))
            gb.newEdge(rid[e[0]], et, rid[e[1]]);
      }
      return db;
    }
    for (final String et : ET) {
      final List<int[]> es = E.get(et);
      for (int s = 0; s < es.size(); s += 3000) {
        final int from = s, to = Math.min(es.size(), s + 3000);
        db.transaction(() -> {
          for (int i = from; i < to; i++)
            rid[es.get(i)[0]].asVertex().newEdge(et, rid[es.get(i)[1]]).save();
        });
      }
    }
    return db;
  }

  static long count(final Database db, final String q) {
    try (ResultSet rs = db.query("opencypher", q)) {
      return rs.hasNext() ? ((Number) rs.next().getProperty("n")).longValue() : -1;
    } catch (final Exception e) {
      return Long.MIN_VALUE;
    }
  }

  static int checks, mism;
  static final Map<String, String> ANS = new TreeMap<>();

  void ask(final Database db, final String shape, final String arm, final long[] want) {
    for (int i = 0; i < 9; i++) {
      final long got = count(db, Q[i]);
      checks++;
      if (got != want[i]) {
        mism++;
        System.out.println("MISMATCH " + shape + " [" + arm + "] q" + (i + 1) + " | engine " + (got == Long.MIN_VALUE ? "EXCEPTION" : got) + " | oracle " + want[i]);
      }
      if (arm.equals("no-view"))
        ANS.put(shape + " q" + (i + 1), String.valueOf(want[i]));
    }
  }

  public static void main(final String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final int persons = Integer.parseInt(args[2]);
    final long seed = Long.parseLong(args[3]);
    final String[] shapes = args[1].equals("all") ? new String[] { "uniform", "skew", "dupes", "sparse", "empty" } : args[1].split(",");
    for (final String sh : shapes) {
      final LsqbScale g = new LsqbScale();
      g.gen(sh, persons, seed);
      int ne = 0;
      for (final List<int[]> l : g.E.values())
        ne += l.size();
      System.out.println("SHAPE " + sh + " vertices " + g.total + " edges " + ne);
      final long[] want = g.oracle();
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/" + sh);
      if (f.exists())
        f.open().drop();
      Database db = g.load(f);
      g.ask(db, sh, "no-view", want);
      final StringBuilder vt = new StringBuilder(), et = new StringBuilder();
      for (final String v : VT)
        vt.append(vt.length() > 0 ? ", " : "").append(v);
      for (final String e : ET)
        et.append(et.length() > 0 ? ", " : "").append(e);
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (" + vt + ") EDGE TYPES (" + et + ") PROPERTIES (id) UPDATE MODE OFF");
      for (int i = 0; i < 6000; i++) {
        try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = ?", "gav")) {
          if (rs.hasNext() && "READY".equals(rs.next().getProperty("status")))
            break;
        }
        Thread.sleep(20);
      }
      g.ask(db, sh, "view", want);
      db.close();
      db = f.open();
      g.ask(db, sh, "reopen", want);
      db.close();
      f.open().drop();
    }
    for (final Map.Entry<String, String> e : ANS.entrySet())
      System.out.println("ANS " + e.getKey() + " = " + e.getValue());
    System.out.println("TOTAL checks " + checks + " mismatches " + mism);
    System.exit(0);
  }
}
