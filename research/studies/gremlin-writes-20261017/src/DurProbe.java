// REMOVE WHEN: the gremlin-writes candidates are filed or dropped.
// DurProbe DIR: what db.command("gremlin", write) does without an explicit transaction (is the write committed? visible to another thread? kept after a failure? lost on close?)
import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.concurrent.*;

public class DurProbe {
  static long cnt(Database db, String type) {
    try (ResultSet rs = db.query("sql", "select count(*) as c from " + type)) { return ((Number) rs.next().getProperty("c")).longValue(); } catch (Throwable t) { return -1; }
  }
  static long other(Database db, String type) throws Exception { ExecutorService ex = Executors.newSingleThreadExecutor(); try { return ex.submit(() -> cnt(db, type)).get(); } finally { ex.shutdown(); } }
  static void gr(Database db, String q) { try (ResultSet rs = db.command("gremlin", q)) { while (rs.hasNext()) rs.next(); } }
  static String root(Throwable t) { while (t.getCause() != null && t.getCause() != t) t = t.getCause(); return t.getClass().getSimpleName() + ": " + t.getMessage(); }
  static void p(String s) { System.out.println("PROBE " + s); }
  public static void main(String[] a) throws Exception {
    java.nio.file.Path d = java.nio.file.Paths.get(a[0]);
    if (java.nio.file.Files.exists(d)) try (var w = java.nio.file.Files.walk(d)) { w.sorted(java.util.Comparator.reverseOrder()).forEach(x -> x.toFile().delete()); }
    ArcadeGraph g = ArcadeGraph.open(a[0]); Database db = (Database) g.getDatabase();
    for (String t : new String[]{"a", "b", "c"}) db.getSchema().createVertexType(t);
    p("P0 txActive=" + db.isTransactionActive());
    gr(db, "g.addV('a').property('uid',1)");
    p("P1 after a successful db.command(gremlin) write, no begin/commit: txActive=" + db.isTransactionActive() + " same-thread a=" + cnt(db, "a") + " other-thread a=" + other(db, "a"));
    try { gr(db, "g.addV('b').property('uid',2).fail('x')"); p("P2 NO EXCEPTION"); } catch (Throwable t) { p("P2 failing write raised: " + root(t)); }
    p("P2 after the failed command: txActive=" + db.isTransactionActive() + " same-thread b=" + cnt(db, "b") + " other-thread b=" + other(db, "b"));
    gr(db, "g.addV('c').property('uid',3)");
    if (db.isTransactionActive()) db.commit();
    p("P3 after a later gremlin command and db.commit(): txActive=" + db.isTransactionActive() + " other-thread a=" + other(db, "a") + " b=" + other(db, "b") + " c=" + other(db, "c"));
    g.close();
    ArcadeGraph g2 = ArcadeGraph.open(a[0]); Database d2 = (Database) g2.getDatabase();
    p("P4 after close and reopen: a=" + cnt(d2, "a") + " b=" + cnt(d2, "b") + " c=" + cnt(d2, "c"));
    try { d2.command("sql", "insert into a set uid=9"); p("C1 control, db.command(sql) insert without begin: txActive=" + d2.isTransactionActive() + " other-thread a=" + other(d2, "a")); } catch (Throwable t) { p("C1 control, db.command(sql) insert without begin raised: " + root(t)); if (d2.isTransactionActive()) d2.rollback(); }
    try { d2.begin(); gr(d2, "g.addV('b').property('uid',7)"); d2.rollback(); p("C2 control, gremlin write inside begin/rollback: other-thread b=" + other(d2, "b") + " same-thread b=" + cnt(d2, "b")); } catch (Throwable t) { p("C2 raised: " + root(t)); }
    try { d2.begin(); gr(d2, "g.addV('b').property('uid',8)"); d2.commit(); p("C3 control, gremlin write inside begin/commit: other-thread b=" + other(d2, "b")); } catch (Throwable t) { p("C3 raised: " + root(t)); }
    System.exit(0);
  }
}
