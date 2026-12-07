import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * H6: mixed APIs in one transaction, nested transactions, exceptions, and delete + re-insert in the same
 * transaction for documents, vertices, edges (bidirectional and unidirectional) and their indexes. Deterministic.
 */
public class H6Mixed {
  static Database db;
  static int fails = 0, checks = 0;

  static void check(String what, Object got, Object want) {
    checks++;
    if (!Objects.equals(String.valueOf(got), String.valueOf(want))) { fails++; System.out.println("FAIL " + what + ": got " + got + " want " + want); }
  }

  static long q(String lang, String query, Object... args) {
    try (ResultSet rs = db.query(lang, query, args)) { Result r = rs.next(); return ((Number) r.getProperty(r.getPropertyNames().iterator().next())).longValue(); }
  }
  static long qm(String query, Map<String, Object> args) {
    try (ResultSet rs = db.query("opencypher", query, args)) { Result r = rs.next(); return ((Number) r.getProperty(r.getPropertyNames().iterator().next())).longValue(); }
  }
  static long keyCount(String type, String prop, Object key) { long c = 0; IndexCursor cur = db.lookupByKey(type, prop, key); while (cur.hasNext()) { cur.next(); c++; } return c; }
  static long iter(String type) { long c = 0; Iterator<? extends Identifiable> it = db.iterateType(type, true); while (it.hasNext()) { it.next(); c++; } return c; }
  static long count(Iterable<?> it) { long c = 0; for (Object o : it) c++; return c; }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE D");
    db.command("sql", "CREATE PROPERTY D.k INTEGER");
    db.command("sql", "CREATE INDEX ON D (k) UNIQUE");
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.k INTEGER");
    db.command("sql", "CREATE INDEX ON V (k) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE E");
    db.command("sql", "CREATE PROPERTY E.w INTEGER");
    db.command("sql", "CREATE INDEX ON E (w) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE U UNIDIRECTIONAL");
    db.command("sql", "CREATE PROPERTY U.w INTEGER");
    db.command("sql", "CREATE INDEX ON U (w) UNIQUE");
    db.transaction(() -> {
      for (int i = 0; i < 5; i++) { db.newVertex("D").set("k", i).set("v", 0).save(); db.newVertex("V").set("k", i).save(); }
    });
    db.transaction(() -> {
      Vertex v0 = db.lookupByKey("V", "k", 0).next().asVertex(), v1 = db.lookupByKey("V", "k", 1).next().asVertex();
      v0.newEdge("E", v1, "w", 1);
      v0.newEdge("U", v1, "w", 1);
    });

    // 1. SQL INSERT, then Java API update, then Cypher read, then SQL read, in one tx
    db.begin();
    db.command("sql", "INSERT INTO D SET k = 10, v = 1");
    Document d10 = db.lookupByKey("D", "k", 10).next().asDocument();
    d10.modify().set("v", 2).set("k", 11).save();
    check("1 sql sees java update", q("sql", "SELECT v FROM D WHERE k = 11"), 2);
    check("1 old key gone sql", q("sql", "SELECT count(*) AS c FROM D WHERE k = 10"), 0);
    check("1 old key gone index", keyCount("D", "k", 10), 0);
    db.command("opencypher", "MATCH (d:D {k: 11}) SET d.v = d.v + 10");
    check("1 java sees cypher update", db.lookupByRID(d10.getIdentity(), true).asDocument().getInteger("v"), 12);
    check("1 sql sees cypher update", q("sql", "SELECT v FROM D WHERE k = 11"), 12);
    db.command("sql", "UPDATE D SET v = v + 100 WHERE k = 11");
    check("1 cypher sees sql update", qm("MATCH (d:D {k: 11}) RETURN d.v AS v", Map.of()), 112);
    db.commit();
    check("1 after commit", q("sql", "SELECT v FROM D WHERE k = 11"), 112);

    // 2. nested transactions: inner commit then outer rollback; inner rollback then outer commit
    db.begin();
    db.newVertex("D").set("k", 20).save();
    db.begin();
    db.newVertex("D").set("k", 21).save();
    db.commit(); // inner
    db.rollback(); // outer
    check("2a outer rollback: k=20", keyCount("D", "k", 20), 0);
    // documented behaviour of nested: inner is an independent tx; its commit is durable
    long k21 = keyCount("D", "k", 21);
    System.out.println("info 2a: nested inner commit then outer rollback: k=21 present=" + k21);
    db.begin();
    db.newVertex("D").set("k", 22).save();
    db.begin();
    db.newVertex("D").set("k", 23).save();
    db.rollback(); // inner
    db.commit(); // outer
    check("2b inner rollback: k=23", keyCount("D", "k", 23), 0);
    check("2b outer commit: k=22", keyCount("D", "k", 22), 1);
    check("2b count", db.countType("D", true), iter("D"));

    // 3. exception inside db.transaction: rollback leaves no trace
    long before = db.countType("D", true);
    try {
      db.transaction(() -> {
        db.newVertex("D").set("k", 30).save();
        db.command("sql", "INSERT INTO D SET k = 31");
        db.command("opencypher", "CREATE (:D {k: 32})");
        throw new IllegalStateException("boom");
      });
    } catch (IllegalStateException e) { }
    check("3 count after exception", db.countType("D", true), before);
    check("3 iter after exception", iter("D"), before);
    for (int k = 30; k <= 32; k++) check("3 index k=" + k, keyCount("D", "k", k), 0);
    // duplicate key inside, after other writes
    try {
      db.transaction(() -> {
        db.newVertex("D").set("k", 33).save();
        db.newVertex("D").set("k", 0).save(); // duplicate
      });
    } catch (DuplicatedKeyException e) { }
    check("3 dup: k=33 absent", keyCount("D", "k", 33), 0);
    check("3 dup: count", db.countType("D", true), before);

    // 4. delete then re-insert same key in the same tx: document
    db.transaction(() -> {
      db.lookupByKey("D", "k", 1).next().asDocument().delete();
      db.newVertex("D").set("k", 1).set("v", 99).save();
    });
    check("4 doc reinsert index", keyCount("D", "k", 1), 1);
    check("4 doc reinsert value", q("sql", "SELECT v FROM D WHERE k = 1"), 99);
    check("4 doc count", db.countType("D", true), before);
    // SQL delete + SQL insert
    db.transaction(() -> {
      db.command("sql", "DELETE FROM D WHERE k = 2");
      db.command("sql", "INSERT INTO D SET k = 2, v = 77");
    });
    check("4 sql reinsert", q("sql", "SELECT v FROM D WHERE k = 2"), 77);
    check("4 sql reinsert index", keyCount("D", "k", 2), 1);
    // update key away then insert old key back, in one tx
    db.transaction(() -> {
      db.command("sql", "UPDATE D SET k = 40 WHERE k = 3");
      db.command("sql", "INSERT INTO D SET k = 3, v = 5");
    });
    check("4 move+reinsert k=3", keyCount("D", "k", 3), 1);
    check("4 move+reinsert k=40", keyCount("D", "k", 40), 1);
    check("4 move+reinsert count", db.countType("D", true), before + 1);
    // swap two keys in one tx via a temp key
    db.transaction(() -> {
      db.command("sql", "UPDATE D SET k = -1 WHERE k = 4");
      db.command("sql", "UPDATE D SET k = 4 WHERE k = 40");
      db.command("sql", "UPDATE D SET k = 40 WHERE k = -1");
    });
    check("4 swap k=4", keyCount("D", "k", 4), 1);
    check("4 swap k=40", keyCount("D", "k", 40), 1);
    check("4 swap k=-1", keyCount("D", "k", -1), 0);
    check("4 swap sql count", q("sql", "SELECT count(*) AS c FROM D"), db.countType("D", true));

    // 5. vertex delete + re-insert same key with edges, bidirectional and unidirectional, same tx
    db.transaction(() -> {
      Vertex v1 = db.lookupByKey("V", "k", 1).next().asVertex();
      v1.delete();
      MutableVertex n1 = db.newVertex("V").set("k", 1).save();
      Vertex v0 = db.lookupByKey("V", "k", 0).next().asVertex();
      v0.newEdge("E", n1, "w", 1); // same unique edge key as the deleted edge
      v0.newEdge("U", n1, "w", 1);
    });
    Vertex v0 = db.lookupByKey("V", "k", 0).next().asVertex();
    Vertex n1 = db.lookupByKey("V", "k", 1).next().asVertex();
    check("5 v0 out E", v0.countEdges(Vertex.DIRECTION.OUT, "E"), 1);
    check("5 v0 out E iter", count(v0.getEdges(Vertex.DIRECTION.OUT, "E")), 1);
    check("5 v0 out U", v0.countEdges(Vertex.DIRECTION.OUT, "U"), 1);
    check("5 v0 out U iter", count(v0.getEdges(Vertex.DIRECTION.OUT, "U")), 1);
    check("5 v0 out vertices are n1", v0.getVertices(Vertex.DIRECTION.OUT, "E").iterator().next().getIdentity(), n1.getIdentity());
    check("5 U target is n1", v0.getVertices(Vertex.DIRECTION.OUT, "U").iterator().next().getIdentity(), n1.getIdentity());
    check("5 n1 in E", n1.countEdges(Vertex.DIRECTION.IN, "E"), 1);
    check("5 countType E", db.countType("E", true), 1);
    check("5 countType U", db.countType("U", true), 1);
    check("5 iter E", iter("E"), 1);
    check("5 iter U", iter("U"), 1);
    check("5 edge index w=1 E", keyCount("E", "w", 1), 1);
    check("5 edge index w=1 U", keyCount("U", "w", 1), 1);
    check("5 cypher E", q("opencypher", "MATCH (:V {k: 0})-[e:E]->(x:V) RETURN count(e) AS c"), 1);
    check("5 cypher U", q("opencypher", "MATCH (:V {k: 0})-[e:U]->(x:V) RETURN count(e) AS c"), 1);
    check("5 sql out", q("sql", "SELECT out('E').size() AS c FROM V WHERE k = 0"), 1);
    check("5 sql out U", q("sql", "SELECT out('U').size() AS c FROM V WHERE k = 0"), 1);

    // 6. edge delete + re-create with the same unique key, same tx, both kinds; then via SQL and Cypher
    db.transaction(() -> {
      Vertex a0 = db.lookupByKey("V", "k", 0).next().asVertex();
      Vertex b1 = db.lookupByKey("V", "k", 1).next().asVertex();
      for (Edge e : a0.getEdges(Vertex.DIRECTION.OUT, "E")) e.delete();
      for (Edge e : a0.getEdges(Vertex.DIRECTION.OUT, "U")) e.delete();
      a0.newEdge("E", b1, "w", 1);
      a0.newEdge("U", b1, "w", 1);
    });
    v0 = db.lookupByKey("V", "k", 0).next().asVertex();
    check("6 E after delete+recreate", v0.countEdges(Vertex.DIRECTION.OUT, "E") + "/" + count(v0.getEdges(Vertex.DIRECTION.OUT, "E")) + "/" + db.countType("E", true) + "/" + keyCount("E", "w", 1), "1/1/1/1");
    check("6 U after delete+recreate", v0.countEdges(Vertex.DIRECTION.OUT, "U") + "/" + count(v0.getEdges(Vertex.DIRECTION.OUT, "U")) + "/" + db.countType("U", true) + "/" + keyCount("U", "w", 1), "1/1/1/1");
    db.transaction(() -> {
      db.command("sql", "DELETE FROM E WHERE w = 1");
      db.command("sql", "DELETE FROM U WHERE w = 1");
      db.command("sql", "CREATE EDGE E FROM (SELECT FROM V WHERE k = 0) TO (SELECT FROM V WHERE k = 1) SET w = 1");
      db.command("sql", "CREATE EDGE U FROM (SELECT FROM V WHERE k = 0) TO (SELECT FROM V WHERE k = 1) SET w = 1");
    });
    v0 = db.lookupByKey("V", "k", 0).next().asVertex();
    check("6 sql E", v0.countEdges(Vertex.DIRECTION.OUT, "E") + "/" + count(v0.getEdges(Vertex.DIRECTION.OUT, "E")) + "/" + db.countType("E", true) + "/" + keyCount("E", "w", 1), "1/1/1/1");
    check("6 sql U", v0.countEdges(Vertex.DIRECTION.OUT, "U") + "/" + count(v0.getEdges(Vertex.DIRECTION.OUT, "U")) + "/" + db.countType("U", true) + "/" + keyCount("U", "w", 1), "1/1/1/1");
    db.transaction(() -> {
      db.command("opencypher", "MATCH (:V {k: 0})-[e:E]->() DELETE e");
      db.command("opencypher", "MATCH (:V {k: 0})-[e:U]->() DELETE e");
      db.command("opencypher", "MATCH (a:V {k: 0}), (b:V {k: 1}) CREATE (a)-[:E {w: 1}]->(b), (a)-[:U {w: 1}]->(b)");
    });
    v0 = db.lookupByKey("V", "k", 0).next().asVertex();
    check("6 cypher E", v0.countEdges(Vertex.DIRECTION.OUT, "E") + "/" + count(v0.getEdges(Vertex.DIRECTION.OUT, "E")) + "/" + db.countType("E", true) + "/" + keyCount("E", "w", 1), "1/1/1/1");
    check("6 cypher U", v0.countEdges(Vertex.DIRECTION.OUT, "U") + "/" + count(v0.getEdges(Vertex.DIRECTION.OUT, "U")) + "/" + db.countType("U", true) + "/" + keyCount("U", "w", 1), "1/1/1/1");

    // 7. rollback of edge changes on existing vertices leaves lists intact
    db.begin();
    Vertex a0 = db.lookupByKey("V", "k", 0).next().asVertex();
    Vertex b2 = db.lookupByKey("V", "k", 2).next().asVertex();
    for (int i = 0; i < 50; i++) a0.newEdge("E", b2, "w", 1000 + i);
    for (Edge e : a0.getEdges(Vertex.DIRECTION.OUT, "U")) e.delete();
    db.rollback();
    a0 = db.lookupByKey("V", "k", 0).next().asVertex();
    b2 = db.lookupByKey("V", "k", 2).next().asVertex();
    check("7 rollback a0 out E", a0.countEdges(Vertex.DIRECTION.OUT, "E") + "/" + count(a0.getEdges(Vertex.DIRECTION.OUT, "E")), "1/1");
    check("7 rollback a0 out U", a0.countEdges(Vertex.DIRECTION.OUT, "U") + "/" + count(a0.getEdges(Vertex.DIRECTION.OUT, "U")), "1/1");
    check("7 rollback b2 in", b2.countEdges(Vertex.DIRECTION.IN, "E") + "/" + count(b2.getEdges(Vertex.DIRECTION.IN, "E")), "0/0");
    check("7 rollback E count", db.countType("E", true) + "/" + iter("E"), "1/1");
    check("7 rollback edge index", keyCount("E", "w", 1000), 0);

    db.close();
    db = f.open();
    v0 = db.lookupByKey("V", "k", 0).next().asVertex();
    check("reopen E", v0.countEdges(Vertex.DIRECTION.OUT, "E") + "/" + count(v0.getEdges(Vertex.DIRECTION.OUT, "E")) + "/" + db.countType("E", true) + "/" + keyCount("E", "w", 1), "1/1/1/1");
    check("reopen U", v0.countEdges(Vertex.DIRECTION.OUT, "U") + "/" + count(v0.getEdges(Vertex.DIRECTION.OUT, "U")) + "/" + db.countType("U", true) + "/" + keyCount("U", "w", 1), "1/1/1/1");
    check("reopen D count", db.countType("D", true), iter("D"));
    check("reopen D sql count", q("sql", "SELECT count(*) AS c FROM D"), iter("D"));
    System.out.println("RESULT checks=" + checks + " fails=" + fails + (fails == 0 ? " OK" : " FAIL"));
    db.close();
  }
}
