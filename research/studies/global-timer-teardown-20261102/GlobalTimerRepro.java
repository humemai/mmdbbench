// REMOVE WHEN: the global-timer-teardown finding is filed upstream (or dropped). GlobalTimerRepro DBPATH: shows that touching GlobalConfiguration
// starts a daemon java.util.Timer thread ("Timer-N") even when nothing is scheduled on it (arcadedb.dumpMetricsEvery = 0), that opening and closing
// a database leaves it running, and that an interrupt does not end it (TimerThread swallows InterruptedException). Prints CHECK lines and RESULT.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;

public class GlobalTimerRepro {
  static Thread timerThread() {
    for (final Thread t : Thread.getAllStackTraces().keySet())
      if (t.getName().startsWith("Timer-"))
        return t;
    return null;
  }

  public static void main(final String[] args) throws Exception {
    final Thread before = timerThread();
    System.out.println("CHECK before any ArcadeDB class: timer thread " + (before == null ? "none" : before.getName()));
    final long every = GlobalConfiguration.DUMP_METRICS_EVERY.getValueAsLong();
    final Thread t = timerThread();
    System.out.println("CHECK after reading one setting (dumpMetricsEvery=" + every + "): " + (t == null ? "none" : t.getName() + " daemon=" + t.isDaemon() + " state=" + t.getState()));
    final DatabaseFactory factory = new DatabaseFactory(args[0]);
    final Database db = factory.exists() ? factory.open() : factory.create();
    db.close();
    factory.close();
    if (t != null) {
      t.interrupt();
      Thread.sleep(500);
    }
    final Thread after = timerThread();
    System.out.println("CHECK after a database create/close and an interrupt: " + (after == null ? "none" : after.getName() + " alive=" + after.isAlive() + " state=" + after.getState()));
    System.out.println("RESULT timer_started_without_use=" + (before == null && t != null && every == 0) + " timer_survives=" + (after != null && after.isAlive()));
  }
}
