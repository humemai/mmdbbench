import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Document;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.database.RID;
import com.arcadedb.exception.NeedRetryException;
import com.arcadedb.graph.Edge;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.index.IndexCursor;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Correctness under concurrent writers (no timing): lost or duplicated writes, and graph integrity after concurrent
 * DETACH DELETEs that partly give up.
 * A) new-order on 20 hot parts: T threads, each transaction reads the part, inserts an OrderNew, and decrements the part's
 *    stock, either with SQL (UPDATE Part SET stock = stock - 1) or with a Java read-modify-write (modify().set(stock - 1)).
 *    database.transaction(block, false, 100). Check: committed transactions == count(OrderNew of the arm) == total decrement.
 * B) T threads DETACH DELETE their own vertices (one incoming edge each from 1,000 shared hubs, interleaved) with the default
 *    retries (3), so some deletes give up. Check: remaining victims == given up; remaining KNOWS edges == remaining victims;
 *    no hub out-edge points to a missing vertex; CHECK DATABASE.
 * args: db threads nPerThread
 */
public class ConcCheck {
  static Database db;

  public static void main(String[] a) throws Exception {
    int T = Integer.parseInt(a[1]), n = Integer.parseInt(a[2]);
    System.out.printf("ENGINE %s JVM %s cores %d threads %d n %d%n", com.arcadedb.Constants.getVersion(), System.getProperty("java.version"),
        Runtime.getRuntime().availableProcessors(), T, n);
    db = new DatabaseFactory(a[0]).create();
    // ---- A: lost or duplicated writes
    for (String arm : new String[] { "sql", "javarmw" }) {
      String part = "Part_" + arm, order = "Order_" + arm;
      db.command("sql", "CREATE DOCUMENT TYPE " + part);
      db.command("sql", "CREATE PROPERTY " + part + ".pk LONG");
      db.command("sql", "CREATE INDEX ON " + part + " (pk) UNIQUE");
      db.command("sql", "CREATE DOCUMENT TYPE " + order);
      db.transaction(() -> {
        for (long p = 0; p < 20; p++) db.newDocument(part).set("pk", p).set("stock", 1_000_000L).save();
      });
      AtomicLong committed = new AtomicLong(), gaveUp = new AtomicLong(), attempts = new AtomicLong();
      ExecutorService ex = Executors.newFixedThreadPool(T);
      List<Future<?>> fs = new ArrayList<>();
      for (int t = 0; t < T; t++) {
        final int tt = t;
        fs.add(ex.submit(() -> {
          SplittableRandom r = new SplittableRandom(100 + tt);
          for (int i = 0; i < n; i++) {
            long pk = r.nextInt(20);
            try {
              db.transaction(() -> {
                attempts.incrementAndGet();
                if (arm.equals("sql")) {
                  try (ResultSet rs = db.query("sql", "SELECT stock FROM " + part + " WHERE pk = ?", pk)) { rs.next().getProperty("stock"); }
                  db.newDocument(order).set("pk", pk).set("t", tt).save();
                  db.command("sql", "UPDATE " + part + " SET stock = stock - 1 WHERE pk = ?", pk);
                } else {
                  IndexCursor c = db.lookupByKey(part, "pk", pk);
                  Document d = c.next().getRecord().asDocument();
                  long stock = d.getLong("stock");
                  db.newDocument(order).set("pk", pk).set("t", tt).save();
                  MutableDocument m = d.modify();
                  m.set("stock", stock - 1).save();
                }
              }, false, 100);
              committed.incrementAndGet();
            } catch (NeedRetryException e) {
              gaveUp.incrementAndGet();
            }
          }
          return null;
        }));
      }
      for (Future<?> f : fs) f.get();
      ex.shutdown();
      long orders = db.countType(order, false);
      long decrement = 0;
      try (ResultSet rs = db.query("sql", "SELECT sum(stock) AS s, count(*) AS c FROM " + part)) {
        Result x = rs.next();
        decrement = 20L * 1_000_000L - ((Number) x.getProperty("s")).longValue();
      }
      System.out.printf("CHECK-A arm=%s threads=%d transactions=%d committed=%d gave_up=%d attempts=%d orders=%d stock_decrement=%d %s%n", arm, T,
          (long) T * n, committed.get(), gaveUp.get(), attempts.get(), orders, decrement,
          (orders == committed.get() && decrement == committed.get()) ? "OK" : "MISMATCH (lost or duplicated writes)");
    }

    // ---- B: graph integrity after concurrent DETACH DELETE with the default retries
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE PROPERTY Person.id LONG");
    db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE KNOWS");
    RID[] hubs = new RID[1000];
    RID[][] victims = new RID[T][n];
    db.transaction(() -> {
      for (int h = 0; h < 1000; h++) {
        MutableVertex v = db.newVertex("Person").set("id", (long) h);
        v.save();
        hubs[h] = v.getIdentity();
      }
    });
    SplittableRandom r = new SplittableRandom(7);
    for (int s = 0; s < n; s += 250) {
      final int s0 = s;
      db.transaction(() -> {
        for (int i = s0; i < Math.min(n, s0 + 250); i++)
          for (int t = 0; t < T; t++) {
            MutableVertex v = db.newVertex("Person").set("id", 1_000_000L + (long) i * T + t);
            v.save();
            victims[t][i] = v.getIdentity();
            hubs[r.nextInt(1000)].asVertex().newEdge("KNOWS", v);
          }
      });
    }
    AtomicLong gaveUp = new AtomicLong();
    ExecutorService ex = Executors.newFixedThreadPool(T);
    List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < T; t++) {
      final int tt = t;
      fs.add(ex.submit(() -> {
        for (int i = 0; i < n; i++) {
          RID rid = victims[tt][i];
          try {
            db.transaction(() -> db.lookupByRID(rid, true).delete());
          } catch (NeedRetryException e) {
            gaveUp.incrementAndGet();
          }
        }
        return null;
      }));
    }
    for (Future<?> f : fs) f.get();
    ex.shutdown();
    long remainingVictims = db.countType("Person", false) - 1000, edges = db.countType("KNOWS", false);
    long dangling = 0, hubEdges = 0, victimsWithInEdge = 0;
    for (RID h : hubs)
      for (Edge e : h.asVertex().getEdges(Vertex.DIRECTION.OUT, "KNOWS")) {
        hubEdges++;
        if (!db.existsRecord(e.getIn())) dangling++;
      }
    for (RID[] vs : victims)
      for (RID v : vs)
        if (db.existsRecord(v) && v.asVertex().countEdges(Vertex.DIRECTION.IN, "KNOWS") == 1) victimsWithInEdge++;
    System.out.printf("CHECK-B threads=%d deletes=%d gave_up=%d remaining_victims=%d knows_edges=%d hub_out_edges=%d dangling=%d victims_with_their_edge=%d %s%n",
        T, (long) T * n, gaveUp.get(), remainingVictims, edges, hubEdges, dangling, victimsWithInEdge,
        (remainingVictims == gaveUp.get() && edges == remainingVictims && hubEdges == edges && dangling == 0 && victimsWithInEdge == remainingVictims)
            ? "OK" : "MISMATCH");
    try (ResultSet rs = db.command("sql", "CHECK DATABASE")) {
      while (rs.hasNext()) {
        Result x = rs.next();
        Map<String, Object> m = new TreeMap<>();
        for (String p : x.getPropertyNames()) {
          Object v = x.getProperty(p);
          if (v instanceof Number || v instanceof String) m.put(p, v);
          else if (v instanceof Collection<?> c) m.put(p, "[" + c.size() + "]");
        }
        System.out.println("CHECK-DATABASE " + m);
      }
    }
    db.close();
  }
}
