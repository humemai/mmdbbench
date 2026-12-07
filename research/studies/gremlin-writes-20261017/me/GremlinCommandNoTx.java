// REMOVE WHEN: the #10190 Gremlin comment is posted.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.util.concurrent.*;

/** GremlinCommandNoTx DIR: Gremlin writes through db.command("gremlin", ...) with no transaction open; prints what the calling thread and another thread see. */
public class GremlinCommandNoTx {
  static Database db;
  static void run(String q) { try (ResultSet rs = db.command("gremlin", q)) { while (rs.hasNext()) rs.next(); } }   // a traversal runs as its result is read
  static long count(String k) { try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM n WHERE k = ?", k)) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  static String seen(String k) throws Exception {
    final long mine = count(k);
    final long other = Executors.newSingleThreadExecutor().submit(() -> count(k)).get();
    return "transaction open " + db.isTransactionActive() + ", rows k='" + k + "': this thread " + mine + ", another thread " + other;
  }
  public static void main(String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(new File(a[0], "db").getPath());
    if (f.exists()) f.open().drop();
    db = f.create();
    db.getSchema().createVertexType("n");
    db.command("gremlin", "g.addV('n').property('k', 'z')").close();
    System.out.println("RESULT 0. after db.command(\"gremlin\", \"g.addV('n').property('k', 'z')\").close(), the result not read: " + seen("z"));
    run("g.addV('n').property('k', 'a')");
    System.out.println("RESULT 1. after db.command(\"gremlin\", \"g.addV('n').property('k', 'a')\") with no begin: " + seen("a"));
    String e = "no error";
    try { run("g.addV('n').property('k', 'b').fail('x')"); } catch (Exception ex) { e = "error " + ex.getClass().getSimpleName(); }
    System.out.println("RESULT 2. after a failing db.command(\"gremlin\", \"g.addV('n').property('k', 'b').fail('x')\") (" + e + "): " + seen("b"));
    run("g.addV('n').property('k', 'c')");
    if (db.isTransactionActive()) db.commit();
    System.out.println("RESULT 3. after one more Gremlin write and db.commit(): " + seen("a") + "; " + seen("b") + "; " + seen("c"));
    db.close();
    db = f.open();
    System.out.println("RESULT 4. after close and reopen: " + seen("a") + "; " + seen("b"));
    db.drop(); System.exit(0);
  }
}
