import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.server.ArcadeDBServer;

import java.io.File;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.*;

/**
 * The server path: the writer runs inside an ArcadeDBServer (database "db" under /w/srv/databases, a symlink to /w/db),
 * "trigger backup db" is POSTed to /api/v1/server while it writes, and a restored backup comes back through
 * "restore backup db FILE as dbr" on a second server instance before it is checked as a point-in-time snapshot.
 */
public class HuntServer {
  static final String PASS = "hunt-root-pass-1";

  static ArcadeDBServer start() {
    final String root = System.getProperty("hunt.srvRoot", "/w/srv");
    final ContextConfiguration c = new ContextConfiguration();
    c.setValue(GlobalConfiguration.SERVER_ROOT_PATH, root);
    c.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, root + "/databases");
    c.setValue(GlobalConfiguration.SERVER_BACKUP_DIRECTORY, root + "/backups");
    c.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, PASS);
    c.setValue(GlobalConfiguration.SERVER_HTTP_INCOMING_HOST, "127.0.0.1");
    c.setValue(GlobalConfiguration.SERVER_HTTP_INCOMING_PORT, "2480");
    final ArcadeDBServer s = new ArcadeDBServer(c);
    s.start();
    return s;
  }

  static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10)).build();

  static String post(final String command) throws Exception {
    final String auth = Base64.getEncoder().encodeToString(("root:" + PASS).getBytes(StandardCharsets.UTF_8));
    final HttpRequest r = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/server")).timeout(Duration.ofSeconds(300))
        .header("Authorization", "Basic " + auth).header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString("{\"command\":\"" + command + "\"}")).build();
    final HttpResponse<String> resp = HTTP.send(r, HttpResponse.BodyHandlers.ofString());
    return resp.statusCode() + " " + resp.body();
  }

  static void write() throws Exception {
    final ArcadeDBServer server = start();
    final Database db = server.getDatabase("db");
    System.out.println("SERVER_STARTED db=" + db.getName());
    Runtime.getRuntime().addShutdownHook(new Thread(() -> Hunt.stop = true, "hunt-sigterm-flag"));
    if (Boolean.getBoolean("hunt.backup")) {
      final Thread t = new Thread(() -> {
        try (Hunt.Ack log = new Hunt.Ack("backup-e" + Hunt.epoch + ".log")) {
          final Random rnd = new Random(Hunt.seed + Hunt.epoch);
          Thread.sleep(800);
          while (!Hunt.stop) {
            final long start = System.nanoTime();
            log.line("S " + start, true);
            try {
              final String resp = post("trigger backup db");
              final long end = System.nanoTime();
              final java.util.regex.Matcher m = java.util.regex.Pattern.compile("([\\w.-]+-backup-[\\w-]+\\.zip)").matcher(resp);
              if (resp.startsWith("200") && m.find())
                log.line("B " + start + " " + end + " " + m.group(1), true);
              else
                log.line("F " + start + " " + resp.replace('\n', ' '), true);
            } catch (final Throwable e) {
              if (Hunt.stop)
                return;
              log.line("F " + start + " " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0], true);
            }
            Thread.sleep(300 + rnd.nextInt(1200));
          }
        } catch (final Throwable e) {
          System.out.println("BACKUP_THREAD_ERROR " + e);
        }
      }, "hunt-server-backup");
      t.setDaemon(true);
      t.start();
    }
    Workloads.write(Hunt.workload, db);
    Thread.sleep(Long.MAX_VALUE);
  }

  /** args: backupFileName epoch startNanos. Restores through the server's own "restore backup" command, then verifies embedded. */
  static int restoreVerify(final String file, final int epoch, final long startNanos) throws Exception {
    final ArcadeDBServer server = start();
    final String resp;
    try {
      resp = post("restore backup db " + file + " as dbr");
    } finally {
      server.stop();
    }
    System.out.println("SERVER_RESTORE " + resp.replace('\n', ' '));
    if (!resp.startsWith("200"))
      throw new IllegalStateException("restore refused: " + resp);
    Hunt.dbPath = System.getProperty("hunt.srvRoot", "/w/srv") + "/databases/dbr";
    return Hunt.verifyRestored(epoch, startNanos);
  }
}
