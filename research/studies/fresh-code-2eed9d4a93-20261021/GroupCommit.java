// REMOVE WHEN: see run.sh. GroupCommit: PR #10500 (arcadedb.txWalGroupCommit). Concurrent transfers between accounts (sum invariant read by snapshot readers), counter increments with retries (no lost update), unique inserts,
// then close, reopen and recount. Prints the TransactionManager group-commit stats so the flag's effect is visible. args: dbdir groupCommit(true|false) flush(0|1|2) threads txs
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class GroupCommit {
  static Database db;
  static long sum() { try (ResultSet rs = db.query("sql", "SELECT sum(bal) AS s FROM Acct")) { return ((Number) rs.next().getProperty("s")).longValue(); } }
  public static void main(String[] a) throws Exception {
    GlobalConfiguration.TX_WAL_GROUP_COMMIT.setValue(Boolean.parseBoolean(a[1])); GlobalConfiguration.TX_WAL_FLUSH.setValue(Integer.parseInt(a[2]));
    int T = Integer.parseInt(a[3]), N = Integer.parseInt(a[4]); int ACC = 50;
    DatabaseFactory f = new DatabaseFactory(a[0]); db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Acct").close(); db.command("sql", "CREATE PROPERTY Acct.id INTEGER").close(); db.command("sql", "CREATE INDEX ON Acct (id) UNIQUE").close();
    db.command("sql", "CREATE DOCUMENT TYPE Ctr").close(); db.command("sql", "CREATE DOCUMENT TYPE U").close(); db.command("sql", "CREATE PROPERTY U.k STRING").close(); db.command("sql", "CREATE INDEX ON U (k) UNIQUE").close();
    db.transaction(() -> { for (int i = 0; i < ACC; i++) db.command("sql", "INSERT INTO Acct SET id = " + i + ", bal = 1000"); db.command("sql", "INSERT INTO Ctr SET c = 0"); });
    final long total = ACC * 1000L; AtomicLong committedInc = new AtomicLong(), dupRefused = new AtomicLong(), badSum = new AtomicLong(), retries = new AtomicLong(), unexpected = new AtomicLong(); AtomicBoolean stop = new AtomicBoolean();
    ExecutorService ex = Executors.newFixedThreadPool(T + 2); List<Future<?>> fs = new ArrayList<>();
    long t0 = System.nanoTime();
    for (int t = 0; t < T; t++) { final int tt = t; fs.add(ex.submit(() -> { Random r = new Random(tt); for (int i = 0; i < N; i++) {
      int kind = r.nextInt(3);
      for (int attempt = 0; attempt < 200; attempt++) {
        try {
          db.begin();
          if (kind == 0) { int x = r.nextInt(ACC), y = r.nextInt(ACC); if (x == y) { db.rollback(); break; } int amt = 1 + r.nextInt(50);
            db.command("sql", "UPDATE Acct SET bal = bal - " + amt + " WHERE id = " + x).close(); db.command("sql", "UPDATE Acct SET bal = bal + " + amt + " WHERE id = " + y).close(); db.commit(); }
          else if (kind == 1) { db.command("sql", "UPDATE Ctr SET c = c + 1").close(); db.commit(); committedInc.incrementAndGet(); }
          else { try { db.command("sql", "INSERT INTO U SET k = 'k" + r.nextInt(N * T / 4 + 1) + "'").close(); db.commit(); } catch (DuplicatedKeyException e) { if (db.isTransactionActive()) db.rollback(); dupRefused.incrementAndGet(); } }
          break;
        } catch (NeedRetryException e) { if (db.isTransactionActive()) db.rollback(); retries.incrementAndGet(); }
        catch (Throwable e) { if (db.isTransactionActive()) db.rollback(); unexpected.incrementAndGet(); System.out.println("UNEXPECTED " + e); break; }
      }
    } return null; })); }
    for (int rd = 0; rd < 2; rd++) fs.add(ex.submit(() -> { while (!stop.get()) { try { db.begin(); long s = sum(); db.rollback(); if (s != total) badSum.incrementAndGet(); } catch (Throwable e) { if (db.isTransactionActive()) db.rollback(); } } return null; }));
    for (int i = 0; i < T; i++) fs.get(i).get(); stop.set(true); for (int i = T; i < fs.size(); i++) fs.get(i).get(); ex.shutdown();
    double secs = (System.nanoTime() - t0) / 1e9;
    long ctr; try (ResultSet rs = db.query("sql", "SELECT c FROM Ctr")) { ctr = ((Number) rs.next().getProperty("c")).longValue(); }
    long uniq; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM U")) { uniq = ((Number) rs.next().getProperty("c")).longValue(); }
    Map<String, Object> st = ((DatabaseInternal) db).getTransactionManager().getStats();
    db.close(); db = f.open(); long ctr2; try (ResultSet rs = db.query("sql", "SELECT c FROM Ctr")) { ctr2 = ((Number) rs.next().getProperty("c")).longValue(); } long sum2 = sum(); long uniq2; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM U")) { uniq2 = ((Number) rs.next().getProperty("c")).longValue(); }
    boolean ok = ctr == committedInc.get() && ctr2 == ctr && sum2 == total && badSum.get() == 0 && unexpected.get() == 0 && uniq == uniq2;
    System.out.println("RESULT " + (ok ? "OK" : "BAD") + " group=" + a[1] + " flush=" + a[2] + " threads=" + T + " secs=" + String.format("%.1f", secs) + " counter=" + ctr + "/" + committedInc.get() + " afterReopen=" + ctr2 + " sum=" + sum2 + " badSnapshotSums=" + badSum + " retries=" + retries + " uniqueRows=" + uniq + "/" + uniq2 + " dupRefused=" + dupRefused + " groupCommits=" + st.get("groupCommits") + " groupSyncs=" + st.get("groupCommitSyncs") + " pageWaits=" + st.get("groupCommitPageWaits"));
    db.close(); System.exit(0);
  }
}
