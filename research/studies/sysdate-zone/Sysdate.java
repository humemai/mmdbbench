import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.time.*;

/** sysdate() stored into a DATETIME: its epoch against the real clock, with and without a zone argument. */
public class Sysdate {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", JVM zone "
        + ZoneId.systemDefault());
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    try (Database db = f.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE E");
      db.command("sql", "CREATE PROPERTY E.at DATETIME");
      final long before = System.currentTimeMillis();
      db.transaction(() -> {
        db.command("sql", "INSERT INTO E SET k = 'sysdate()', at = sysdate()");
        db.command("sql", "INSERT INTO E SET k = \"sysdate('UTC')\", at = sysdate('UTC')");
        db.command("sql", "INSERT INTO E SET k = \"sysdate('Asia/Seoul')\", at = sysdate('Asia/Seoul')");
        db.newDocument("E").set("k", "Java new Date()", "at", new java.util.Date()).save();
        db.newDocument("E").set("k", "Java Instant.now()", "at", Instant.now()).save();
      });
      try (ResultSet rs = db.query("sql", "SELECT k, at, at.asLong() AS ms FROM E")) {
        while (rs.hasNext()) {
          final Result r = rs.next();
          final long ms = r.<Number>getProperty("ms").longValue();
          System.out.printf("RESULT %-22s reads %-26s stored instant %s, %+.1f h from the real clock%n", r.<String>getProperty("k"), r.<Object>getProperty("at"),
              Instant.ofEpochMilli(ms), (ms - before) / 3_600_000.0);
        }
      }
    }
  }
}
