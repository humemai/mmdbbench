import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;

/**
 * H5: visibility of a transaction's own uncommitted writes through every read path, invisibility to another
 * thread, and rollback leaving no trace. Deterministic. Model computed in Java.
 */
public class H5Vis {
  static Database db;
  static int fails = 0, checks = 0;
  static ExecutorService B = Executors.newSingleThreadExecutor();

  static <T> T onB(Callable<T> c) throws Exception {
    try { return B.submit(c).get(60, TimeUnit.SECONDS); } catch (ExecutionException e) { throw (Exception) e.getCause(); }
  }

  static void check(String what, Object got, Object want) {
    checks++;
    boolean ok = Objects.equals(String.valueOf(got), String.valueOf(want));
    if (!ok) { fails++; System.out.println("FAIL " + what + ": got " + got + " want " + want); }
    else if (System.getProperty("v") != null) System.out.println("ok   " + what + ": " + got);
  }

  static long q(String lang, String query, Object... args) {
    try (ResultSet rs = db.query(lang, query, args)) {
      Result r = rs.next();
      Object v = r.getProperty(r.getPropertyNames().iterator().next());
      return ((Number) v).longValue();
    } catch (Exception e) { return -1000 - (e.getClass().getSimpleName().length()); }
  }

  static long qm(String lang, String query, Map<String, Object> args) {
    try (ResultSet rs = db.query(lang, query, args)) {
      Result r = rs.next();
      Object v = r.getProperty(r.getPropertyNames().iterator().next());
      return ((Number) v).longValue();
    } catch (Exception e) { System.out.println("  exc " + query + " " + e); return -1; }
  }

  static long rows(String lang, String query, Object... args) {
    long c = 0;
    try (ResultSet rs = db.query(lang, query, args)) { while (rs.hasNext()) { rs.next(); c++; } }
    return c;
  }

  static long cyRows(String query, Map<String, Object> args) {
    long c = 0;
    try (ResultSet rs = db.query("opencypher", query, args)) { while (rs.hasNext()) { rs.next(); c++; } }
    return c;
  }

  static long keyCount(String type, String prop, Object key) {
    long c = 0;
    IndexCursor cur = db.lookupByKey(type, prop, key);
    while (cur.hasNext()) { cur.next(); c++; }
    return c;
  }

  static long iter(String type) {
    long c = 0;
    Iterator<? extends Identifiable> it = db.iterateType(type, true);
    while (it.hasNext()) { it.next(); c++; }
    return c;
  }

  /** every read path for type T with the expected count and expected key set (keys present / absent) */
  static void allPaths(String tag, long want, Set<Integer> present, Set<Integer> absent, String grp, long grpWant) {
    check(tag + " sql count(*)", q("sql", "SELECT count(*) AS c FROM T"), want);
    check(tag + " countType", db.countType("T", true), want);
    check(tag + " iterateType", iter("T"), want);
    check(tag + " sql rows", rows("sql", "SELECT FROM T"), want);
    check(tag + " cypher count", q("opencypher", "MATCH (t:T) RETURN count(t) AS c"), want);
    check(tag + " cypher rows", cyRows("MATCH (t:T) RETURN t", Map.of()), want);
    check(tag + " sql count where g", q("sql", "SELECT count(*) AS c FROM T WHERE g = ?", grp), grpWant);
    check(tag + " cypher count where g", qm("opencypher", "MATCH (t:T {g: $g}) RETURN count(t) AS c", Map.of("g", grp)), grpWant);
    check(tag + " lookupByKey g", keyCount("T", "g", grp), grpWant);
    check(tag + " sql k range", rows("sql", "SELECT FROM T WHERE k >= 0"), want);
    check(tag + " sql k order limit", rows("sql", "SELECT FROM T ORDER BY k LIMIT 1000"), want);
    for (int k : present) {
      check(tag + " sql k=" + k, rows("sql", "SELECT FROM T WHERE k = ?", k), 1);
      check(tag + " cypher k=" + k, cyRows("MATCH (t:T {k: $k}) RETURN t", Map.of("k", k)), 1);
      check(tag + " lookupByKey k=" + k, keyCount("T", "k", k), 1);
    }
    for (int k : absent) {
      check(tag + " sql k=" + k + " absent", rows("sql", "SELECT FROM T WHERE k = ?", k), 0);
      check(tag + " cypher k=" + k + " absent", cyRows("MATCH (t:T {k: $k}) RETURN t", Map.of("k", k)), 0);
      check(tag + " lookupByKey k=" + k + " absent", keyCount("T", "k", k), 0);
    }
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE T");
    db.command("sql", "CREATE PROPERTY T.k INTEGER");
    db.command("sql", "CREATE PROPERTY T.g STRING");
    db.command("sql", "CREATE INDEX ON T (k) UNIQUE");
    db.command("sql", "CREATE INDEX ON T (g) NOTUNIQUE");
    db.command("sql", "CREATE EDGE TYPE E");
    db.command("sql", "CREATE EDGE TYPE U UNIDIRECTIONAL");
    // committed base: k 0..9, g = "a" for even
    db.transaction(() -> { for (int i = 0; i < 10; i++) db.newVertex("T").set("k", i).set("g", i % 2 == 0 ? "a" : "b").save(); });
    Set<Integer> base = new TreeSet<>(); for (int i = 0; i < 10; i++) base.add(i);
    allPaths("base", 10, base, Set.of(100, 101), "a", 5);

    for (String end : new String[] {"rollback", "commit"}) {
      System.out.println("--- scenario " + end);
      db.begin();
      // inserts through three APIs
      db.command("sql", "INSERT INTO T SET k = 100, g = 'a'");
      db.command("sql", "INSERT INTO T SET k = 101, g = 'a'");
      db.newVertex("T").set("k", 102).set("g", "a").save();
      db.command("opencypher", "CREATE (:T {k: 103, g: 'a'})");
      // update a committed record's keys: k 1 -> 201, g b -> a (Java API)
      Vertex v1 = db.query("sql", "SELECT FROM T WHERE k = 1").next().getVertex().get();
      v1.modify().set("k", 201).set("g", "a").save();
      // update through SQL: k 3 -> 203
      db.command("sql", "UPDATE T SET k = 203 WHERE k = 3");
      // update through Cypher: k 5 -> 205
      db.command("opencypher", "MATCH (t:T {k: 5}) SET t.k = 205");
      // delete committed k=0 (g=a) via SQL, and the uncommitted 101 via Java API
      db.command("sql", "DELETE FROM T WHERE k = 0");
      db.query("sql", "SELECT FROM T WHERE k = 101").next().getVertex().get().delete();
      // edges: from committed k=2 to new 100, bidirectional and unidirectional
      Vertex v2 = db.query("sql", "SELECT FROM T WHERE k = 2").next().getVertex().get();
      Vertex v100 = db.query("sql", "SELECT FROM T WHERE k = 100").next().getVertex().get();
      v2.newEdge("E", v100);
      v2.newEdge("U", v100);
      db.command("opencypher", "MATCH (x:T {k: 4}), (y:T {k: 102}) CREATE (x)-[:E]->(y)");

      // in-tx model: base 10 + 4 inserted - 101 deleted - 0 deleted = 12 ; keys
      Set<Integer> inTx = new TreeSet<>(Set.of(2, 4, 6, 7, 8, 9, 100, 102, 103, 201, 203, 205));
      Set<Integer> gone = new TreeSet<>(Set.of(0, 1, 3, 5, 101));
      // g='a': committed evens 0,2,4,6,8 -> minus 0 = 4 ; plus 100,102,103 ; plus 1->201 (g=a) = 8
      allPaths("in-tx", 12, inTx, gone, "a", 8);
      check("in-tx countType E", db.countType("E", true), 2);
      check("in-tx countType U", db.countType("U", true), 1);
      check("in-tx sql count E", q("sql", "SELECT count(*) AS c FROM E"), 2);
      check("in-tx v2 out E", v2.countEdges(Vertex.DIRECTION.OUT, "E"), 1);
      check("in-tx v100 in E", db.lookupByRID(v100.getIdentity(), true).asVertex().countEdges(Vertex.DIRECTION.IN, "E"), 1);
      check("in-tx sql out(E) of k=2", rows("sql", "SELECT expand(out('E')) FROM T WHERE k = 2"), 1);
      check("in-tx cypher edges", q("opencypher", "MATCH (:T)-[e:E]->(:T) RETURN count(e) AS c"), 2);
      check("in-tx cypher U", q("opencypher", "MATCH (:T)-[e:U]->(:T) RETURN count(e) AS c"), 1);

      // another thread sees only the committed base
      onB(() -> {
        allPaths("other-thread during tx", 10, base, Set.of(100, 101, 102, 103, 201, 203, 205), "a", 5);
        check("other-thread countType E", db.countType("E", true), 0);
        check("other-thread cypher edges", q("opencypher", "MATCH (:T)-[e:E]->(:T) RETURN count(e) AS c"), 0);
        return null;
      });

      if (end.equals("rollback")) {
        db.rollback();
        allPaths("after rollback", 10, base, Set.of(100, 101, 102, 103, 201, 203, 205), "a", 5);
        check("after rollback countType E", db.countType("E", true), 0);
        check("after rollback countType U", db.countType("U", true), 0);
        Vertex v2b = db.query("sql", "SELECT FROM T WHERE k = 2").next().getVertex().get();
        check("after rollback v2 out", v2b.countEdges(Vertex.DIRECTION.OUT), 0);
        check("after rollback v2 edges iterated", count(v2b.getEdges(Vertex.DIRECTION.BOTH)), 0);
        onB(() -> { allPaths("other-thread after rollback", 10, base, Set.of(100, 101, 102, 103, 201, 203, 205), "a", 5); return null; });
      } else {
        db.commit();
        allPaths("after commit", 12, inTx, gone, "a", 8);
        onB(() -> {
          allPaths("other-thread after commit", 12, inTx, gone, "a", 8);
          check("other-thread after commit countType E", db.countType("E", true), 2);
          check("other-thread after commit cypher E", q("opencypher", "MATCH (:T)-[e:E]->(:T) RETURN count(e) AS c"), 2);
          return null;
        });
      }
    }
    db.close();
    db = f.open();
    Set<Integer> fin = new TreeSet<>(Set.of(2, 4, 6, 7, 8, 9, 100, 102, 103, 201, 203, 205));
    allPaths("after reopen", 12, fin, Set.of(0, 1, 3, 5, 101), "a", 8);
    check("after reopen countType E", db.countType("E", true), 2);
    System.out.println("RESULT checks=" + checks + " fails=" + fails + (fails == 0 ? " OK" : " FAIL"));
    db.close();
    B.shutdown();
  }

  static long count(Iterable<?> it) { long c = 0; for (Object o : it) c++; return c; }
}
