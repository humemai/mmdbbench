// REMOVE WHEN: the 26.11.1 pre-release regression check of #10507 (README.md here) is read.
// E-06 / #10507: closing a database opened READ_ONLY must not write statistics.json or last-tx-id.bin. Fixed upstream by #10508 and #10572 (26.11.1).
//
// Three processes, one directory (a second open of the same path in ONE JVM is refused by DatabaseFactory, so one JVM cannot show it):
//   1. "write"  creates the database, inserts N documents in type A, closes cleanly.
//   2. "ro"     opens it READ_ONLY (stays open, waits for a line on stdin); the orchestrator then starts
//   3. "add"    which opens it READ_WRITE, inserts M more documents, closes cleanly; then the orchestrator makes "ro" close LAST.
// Then "inspect" reopens read-write: count(*) (the committed counter), a full scan, CHECK DATABASE. The orchestrator also hashes
// statistics.json and last-tx-id.bin just before and just after the read-only close.
//
// REPRODUCED when count(*) differs from the scan (or from N+M), or CHECK DATABASE reports errors, or the read-only close changed either file.
//
//   java -cp 'LIB/*:.' Repro06ReadOnlyClose orch DIR [N=1000] [M=500]       (prints the RESULT line; exit 0 REPRODUCED/NOT-REPRODUCED, 3 INCONCLUSIVE)
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.engine.ComponentFile;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.TimeUnit;

public class Repro06ReadOnlyClose {
  static void insert(final Database db, final int from, final int to) {
    for (int b = from; b < to; b += 1000) {
      final int fb = b;
      db.transaction(() -> {
        for (int i = fb; i < Math.min(to, fb + 1000); i++)
          db.newDocument("A").set("id", i).save();
      });
    }
  }

  static long one(final Database db, final String sql) {
    try (ResultSet rs = db.query("sql", sql)) {
      return ((Number) rs.next().getProperty("c")).longValue();
    }
  }

  static long scan(final Database db) {
    long c = 0;
    try (ResultSet rs = db.query("sql", "SELECT id FROM A")) {
      while (rs.hasNext()) {
        rs.next();
        c++;
      }
    }
    return c;
  }

  static String sha(final Path p) throws Exception {
    if (!Files.exists(p))
      return "absent";
    final byte[] d = MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(p));
    final StringBuilder sb = new StringBuilder(Files.size(p) + "B:");
    for (int i = 0; i < 6; i++)
      sb.append(String.format("%02x", d[i]));
    return sb.toString();
  }

  static Process child(final String... args) throws Exception {
    final List<String> cmd = new ArrayList<>();
    cmd.add(Paths.get(System.getProperty("java.home"), "bin", "java").toString());
    cmd.add("-Xmx256m");
    for (final String a : ManagementFactory.getRuntimeMXBean().getInputArguments())
      if (a.startsWith("--add-modules") || a.startsWith("--enable-native-access") || a.startsWith("-XX:+UseCompactObjectHeaders"))
        cmd.add(a);
    cmd.add("-cp");
    cmd.add(System.getProperty("java.class.path"));
    cmd.add("Repro06ReadOnlyClose");
    cmd.addAll(Arrays.asList(args));
    return new ProcessBuilder(cmd).redirectErrorStream(true).start();
  }

  /** Echoes the child's lines until one starts with key (returns it), or EOF (returns null). */
  static String until(final Process p, final BufferedReader r, final String tag, final String key) throws IOException {
    String l;
    while ((l = r.readLine()) != null) {
      if (!l.contains("WARNING") && !l.isBlank())
        System.out.println("  [" + tag + "] " + l);
      if (l.startsWith(key))
        return l;
    }
    return null;
  }

  static int run(final String tag, final String key, final String... args) throws Exception {
    final Process p = child(args);
    final BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()));
    final String l = until(p, r, tag, key);
    if (!p.waitFor(120, TimeUnit.SECONDS)) {
      p.destroyForcibly();
      return -1;
    }
    return l == null ? -2 : p.exitValue();
  }

  static String checkText(final Database db, final boolean[] bad) {
    final StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.command("sql", "CHECK DATABASE")) {
      while (rs.hasNext()) {
        final Result row = rs.next();
        for (final String k : row.getPropertyNames()) {
          final Object v = row.getProperty(k);
          final String s = String.valueOf(v);
          if (k.equals("totalErrors") || k.equals("corruptedRecords") || k.equals("totalConstraintViolations"))
            if (v instanceof Number n ? n.longValue() != 0 : !(s.equals("0") || s.equals("null") || s.equals("[]") || s.equals("[]")))
              bad[0] = true;
          if (s.length() < 120)
            sb.append(k).append('=').append(s).append(' ');
        }
      }
    }
    return sb.toString().trim();
  }

  public static void main(final String[] a) throws Exception {
    final String mode = a[0];
    final String dir = a[1];
    switch (mode) {
    case "write": {
      final int n = Integer.parseInt(a[2]);
      final DatabaseFactory f = new DatabaseFactory(dir);
      if (f.exists())
        f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE DOCUMENT TYPE A").close();
      insert(db, 0, n);
      System.out.println("WROTE " + n + " count(*)=" + one(db, "SELECT count(*) AS c FROM A"));
      db.close();
      System.out.println("CLOSED");
      return;
    }
    case "ro": {
      final Database db = new DatabaseFactory(dir).open(ComponentFile.MODE.READ_ONLY);
      System.out.println("OPENED READ_ONLY count(*)=" + one(db, "SELECT count(*) AS c FROM A"));
      new BufferedReader(new InputStreamReader(System.in)).readLine(); // wait for "close"
      db.close();
      System.out.println("CLOSEDRO");
      return;
    }
    case "add": {
      final int from = Integer.parseInt(a[2]);
      final int m = Integer.parseInt(a[3]);
      final Database db = new DatabaseFactory(dir).open();
      insert(db, from, from + m);
      System.out.println("ADDED " + m + " count(*)=" + one(db, "SELECT count(*) AS c FROM A"));
      db.close();
      System.out.println("CLOSED");
      return;
    }
    case "inspect": {
      final Database db = new DatabaseFactory(dir).open();
      final boolean[] bad = new boolean[1];
      final long c = one(db, "SELECT count(*) AS c FROM A");
      final long s = scan(db);
      final String chk = checkText(db, bad);
      System.out.println("INSPECT count=" + c + " scan=" + s + " countType=" + db.countType("A", true) + " checkBad=" + bad[0] + " check: " + chk);
      db.close();
      return;
    }
    case "inproc": { // information only: can one JVM hold a read-only and a read-write open of one path?
      final Database ro = new DatabaseFactory(dir).open(ComponentFile.MODE.READ_ONLY);
      try {
        new DatabaseFactory(dir).open().close();
        System.out.println("INPROC second open in the same JVM: allowed");
      } catch (final Exception e) {
        System.out.println("INPROC second open in the same JVM: refused (" + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0] + ")");
      }
      ro.close();
      return;
    }
    case "orch":
      break;
    default:
      throw new IllegalArgumentException(mode);
    }
    final int n = a.length > 2 ? Integer.parseInt(a[2]) : 1000;
    final int m = a.length > 3 ? Integer.parseInt(a[3]) : 500;
    System.out.println("Repro06ReadOnlyClose: ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version") + ", N " + n + ", M " + m);
    final Path d = Paths.get(dir);
    String verdict = "INCONCLUSIVE";
    String detail = "";
    try {
      int rc = run("write", "CLOSED", "write", dir, String.valueOf(n));
      if (rc != 0)
        throw new IllegalStateException("write process rc=" + rc);
      final Process ro = child("ro", dir);
      final BufferedReader ror = new BufferedReader(new InputStreamReader(ro.getInputStream()));
      if (until(ro, ror, "ro", "OPENED") == null)
        throw new IllegalStateException("read-only process did not open");
      rc = run("add", "CLOSED", "add", dir, String.valueOf(n), String.valueOf(m));
      if (rc != 0)
        throw new IllegalStateException("read-write process (a read-only open of the path is alive) rc=" + rc);
      final String stBefore = sha(d.resolve("statistics.json")), txBefore = sha(d.resolve("last-tx-id.bin"));
      final Writer w = new OutputStreamWriter(ro.getOutputStream());
      w.write("close\n");
      w.flush();
      until(ro, ror, "ro", "CLOSEDRO");
      if (!ro.waitFor(60, TimeUnit.SECONDS))
        ro.destroyForcibly();
      final String stAfter = sha(d.resolve("statistics.json")), txAfter = sha(d.resolve("last-tx-id.bin"));
      final boolean filesChanged = !stBefore.equals(stAfter) || !txBefore.equals(txAfter);
      System.out.println("files around the read-only close(): statistics.json " + stBefore + " -> " + stAfter + "; last-tx-id.bin " + txBefore + " -> " + txAfter);
      final Process in = child("inspect", dir);
      final BufferedReader inr = new BufferedReader(new InputStreamReader(in.getInputStream()));
      final String line = until(in, inr, "inspect", "INSPECT");
      in.waitFor(120, TimeUnit.SECONDS);
      if (line == null)
        throw new IllegalStateException("inspect process printed nothing");
      final long count = Long.parseLong(line.replaceAll(".*INSPECT count=(\\d+).*", "$1"));
      final long scan = Long.parseLong(line.replaceAll(".*scan=(\\d+).*", "$1"));
      final boolean checkBad = line.contains("checkBad=true");
      final boolean mismatch = count != scan || scan != n + m;
      verdict = (mismatch || checkBad || filesChanged) ? "REPRODUCED" : "NOT-REPRODUCED";
      detail = "expected=" + (n + m) + " count(*)=" + count + " scan=" + scan + " check_errors=" + checkBad + " ro_close_changed_files=" + filesChanged;
    } catch (final Exception e) {
      detail = e.toString();
    }
    System.out.println("RESULT E06 " + verdict + " engine=" + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + ") jdk="
        + System.getProperty("java.version") + " " + detail);
    try {
      final Process ip = child("inproc", dir);
      final BufferedReader ipr = new BufferedReader(new InputStreamReader(ip.getInputStream()));
      until(ip, ipr, "inproc", "INPROC");
      ip.waitFor(60, TimeUnit.SECONDS);
    } catch (final Exception ignored) {
    }
    System.exit(verdict.equals("INCONCLUSIVE") ? 3 : 0);
  }
}
