import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.DatabaseInternal;
import com.arcadedb.engine.WALFile;

/**
 * What does Database.setWALFlush() change: the database, or the calling thread? The javadoc says "Sets the WAL flush
 * strategy". One thread calls setWALFlush(YES_NOMETADATA); then that thread and a second thread each commit 200
 * one-record transactions. Printed per thread: the flush type its transactions carry, whether it sees the
 * read-your-writes setting the first thread changed (a database-wide field, for contrast), and the commit time.
 *
 *   java -cp 'lib/*:cls' WalFlushScope <dbPath>
 */
public class WalFlushScope {
  public static void main(final String[] a) throws Exception {
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists())
        f.open().drop();
      try (Database db = f.create()) {
        System.out.println(db.query("sql", "SELECT version() AS v").next().getProperty("v")
            + ", arcadedb.txWalFlush=" + System.getProperty("arcadedb.txWalFlush", "(default 0)"));
        db.command("sql", "CREATE DOCUMENT TYPE T");
        db.setWALFlush(WALFile.FlushType.YES_NOMETADATA);
        db.setReadYourWrites(false);
        run("thread that called setWALFlush", db);
        final Thread t = new Thread(() -> run("another thread", db));
        t.start();
        t.join();
      }
      f.open().drop();
    }
  }

  static void run(final String label, final Database db) {
    final int n = 200;
    db.begin();
    final WALFile.FlushType flush = ((DatabaseInternal) db).getTransaction().getWALFlush();
    db.rollback();
    final long t0 = System.nanoTime();
    for (int i = 0; i < n; i++) {
      final int k = i;
      db.transaction(() -> db.newDocument("T").set("k", k).save());
    }
    System.out.printf("RESULT %-31s WAL flush %-14s readYourWrites %-5s %.2f ms per commit%n", label, flush,
        db.isReadYourWrites(), (System.nanoTime() - t0) / 1e6 / n);
  }
}
