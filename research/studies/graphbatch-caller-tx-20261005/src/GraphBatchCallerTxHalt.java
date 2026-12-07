import com.arcadedb.database.*;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.query.sql.executor.ResultSet;

/**
 * Does a Note the caller saved before GraphBatch.createVertices survive a process halt right after the call?
 *
 *   java -cp 'lib/*:.' GraphBatchCallerTxHalt <dbDir> write <batch|plain>   (creates the database, then halts the JVM)
 *   java -cp 'lib/*:.' GraphBatchCallerTxHalt <dbDir> check                 (reopens it and counts)
 *
 * write batch: begin, save Note 'halt', batch.createVertices("V", 2) (builder defaults), then Runtime.halt(0) at once.
 * write plain: begin, save Note 'halt', commit, then Runtime.halt(0) at once (the control: a WAL-logged commit).
 * Both first commit a warm-up Note and a vertex normally and wait 3 s, so the schema and the first pages are on disk.
 */
public class GraphBatchCallerTxHalt {
  public static void main(final String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (a[1].equals("write")) {
      System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
          + System.getProperty("java.version") + ", write " + a[2]);
      if (f.exists())
        f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE DOCUMENT TYPE Note");
      db.command("sql", "CREATE VERTEX TYPE V");
      db.transaction(() -> {
        db.newDocument("Note").set("tag", "warm-up").save();
        db.newVertex("V").save();
      });
      Thread.sleep(3000);
      final GraphBatch batch = db.batch().build();
      db.begin();
      db.newDocument("Note").set("tag", "halt").set("payload", "x".repeat(4000)).save();
      if (a[2].equals("batch"))
        batch.createVertices("V", 2);
      else
        db.commit();
      System.out.println("transaction active before the halt: " + db.isTransactionActive());
      System.out.flush();
      Runtime.getRuntime().halt(0);
    }
    try (Database db = f.open(); ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM Note WHERE tag = 'halt'");
        ResultSet rv = db.query("sql", "SELECT count(*) AS c FROM V")) {
      System.out.println("after the halt and reopen: Note 'halt' rows " + rs.next().getProperty("c") + ", vertices V " + rv.next().getProperty("c"));
    }
  }
}
