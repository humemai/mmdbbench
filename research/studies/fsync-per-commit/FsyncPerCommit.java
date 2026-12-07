import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;

/**
 * How many fsync/fdatasync calls does one small durable commit cost? Run under strace -f -c twice, with N commits
 * and with 0, and subtract, so creation and close are not counted. The durability setting comes from
 * -Darcadedb.txWalFlush (0 = no flush at commit, 2 = flush and sync at commit).
 *
 *   strace -f -c -e trace=fsync,fdatasync java -Darcadedb.txWalFlush=2 -cp 'lib/*:cls' FsyncPerCommit <dbPath> <n>
 */
public class FsyncPerCommit {
  public static void main(String[] a) throws Exception {
    final int n = Integer.parseInt(a[1]);
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists()) f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE DOCUMENT TYPE Doc");
      db.command("sql", "CREATE PROPERTY Doc.k LONG");
      db.command("sql", "CREATE INDEX ON Doc (k) UNIQUE");
      final long t0 = System.nanoTime();
      for (int i = 0; i < n; i++) {
        db.begin();
        db.newDocument("Doc").set("k", (long) i).set("v", "value-" + i).save();
        db.commit();
      }
      if (n > 0)
        System.out.printf("RESULT commits=%d mean=%.3f ms%n", n, (System.nanoTime() - t0) / 1e6 / n);
      db.close();
    }
  }
}
