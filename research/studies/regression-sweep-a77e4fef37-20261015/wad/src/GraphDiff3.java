// REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-graph-20261008 or validity-docs-ts-20261008)
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.function.Predicate;

/**
 * GraphDiff3: this week's graph fixes (light edges, count push-downs, triangle direction and labels, Graph Analytical Views) against random graphs, with a brute-force Java oracle.
 *
 * Schema: vertex types Person, Tag, Message (a type that may hold records itself), Post and Comment (both extend Message); edge types KNOWS, HAS_INTEREST, HAS_TAG, HAS_CREATOR, REPLY_OF, LIKES, SPARE.
 * Per seed each edge type is stored one of five ways: regular edges, a type declared LIGHTWEIGHT filled with newLightEdge, a type declared without LIGHTWEIGHT filled with newLightEdge,
 * regular edges through a GraphBatch, a LIGHTWEIGHT type through a GraphBatch with light edges. The data has self loops, parallel edges (not for light edges: a light edge has no identity), cycles,
 * reciprocal pairs, NULL properties, isolated vertices and records in the supertype itself. The database is closed and reopened before it is queried.
 * Each query is a Cypher text (or an SQL text) answered in five arms: no view; a view over every type that holds records and every edge type (the benchmark's own view; Message not listed);
 * the same plus Message; a narrow view (Person, KNOWS); and a view that lists Person, Tag, KNOWS, HAS_INTEREST only. The oracle is a plain Java pattern matcher with Cypher's relationship uniqueness
 * inside one MATCH clause. A mismatch against the oracle is reported; an exception is reported.
 *
 *   java GraphDiff3 <empty directory> <first seed> <last seed>
 *
 * Output: MISMATCH lines (seed, storage modes, arm, query label, engine answer, oracle answer), SUMMARY lines per arm and label, TOTAL line.
 */
public class GraphDiff3 {
  static final String[] ETYPES = { "KNOWS", "HAS_INTEREST", "HAS_TAG", "HAS_CREATOR", "REPLY_OF", "LIKES", "SPARE" };
  static final String[] MODES = { "regular", "declLight", "undeclLight", "batchRegular", "batchLight" };

  static final class V {
    int idx;
    String type;
    long id;
    Integer age;
    String city;
  }

  static final class E {
    String type;
    V src, dst;
  }

  static boolean loopTwice = false;
  static List<V> vs;
  static List<E> es;
  static final Map<String, Set<String>> SUPER = new LinkedHashMap<>();

  static boolean isA(final V v, final String label) {
    if (label == null)
      return true;
    if (v.type.equals(label))
      return true;
    return label.equals("Message") && (v.type.equals("Post") || v.type.equals("Comment"));
  }

  // ---- generic pattern matcher
  static final class Step {
    final String from, type, to;
    final char dir; // '>' out, '<' in, '-' either
    final int group;

    Step(final String from, final String type, final char dir, final String to, final int group) {
      this.from = from;
      this.type = type;
      this.dir = dir;
      this.to = to;
      this.group = group;
    }
  }

  static final class Pat {
    final List<String> vars = new ArrayList<>();
    final Map<String, String> labels = new LinkedHashMap<>();
    final List<Step> steps = new ArrayList<>();
    Predicate<Map<String, V>> where = b -> true;

    Pat node(final String var, final String label) {
      vars.add(var);
      labels.put(var, label);
      return this;
    }

    Pat step(final String from, final String type, final char dir, final String to, final int group) {
      steps.add(new Step(from, type, dir, to, group));
      return this;
    }

    Pat where(final Predicate<Map<String, V>> p) {
      where = p;
      return this;
    }
  }

  static long count(final Pat p) {
    final long[] n = { 0 };
    run(p, 0, new LinkedHashMap<>(), new HashSet<>(), n);
    return n[0];
  }

  static void run(final Pat p, final int si, final Map<String, V> b, final Set<Long> used, final long[] n) {
    // bind any variable that no step reaches before step si by enumeration when a step has neither end bound
    if (si == p.steps.size()) {
      for (final String v : p.vars)
        if (!b.containsKey(v)) { // isolated node in the pattern: enumerate
          for (final V c : vs)
            if (isA(c, p.labels.get(v))) {
              b.put(v, c);
              run(p, si, b, used, n);
              b.remove(v);
            }
          return;
        }
      if (p.where.test(b))
        n[0]++;
      return;
    }
    final Step s = p.steps.get(si);
    if (!b.containsKey(s.from) && !b.containsKey(s.to)) {
      for (final V c : vs)
        if (isA(c, p.labels.get(s.from))) {
          b.put(s.from, c);
          run(p, si, b, used, n);
          b.remove(s.from);
        }
      return;
    }
    for (int i = 0; i < es.size(); i++) {
      final E e = es.get(i);
      if (!e.type.equals(s.type))
        continue;
      final long key = ((long) s.group << 32) | i;
      if (used.contains(key))
        continue;
      for (int pass = 0; pass < 2; pass++) {
        // pass 0: e.src plays "from", e.dst plays "to" (direction '>' or '-'); pass 1: e.dst plays "from" (direction '<' or '-')
        if (pass == 0 && s.dir == '<')
          continue;
        if (pass == 1 && s.dir == '>')
          continue;
        if (pass == 1 && e.src == e.dst && s.dir == '-' && !loopTwice)
          continue; // a self loop matches an undirected step once
        final V f = pass == 0 ? e.src : e.dst, t = pass == 0 ? e.dst : e.src;
        if (!isA(f, p.labels.get(s.from)) || !isA(t, p.labels.get(s.to)))
          continue;
        final V bf = b.get(s.from), bt = b.get(s.to);
        if (bf != null && bf != f)
          continue;
        if (bt != null && bt != t)
          continue;
        if (s.from.equals(s.to) && f != t)
          continue;
        b.put(s.from, f);
        b.put(s.to, t);
        used.add(key);
        run(p, si + 1, b, used, n);
        used.remove(key);
        if (bf == null)
          b.remove(s.from);
        if (bt == null)
          b.remove(s.to);
      }
    }
  }

  static boolean hasEdge(final V a, final String type, final char dir, final V c) {
    for (final E e : es)
      if (e.type.equals(type)) {
        if ((dir != '<') && e.src == a && e.dst == c)
          return true;
        if ((dir != '>') && e.dst == a && e.src == c)
          return true;
      }
    return false;
  }

  // ---- queries: label, language, text, oracle
  static final class Q {
    final String label, lang, text;
    final java.util.function.Supplier<Long> oracle;

    Q(final String label, final String lang, final String text, final java.util.function.Supplier<Long> oracle) {
      this.label = label;
      this.lang = lang;
      this.text = text;
      this.oracle = oracle;
    }
  }

  static List<Q> queries() {
    final List<Q> q = new ArrayList<>();
    // one hop, every shape of count (this week: #9383 push-downs, #9389 light edges in undeclared types)
    for (final String t : new String[] { "KNOWS", "HAS_INTEREST", "HAS_TAG", "HAS_CREATOR", "REPLY_OF", "LIKES", "SPARE" }) {
      final String l = t.toLowerCase();
      q.add(new Q("hop1-all-" + l, "opencypher", "MATCH ()-[:" + t + "]->() RETURN count(*) AS n", () -> count(new Pat().node("a", null).node("b", null).step("a", t, '>', "b", 0))));
      q.add(new Q("hop1-r-" + l, "opencypher", "MATCH ()-[r:" + t + "]->() RETURN count(r) AS n", () -> count(new Pat().node("a", null).node("b", null).step("a", t, '>', "b", 0))));
      q.add(new Q("hop1-undir-" + l, "opencypher", "MATCH (a)-[:" + t + "]-(b) RETURN count(*) AS n", () -> count(new Pat().node("a", null).node("b", null).step("a", t, '-', "b", 0))));
      q.add(new Q("hop1-in-" + l, "opencypher", "MATCH (a)<-[:" + t + "]-(b) RETURN count(b) AS n", () -> count(new Pat().node("a", null).node("b", null).step("a", t, '<', "b", 0))));
      q.add(new Q("sql-out-" + l, "sql", "SELECT count(*) AS n FROM (SELECT expand(out('" + t + "')) FROM Node)", () -> count(new Pat().node("a", null).node("b", null).step("a", t, '>', "b", 0))));
      q.add(new Q("sql-in-" + l, "sql", "SELECT count(*) AS n FROM (SELECT expand(in('" + t + "')) FROM Node)", () -> count(new Pat().node("a", null).node("b", null).step("a", t, '<', "b", 0))));
    }
    q.add(new Q("hop1-typed-knows", "opencypher", "MATCH (a:Person)-[:KNOWS]->(b:Person) RETURN count(*) AS n", () -> count(new Pat().node("a", "Person").node("b", "Person").step("a", "KNOWS", '>', "b", 0))));
    q.add(new Q("hop1-typed-creator", "opencypher", "MATCH (m:Message)-[:HAS_CREATOR]->(p:Person) RETURN count(*) AS n", () -> count(new Pat().node("m", "Message").node("p", "Person").step("m", "HAS_CREATOR", '>', "p", 0))));
    q.add(new Q("hop1-typed-post-creator", "opencypher", "MATCH (m:Post)-[:HAS_CREATOR]->(p:Person) RETURN count(*) AS n", () -> count(new Pat().node("m", "Post").node("p", "Person").step("m", "HAS_CREATOR", '>', "p", 0))));
    q.add(new Q("hop1-typed-tag", "opencypher", "MATCH (m:Message)-[:HAS_TAG]->(t:Tag) RETURN count(*) AS n", () -> count(new Pat().node("m", "Message").node("t", "Tag").step("m", "HAS_TAG", '>', "t", 0))));
    q.add(new Q("hop1-typed-likes", "opencypher", "MATCH (p:Person)-[:LIKES]->(m:Message) RETURN count(*) AS n", () -> count(new Pat().node("p", "Person").node("m", "Message").step("p", "LIKES", '>', "m", 0))));
    q.add(new Q("hop1-wrong-label", "opencypher", "MATCH (a:Tag)-[:KNOWS]->(b:Person) RETURN count(*) AS n", () -> count(new Pat().node("a", "Tag").node("b", "Person").step("a", "KNOWS", '>', "b", 0))));
    q.add(new Q("hop1-self", "opencypher", "MATCH (a)-[:KNOWS]->(a) RETURN count(*) AS n", () -> count(new Pat().node("a", null).step("a", "KNOWS", '>', "a", 0))));
    q.add(new Q("hop1-sum-id", "opencypher", "MATCH (a:Person)-[:KNOWS]->(b:Person) RETURN count(DISTINCT b) AS n", () -> distinctDst("KNOWS", "Person", "Person")));
    // two hops
    q.add(new Q("hop2-knows-dir", "opencypher", "MATCH (a:Person)-[:KNOWS]->(b:Person)-[:KNOWS]->(c:Person) RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Person").step("a", "KNOWS", '>', "b", 0).step("b", "KNOWS", '>', "c", 0))));
    q.add(new Q("hop2-knows-undir", "opencypher", "MATCH (a:Person)-[:KNOWS]-(b:Person)-[:KNOWS]-(c:Person) RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Person").step("a", "KNOWS", '-', "b", 0).step("b", "KNOWS", '-', "c", 0))));
    q.add(new Q("hop2-creator-knows", "opencypher", "MATCH (m:Message)-[:HAS_CREATOR]->(p:Person)-[:KNOWS]-(f:Person) RETURN count(*) AS n",
        () -> count(new Pat().node("m", "Message").node("p", "Person").node("f", "Person").step("m", "HAS_CREATOR", '>', "p", 0).step("p", "KNOWS", '-', "f", 0))));
    q.add(new Q("hop2-reply-tag", "opencypher", "MATCH (c:Comment)-[:REPLY_OF]->(m:Message)-[:HAS_TAG]->(t:Tag) RETURN count(*) AS n",
        () -> count(new Pat().node("c", "Comment").node("m", "Message").node("t", "Tag").step("c", "REPLY_OF", '>', "m", 0).step("m", "HAS_TAG", '>', "t", 0))));
    q.add(new Q("hop2-mixed", "opencypher", "MATCH (a:Person)-[:KNOWS]->(b:Person)<-[:KNOWS]-(c:Person) RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Person").step("a", "KNOWS", '>', "b", 0).step("c", "KNOWS", '>', "b", 0))));
    q.add(new Q("sql-match-2hop", "sql", "MATCH {type: Person, as: a}-KNOWS->{type: Person, as: b}-KNOWS->{type: Person, as: c} RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Person").step("a", "KNOWS", '>', "b", 0).step("b", "KNOWS", '>', "c", 1))));
    q.add(new Q("sql-match-1hop", "sql", "MATCH {type: Person, as: a}-KNOWS->{type: Person, as: b} RETURN count(*) AS n", () -> count(new Pat().node("a", "Person").node("b", "Person").step("a", "KNOWS", '>', "b", 0))));
    // triangles: the lane's text, directed cycles, labels
    q.add(new Q("tri-lane", "opencypher", "MATCH (a:Person)-[:KNOWS]-(b:Person)-[:KNOWS]-(c:Person)-[:KNOWS]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Person").step("a", "KNOWS", '-', "b", 0).step("b", "KNOWS", '-', "c", 0).step("c", "KNOWS", '-', "a", 0)
            .where(m -> m.get("a").id < m.get("b").id && m.get("b").id < m.get("c").id))));
    q.add(new Q("tri-nolabels", "opencypher", "MATCH (a)-[:KNOWS]-(b)-[:KNOWS]-(c)-[:KNOWS]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n",
        () -> count(new Pat().node("a", null).node("b", null).node("c", null).step("a", "KNOWS", '-', "b", 0).step("b", "KNOWS", '-', "c", 0).step("c", "KNOWS", '-', "a", 0)
            .where(m -> m.get("a").id < m.get("b").id && m.get("b").id < m.get("c").id))));
    q.add(new Q("tri-unordered", "opencypher", "MATCH (a:Person)-[:KNOWS]-(b:Person)-[:KNOWS]-(c:Person)-[:KNOWS]-(a) RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Person").step("a", "KNOWS", '-', "b", 0).step("b", "KNOWS", '-', "c", 0).step("c", "KNOWS", '-', "a", 0))));
    q.add(new Q("tri-directed-cycle", "opencypher", "MATCH (a:Person)-[:KNOWS]->(b:Person)-[:KNOWS]->(c:Person)-[:KNOWS]->(a) RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Person").step("a", "KNOWS", '>', "b", 0).step("b", "KNOWS", '>', "c", 0).step("c", "KNOWS", '>', "a", 0))));
    q.add(new Q("tri-transitive", "opencypher", "MATCH (a:Person)-[:KNOWS]->(b:Person)-[:KNOWS]->(c:Person), (a)-[:KNOWS]->(c) RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Person").step("a", "KNOWS", '>', "b", 0).step("b", "KNOWS", '>', "c", 0).step("a", "KNOWS", '>', "c", 0))));
    q.add(new Q("tri-reverse", "opencypher", "MATCH (a:Person)<-[:KNOWS]-(b:Person)<-[:KNOWS]-(c:Person)<-[:KNOWS]-(a) RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Person").step("a", "KNOWS", '<', "b", 0).step("b", "KNOWS", '<', "c", 0).step("c", "KNOWS", '<', "a", 0))));
    q.add(new Q("tri-mixed", "opencypher", "MATCH (a:Person)-[:KNOWS]->(b:Person)-[:KNOWS]-(c:Person)-[:KNOWS]-(a) RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Person").step("a", "KNOWS", '>', "b", 0).step("b", "KNOWS", '-', "c", 0).step("c", "KNOWS", '-', "a", 0))));
    q.add(new Q("tri-label-c-tag", "opencypher", "MATCH (a:Person)-[:KNOWS]-(b:Person)-[:KNOWS]-(c:Tag)-[:KNOWS]-(a) RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Tag").step("a", "KNOWS", '-', "b", 0).step("b", "KNOWS", '-', "c", 0).step("c", "KNOWS", '-', "a", 0))));
    q.add(new Q("tri-other-type", "opencypher", "MATCH (a)-[:LIKES]->(b)-[:REPLY_OF]->(c)-[:HAS_CREATOR]->(a) RETURN count(*) AS n",
        () -> count(new Pat().node("a", null).node("b", null).node("c", null).step("a", "LIKES", '>', "b", 0).step("b", "REPLY_OF", '>', "c", 0).step("c", "HAS_CREATOR", '>', "a", 0))));
    q.add(new Q("tri-sameedge-type", "opencypher", "MATCH (a)-[:SPARE]-(b)-[:SPARE]-(c)-[:SPARE]-(a) RETURN count(*) AS n",
        () -> count(new Pat().node("a", null).node("b", null).node("c", null).step("a", "SPARE", '-', "b", 0).step("b", "SPARE", '-', "c", 0).step("c", "SPARE", '-', "a", 0))));
    q.add(new Q("tri-named-rel", "opencypher", "MATCH (a:Person)-[r1:KNOWS]-(b:Person)-[r2:KNOWS]-(c:Person)-[r3:KNOWS]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").node("c", "Person").step("a", "KNOWS", '-', "b", 0).step("b", "KNOWS", '-', "c", 0).step("c", "KNOWS", '-', "a", 0)
            .where(m -> m.get("a").id < m.get("b").id && m.get("b").id < m.get("c").id))));
    // lane analytics (ids and cities are the lane's)
    q.add(new Q("same-city", "opencypher", "MATCH (a:Person)-[:KNOWS]-(b:Person) WHERE a.city = b.city AND a.id < b.id RETURN count(*) AS n",
        () -> count(new Pat().node("a", "Person").node("b", "Person").step("a", "KNOWS", '-', "b", 0).where(m -> m.get("a").city != null && m.get("a").city.equals(m.get("b").city) && m.get("a").id < m.get("b").id))));
    q.add(new Q("age-filter", "opencypher", "MATCH (p:Person)-[:KNOWS]-(x:Person) WHERE x.age > 41 RETURN count(*) AS n",
        () -> count(new Pat().node("p", "Person").node("x", "Person").step("p", "KNOWS", '-', "x", 0).where(m -> m.get("x").age != null && m.get("x").age > 41))));
    q.add(new Q("age-null-cnt", "opencypher", "MATCH (p:Person)-[:KNOWS]-(x:Person) RETURN count(x.age) AS n",
        () -> count(new Pat().node("p", "Person").node("x", "Person").step("p", "KNOWS", '-', "x", 0).where(m -> m.get("x").age != null))));
    // LSQB texts
    q.add(new Q("lsqb-q1-like", "opencypher", "MATCH (:Person)<-[:HAS_CREATOR]-(:Comment)-[:REPLY_OF]->(:Post)-[:HAS_TAG]->(:Tag) RETURN count(*) AS n",
        () -> count(new Pat().node("p", "Person").node("c", "Comment").node("po", "Post").node("t", "Tag").step("c", "HAS_CREATOR", '>', "p", 0).step("c", "REPLY_OF", '>', "po", 0).step("po", "HAS_TAG", '>', "t", 0))));
    q.add(new Q("lsqb-q2", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person), (person1)<-[:HAS_CREATOR]-(comment:Comment)-[:REPLY_OF]->(post:Post)-[:HAS_CREATOR]->(person2) RETURN count(*) AS n",
        () -> count(new Pat().node("p1", "Person").node("p2", "Person").node("c", "Comment").node("po", "Post").step("p1", "KNOWS", '-', "p2", 0).step("c", "HAS_CREATOR", '>', "p1", 0)
            .step("c", "REPLY_OF", '>', "po", 0).step("po", "HAS_CREATOR", '>', "p2", 0))));
    q.add(new Q("lsqb-q4", "opencypher", "MATCH (:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person), (message)<-[:LIKES]-(liker:Person), (message)<-[:REPLY_OF]-(comment:Comment) RETURN count(*) AS n",
        () -> count(new Pat().node("t", "Tag").node("m", "Message").node("cr", "Person").node("l", "Person").node("c", "Comment").step("m", "HAS_TAG", '>', "t", 0).step("m", "HAS_CREATOR", '>', "cr", 0)
            .step("l", "LIKES", '>', "m", 0).step("c", "REPLY_OF", '>', "m", 0))));
    q.add(new Q("lsqb-q5", "opencypher", "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(tag2:Tag) WHERE tag1 <> tag2 RETURN count(*) AS n",
        () -> count(new Pat().node("t1", "Tag").node("m", "Message").node("c", "Comment").node("t2", "Tag").step("m", "HAS_TAG", '>', "t1", 0).step("c", "REPLY_OF", '>', "m", 0).step("c", "HAS_TAG", '>', "t2", 0)
            .where(m -> m.get("t1") != m.get("t2")))));
    q.add(new Q("lsqb-q6", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag) WHERE person1 <> person3 RETURN count(*) AS n",
        () -> count(new Pat().node("p1", "Person").node("p2", "Person").node("p3", "Person").node("t", "Tag").step("p1", "KNOWS", '-', "p2", 0).step("p2", "KNOWS", '-', "p3", 0).step("p3", "HAS_INTEREST", '>', "t", 0)
            .where(m -> m.get("p1") != m.get("p3")))));
    q.add(new Q("lsqb-q7", "opencypher", "MATCH (:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person) OPTIONAL MATCH (message)<-[:LIKES]-(liker:Person) OPTIONAL MATCH (message)<-[:REPLY_OF]-(comment:Comment) RETURN count(*) AS n",
        GraphDiff3::q7));
    q.add(new Q("lsqb-q8", "opencypher", "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(tag2:Tag) WHERE NOT (comment)-[:HAS_TAG]->(tag1) AND tag1 <> tag2 RETURN count(*) AS n",
        () -> count(new Pat().node("t1", "Tag").node("m", "Message").node("c", "Comment").node("t2", "Tag").step("m", "HAS_TAG", '>', "t1", 0).step("c", "REPLY_OF", '>', "m", 0).step("c", "HAS_TAG", '>', "t2", 0)
            .where(m -> m.get("t1") != m.get("t2") && !hasEdge(m.get("c"), "HAS_TAG", '>', m.get("t1"))))));
    q.add(new Q("lsqb-q9", "opencypher", "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag) WHERE NOT (person1)-[:KNOWS]-(person3) AND person1 <> person3 RETURN count(*) AS n",
        () -> count(new Pat().node("p1", "Person").node("p2", "Person").node("p3", "Person").node("t", "Tag").step("p1", "KNOWS", '-', "p2", 0).step("p2", "KNOWS", '-', "p3", 0).step("p3", "HAS_INTEREST", '>', "t", 0)
            .where(m -> m.get("p1") != m.get("p3") && !hasEdge(m.get("p1"), "KNOWS", '-', m.get("p3"))))));
    // q3 on a Person-only structure (country stand-in: Tag), three KNOWS pairwise with each person interested in the same tag
    q.add(new Q("lsqb-q3-like", "opencypher", "MATCH (t:Tag) MATCH (p1:Person)-[:HAS_INTEREST]->(t) MATCH (p2:Person)-[:HAS_INTEREST]->(t) MATCH (p3:Person)-[:HAS_INTEREST]->(t) MATCH (p1)-[:KNOWS]-(p2)-[:KNOWS]-(p3)-[:KNOWS]-(p1) RETURN count(*) AS n",
        () -> count(new Pat().node("t", "Tag").node("p1", "Person").node("p2", "Person").node("p3", "Person").step("p1", "HAS_INTEREST", '>', "t", 1).step("p2", "HAS_INTEREST", '>', "t", 2)
            .step("p3", "HAS_INTEREST", '>', "t", 3).step("p1", "KNOWS", '-', "p2", 4).step("p2", "KNOWS", '-', "p3", 4).step("p3", "KNOWS", '-', "p1", 4))));
    // degree distribution / top degree count of persons with at least one friend
    q.add(new Q("persons-with-friend", "opencypher", "MATCH (p:Person)-[:KNOWS]-(f:Person) WITH p, count(f) AS d RETURN count(*) AS n", () -> personsWithFriend()));
    return q;
  }

  static long distinctDst(final String type, final String la, final String lb) {
    final Set<V> s = new HashSet<>();
    for (final E e : es)
      if (e.type.equals(type) && isA(e.src, la) && isA(e.dst, lb))
        s.add(e.dst);
    return s.size();
  }

  static long personsWithFriend() {
    final Set<V> s = new HashSet<>();
    for (final E e : es)
      if (e.type.equals("KNOWS") && isA(e.src, "Person") && isA(e.dst, "Person")) {
        s.add(e.src);
        s.add(e.dst);
      }
    return s.size();
  }

  static long q7() {
    long total = 0;
    for (final V m : vs) {
      if (!isA(m, "Message"))
        continue;
      long base = 0, likers = 0, replies = 0;
      for (final E e : es) {
        if (e.type.equals("HAS_TAG") && e.src == m && isA(e.dst, "Tag"))
          base++;
      }
      // base rows = (tag edges) x (creator edges) with distinct edges by type, so a plain product
      long creators = 0;
      for (final E e : es)
        if (e.type.equals("HAS_CREATOR") && e.src == m && isA(e.dst, "Person"))
          creators++;
      for (final E e : es) {
        if (e.type.equals("LIKES") && e.dst == m && isA(e.src, "Person"))
          likers++;
        if (e.type.equals("REPLY_OF") && e.dst == m && isA(e.src, "Comment"))
          replies++;
      }
      total += base * creators * Math.max(1, likers) * Math.max(1, replies);
    }
    return total;
  }

  // ---- data
  static void build(final Database db, final int seed, final String[] mode) {
    final Random r = new Random(seed * 104729L + 7);
    for (int i = 0; i < ETYPES.length; i++)
      mode[i] = MODES[r.nextInt(MODES.length)];
    if (seed % 5 == 0)
      for (int i = 0; i < ETYPES.length; i++)
        mode[i] = "regular";
    db.command("sql", "CREATE VERTEX TYPE Node");
    db.command("sql", "CREATE VERTEX TYPE Person EXTENDS Node");
    db.command("sql", "CREATE VERTEX TYPE Tag EXTENDS Node");
    db.command("sql", "CREATE VERTEX TYPE Message EXTENDS Node");
    db.command("sql", "CREATE VERTEX TYPE Post EXTENDS Message");
    db.command("sql", "CREATE VERTEX TYPE Comment EXTENDS Message");
    for (int i = 0; i < ETYPES.length; i++)
      db.command("sql", "CREATE EDGE TYPE " + ETYPES[i] + (mode[i].equals("declLight") || mode[i].equals("batchLight") ? " LIGHTWEIGHT" : ""));
    vs = new ArrayList<>();
    es = new ArrayList<>();
    final int np = 4 + r.nextInt(14), nt = 1 + r.nextInt(4), npost = r.nextInt(6), ncom = r.nextInt(8), nmsg = r.nextInt(3);
    final List<MutableVertex> mv = new ArrayList<>();
    final String[] cities = { "c0", "c1", "c2" };
    db.begin();
    int next = 0;
    final String[][] groups = { { "Person", String.valueOf(np) }, { "Tag", String.valueOf(nt) }, { "Post", String.valueOf(npost) }, { "Comment", String.valueOf(ncom) }, { "Message", String.valueOf(nmsg) } };
    final java.util.Set<Long> usedIds = new HashSet<>();
    for (final String[] g : groups)
      for (int i = 0; i < Integer.parseInt(g[1]); i++) {
        final V v = new V();
        v.idx = next++;
        v.type = g[0];
        long id;
        do {
          id = r.nextInt(400);
        } while (!usedIds.add(id));
        v.id = id;
        final MutableVertex m = db.newVertex(g[0]).set("id", v.id);
        if (g[0].equals("Person")) {
          if (r.nextInt(5) > 0) {
            v.age = 18 + r.nextInt(50);
            m.set("age", v.age);
          }
          if (r.nextInt(5) > 0) {
            v.city = cities[r.nextInt(3)];
            m.set("city", v.city);
          }
          m.set("name", "n" + v.id);
        }
        m.save();
        mv.add(m);
        vs.add(v);
      }
    db.commit();
    // random edges
    final List<int[]> plan = new ArrayList<>(); // type index, src, dst
    final List<V> persons = new ArrayList<>(), tags = new ArrayList<>(), msgs = new ArrayList<>(), comments = new ArrayList<>(), posts = new ArrayList<>(), all = vs;
    for (final V v : vs)
      switch (v.type) {
      case "Person" -> persons.add(v);
      case "Tag" -> tags.add(v);
      case "Comment" -> {
        comments.add(v);
        msgs.add(v);
      }
      case "Post" -> {
        posts.add(v);
        msgs.add(v);
      }
      default -> msgs.add(v);
      }
    final int dens = 1 + r.nextInt(4);
    final boolean loops = seed % 2 == 1;
    for (int ti = 0; ti < ETYPES.length; ti++) {
      final String t = ETYPES[ti];
      final boolean light = mode[ti].contains("Light") || mode[ti].equals("undeclLight");
      final int m = persons.size() * dens + r.nextInt(6);
      final Set<String> seen = new HashSet<>();
      for (int k = 0; k < m; k++) {
        V a = null, b = null;
        switch (t) {
        case "KNOWS" -> {
          a = pick(persons, r);
          b = r.nextInt(8) == 0 && loops ? a : pick(persons, r);
          if (r.nextInt(5) == 0 && !es.isEmpty())
            for (final E e : es)
              if (e.type.equals("KNOWS") && r.nextInt(3) == 0) { // reciprocal
                a = e.dst;
                b = e.src;
                break;
              }
        }
        case "HAS_INTEREST" -> {
          a = pick(persons, r);
          b = pick(tags, r);
        }
        case "HAS_TAG" -> {
          a = pick(msgs, r);
          b = pick(tags, r);
        }
        case "HAS_CREATOR" -> {
          a = pick(msgs, r);
          b = pick(persons, r);
        }
        case "REPLY_OF" -> {
          a = pick(comments, r);
          b = pick(msgs, r);
          if (r.nextInt(10) == 0)
            b = a; // a comment replying to itself
        }
        case "LIKES" -> {
          a = pick(persons, r);
          b = pick(msgs, r);
        }
        default -> {
          a = pick(all, r);
          b = r.nextInt(6) == 0 ? a : pick(all, r);
        }
        }
        if (a == null || b == null)
          continue;
        if (!loops && a == b)
          continue;
        if (light && !seen.add(a.idx + ">" + b.idx))
          continue; // light edges have no identity: no parallel ones
        plan.add(new int[] { ti, a.idx, b.idx });
        final E e = new E();
        e.type = t;
        e.src = a;
        e.dst = b;
        es.add(e);
      }
    }
    // parallel regular edges: duplicate a few
    // store
    final List<int[]> immediate = new ArrayList<>();
    final List<int[]> batched = new ArrayList<>();
    for (final int[] p : plan)
      (mode[p[0]].startsWith("batch") ? batched : immediate).add(p);
    if (!immediate.isEmpty()) {
      db.begin();
      for (final int[] p : immediate) {
        final MutableVertex a = db.lookupByRID(mv.get(p[1]).getIdentity(), true).asVertex().modify();
        final MutableVertex b = db.lookupByRID(mv.get(p[2]).getIdentity(), true).asVertex().modify();
        if (mode[p[0]].contains("Light"))
          a.newLightEdge(ETYPES[p[0]], b);
        else if (ETYPES[p[0]].equals("KNOWS"))
          a.newEdge(ETYPES[p[0]], b, "since", 2000 + (p[1] % 20));
        else
          a.newEdge(ETYPES[p[0]], b);
      }
      db.commit();
    }
    for (int ti = 0; ti < ETYPES.length; ti++) {
      if (!mode[ti].startsWith("batch"))
        continue;
      try (GraphBatch gb = db.batch().withLightEdges(mode[ti].equals("batchLight")).build()) {
        for (final int[] p : batched)
          if (p[0] == ti)
            gb.newEdge(mv.get(p[1]).getIdentity(), ETYPES[ti], mv.get(p[2]).getIdentity());
      }
    }
  }

  static V pick(final List<V> l, final Random r) {
    return l.isEmpty() ? null : l.get(r.nextInt(l.size()));
  }

  // ---- views
  static final String ALLV = "Person, Tag, Post, Comment", ALLE = "KNOWS, HAS_INTEREST, HAS_TAG, HAS_CREATOR, REPLY_OF, LIKES, SPARE";
  static final String[] ARMS = { "no-view", "lane-view", "lane-view+Message", "narrow-view", "partial-view", "full-all+Message" };
  static final String[] VIEWBODY = { null, "VERTEX TYPES (Person, Tag, Post, Comment) EDGE TYPES (" + ALLE + ") PROPERTIES (id, name, age, city) UPDATE MODE OFF",
      "VERTEX TYPES (Person, Tag, Message, Post, Comment) EDGE TYPES (" + ALLE + ") PROPERTIES (id, name, age, city) UPDATE MODE OFF",
      "VERTEX TYPES (Person) EDGE TYPES (KNOWS) PROPERTIES (id, name, age, city) EDGE PROPERTIES (since) UPDATE MODE OFF",
      "VERTEX TYPES (Person, Tag) EDGE TYPES (KNOWS, HAS_INTEREST) PROPERTIES (id, name, age, city) UPDATE MODE OFF", null };

  static void createView(final Database db, final String body) throws Exception {
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gv " + body);
    final long deadline = System.currentTimeMillis() + 120_000;
    while (System.currentTimeMillis() < deadline) {
      try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = ?", "gv")) {
        if (rs.hasNext()) {
          final Object status = rs.next().getProperty("status");
          if ("READY".equals(status))
            return;
          if ("FAILED".equals(status) || "ERROR".equals(status))
            throw new IllegalStateException("view FAILED");
        }
      }
      Thread.sleep(10);
    }
    throw new IllegalStateException("view not ready");
  }

  static String ask(final Database db, final Q q) {
    try (ResultSet rs = db.query(q.lang, q.text)) {
      if (!rs.hasNext())
        return "norow";
      final Object o = rs.next().getProperty("n");
      return o == null ? "null" : String.valueOf(((Number) o).longValue());
    } catch (final Throwable e) {
      return "EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace('\n', ' ');
    }
  }

  public static void main(final String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final int s0 = Integer.parseInt(args[1]), s1 = Integer.parseInt(args[2]);
    final Map<String, int[]> sums = new LinkedHashMap<>();
    int total = 0, checks = 0;
    for (int seed = s0; seed <= s1; seed++) {
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/s" + seed);
      if (f.exists())
        f.open().drop();
      Database db = f.create();
      final String[] mode = new String[ETYPES.length];
      build(db, seed, mode);
      db.close();
      final StringBuilder ms = new StringBuilder();
      for (int i = 0; i < ETYPES.length; i++)
        ms.append(ETYPES[i].charAt(0)).append(ETYPES[i].charAt(1)).append('=').append(mode[i]).append(' ');
      final List<Q> qs = queries();
      for (int a = 0; a < ARMS.length; a++) {
        db = f.open();
        if (a > 0)
          createView(db, VIEWBODY[a] != null ? VIEWBODY[a] : "VERTEX TYPES (Person, Tag, Message, Post, Comment) EDGE TYPES (" + ALLE + ") PROPERTIES (id, name, age, city) EDGE PROPERTIES (since) UPDATE MODE OFF");
        for (final Q q : qs) {
          final String got = ask(db, q);
          if (q.oracle == null)
            continue;
          final String want = String.valueOf(q.oracle.get());
          checks++;
          final int[] c = sums.computeIfAbsent(ARMS[a] + " | " + q.label, k -> new int[2]);
          c[0]++;
          if (!got.equals(want)) {
            loopTwice = true;
            final String want2 = String.valueOf(q.oracle.get());
            loopTwice = false;
            if (got.equals(want2)) {
              final int[] k = sums.computeIfAbsent("selfloop-twice (#9283 shape) | " + q.label, kk -> new int[2]);
              k[0]++;
              k[1]++;
              continue;
            }
            c[1]++;
            total++;
            System.out.println("MISMATCH seed=" + seed + " [" + ms.toString().trim() + "] " + ARMS[a] + " | " + q.label + " | engine " + got + " | oracle " + want);
          }
        }
        if (a > 0)
          db.command("sql", "DROP GRAPH ANALYTICAL VIEW gv");
        db.close();
      }
      new DatabaseFactory(args[0] + "/s" + seed).open().drop();
    }
    for (final Map.Entry<String, int[]> e : sums.entrySet())
      if (e.getValue()[1] > 0)
        System.out.println("SUMMARY " + e.getKey() + " | checked " + e.getValue()[0] + " | mismatched " + e.getValue()[1]);
    System.out.println("TOTAL checks " + checks + " mismatches " + total + " seeds " + s0 + ".." + s1 + " arms " + ARMS.length + " queries " + queries().size());
    System.exit(0);
  }
}
