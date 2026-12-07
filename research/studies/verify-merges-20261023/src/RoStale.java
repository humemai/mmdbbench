// verify-10572: RoStale.java of #10507 verbatim except the files-rewritten list, which here also reports files ADDED and REMOVED by the READ_ONLY close() (the original only looked at files still present after it).
// REMOVE WHEN: the draft issue-readonly-close-stale-stats.md is filed or dropped. RoStale: a database opened READ_ONLY in one JVM, a second JVM opens it READ_WRITE, commits 500 more
// records and closes; then the READ_ONLY JVM closes. Orchestrator (no mode argument) spawns the child JVMs (same java, same class path), so it needs one command: java -cp 'lib/*' RoStale.java DIR
import com.arcadedb.database.*;
import com.arcadedb.engine.ComponentFile;
import com.arcadedb.query.sql.executor.*;
import java.io.*;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.stream.*;

public class RoStale {
  // ---------------------------------------------------------------- children
  static Database db;
  static long scalar(String sql) { try (ResultSet rs = db.query("sql", sql)) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  static long scan() { long c = 0; var it = db.iterateType("A", true); while (it.hasNext()) { it.next(); c++; } return c; }
  static String line(String s) { return s; }
  static void child(String mode, String dir, String arg) throws Exception {
    BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
    if (mode.equals("create")) {
      DatabaseFactory f = new DatabaseFactory(dir); db = f.create(); db.command("sql", "CREATE DOCUMENT TYPE A");
      db.transaction(() -> { for (int i = 0; i < 1000; i++) db.command("sql", "INSERT INTO A SET id = ?", i); }); db.close(); System.out.println("OK created"); return;
    }
    if (mode.equals("inspect")) {   // arg = "fix" or "check": count(*), scan, CHECK DATABASE [FIX], close, reopen, same again
      for (int round = 1; round <= 2; round++) {
        db = new DatabaseFactory(dir).open(); String c1 = "count(*)=" + scalar("SELECT count(*) AS c FROM A") + " countType=" + db.countType("A", true) + " scan=" + scan() + " maxId=" + scalar("SELECT max(id) AS c FROM A");
        String chk; try (ResultSet rs = db.command("sql", arg.equals("fix") ? "CHECK DATABASE FIX" : "CHECK DATABASE")) { Result r = rs.next(); chk = "totalErrors=" + r.getProperty("totalErrors") + " autoFix=" + r.getProperty("autoFix") + " warnings=" + r.getProperty("warnings"); }
        String c2 = "count(*)=" + scalar("SELECT count(*) AS c FROM A"); db.close();
        System.out.println("OK round" + round + " | " + c1 + " | check: " + chk + " | after check: " + c2);
      }
      return;
    }
    try { db = new DatabaseFactory(dir).open(mode.equals("ro") ? ComponentFile.MODE.READ_ONLY : ComponentFile.MODE.READ_WRITE); }
    catch (Throwable e) { System.out.println("FAILED " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace("\n", " ")); return; }
    System.out.println("OPENED count=" + scalar("SELECT count(*) AS c FROM A") + " scan=" + scan());
    String l;
    while ((l = in.readLine()) != null) {
      String[] c = l.split(" ");
      if (c[0].equals("count")) System.out.println("COUNT count(*)=" + scalar("SELECT count(*) AS c FROM A") + " scan=" + scan());
      else if (c[0].equals("add")) { long base = scan(); int n = Integer.parseInt(c[1]); db.transaction(() -> { for (int i = 0; i < n; i++) db.command("sql", "INSERT INTO A SET id = ?", base + i); }); System.out.println("ADDED total=" + scan()); }
      else if (c[0].equals("close")) { db.close(); System.out.println("CLOSED"); }
      else if (c[0].equals("quit")) { try { if (db.isOpen()) db.close(); } catch (Throwable e) { } return; }
    }
  }
  // ---------------------------------------------------------------- orchestrator
  static class Kid {
    Process p; BufferedReader r; PrintWriter w;
    Kid(String mode, String dir, String arg) throws Exception {
      List<String> cmd = new ArrayList<>(List.of(Path.of(System.getProperty("java.home"), "bin", "java").toString()));
      cmd.addAll(java.lang.management.ManagementFactory.getRuntimeMXBean().getInputArguments());
      cmd.addAll(List.of("-cp", System.getProperty("java.class.path"), Arrays.stream(System.getProperty("sun.java.command").split(" ")).filter(x -> x.endsWith(".java")).findFirst().get(), dir, mode, arg));
      p = new ProcessBuilder(cmd).redirectError(ProcessBuilder.Redirect.INHERIT).start(); r = new BufferedReader(new InputStreamReader(p.getInputStream())); w = new PrintWriter(p.getOutputStream(), true);
    }
    String read(String... prefixes) throws Exception { String l; while ((l = r.readLine()) != null) for (String x : prefixes) if (l.startsWith(x)) return l; return "EOF"; }
    String ask(String cmd, String... prefixes) throws Exception { w.println(cmd); return read(prefixes); }
    void quit() throws Exception { w.println("quit"); p.waitFor(); }
  }
  static String md5(Path f) throws Exception { return String.format("%032x", new java.math.BigInteger(1, MessageDigest.getInstance("MD5").digest(Files.readAllBytes(f)))).substring(0, 8); }
  static Map<String, String[]> snap(Path d) throws Exception {
    Map<String, String[]> m = new TreeMap<>();
    try (Stream<Path> s = Files.list(d)) { for (Path f : s.filter(Files::isRegularFile).toList()) m.put(f.getFileName().toString(), new String[] {"" + Files.size(f), "" + Files.getLastModifiedTime(f).toMillis(), md5(f)}); }
    return m;
  }
  static String lastTx(Path d) throws Exception { Path f = d.resolve("last-tx-id.bin"); try (DataInputStream i = new DataInputStream(Files.newInputStream(f))) { return "" + i.readLong(); } catch (Exception e) { return "-"; } }
  static void copy(Path a, Path b) throws Exception { try (Stream<Path> s = Files.walk(a)) { for (Path f : s.toList()) { Path t = b.resolve(a.relativize(f)); if (Files.isDirectory(f)) Files.createDirectories(t); else Files.copy(f, t); } } }
  static void res(String s) { System.out.println("RESULT " + s); }
  static void scenario(String base, String name, String order) throws Exception {
    Path dir = Path.of(base + "-" + name); String d = dir.toString();
    Kid c = new Kid("create", d, ""); c.read("OK"); c.p.waitFor();
    Kid ro = new Kid("ro", d, ""); String o1 = ro.read("OPENED", "FAILED");
    Kid rw = null; String o2 = "-", add = "-", roSees = "-"; Map<String, String[]> before, after; String ltBefore, ltAfter;
    if (!order.equals("none")) {
      rw = new Kid("rw", d, ""); o2 = rw.read("OPENED", "FAILED"); add = rw.ask("add 500", "ADDED"); roSees = ro.ask("count", "COUNT");
      if (order.equals("rw_closes_then_ro_closes")) { rw.ask("close", "CLOSED"); rw.quit(); } }
    Thread.sleep(1100); before = snap(dir); ltBefore = lastTx(dir);
    ro.ask("close", "CLOSED"); after = snap(dir); ltAfter = lastTx(dir); ro.quit();
    if (rw != null && order.equals("ro_closes_then_rw_closes")) { rw.ask("close", "CLOSED"); rw.quit(); }
    java.util.Set<String> all = new TreeSet<>(before.keySet()); all.addAll(after.keySet());
    String rewritten = all.stream().filter(k -> !Arrays.equals(before.get(k), after.get(k))).map(k -> before.get(k) == null ? k + " (ADDED)" : after.get(k) == null ? k + " (REMOVED)" : k + " (size " + before.get(k)[0] + " -> " + after.get(k)[0] + ", mtime changed " + !before.get(k)[1].equals(after.get(k)[1]) + ", md5 changed " + !before.get(k)[2].equals(after.get(k)[2]) + ")").collect(Collectors.joining("; "));
    res("scenario " + name + " | ro open: " + o1 + " | rw open while ro open: " + o2 + " | " + add + " | open ro handle says: " + roSees + " | files rewritten by ro close(): " + (rewritten.isEmpty() ? "none" : rewritten) + " | last-tx-id.bin " + ltBefore + " -> " + ltAfter);
    Path chk = Path.of(base + "-" + name + "-check"), fix = Path.of(base + "-" + name + "-fix"); copy(dir, chk); copy(dir, fix);
    for (String[] x : new String[][] {{"check", chk.toString()}, {"fix", fix.toString()}}) { Kid k = new Kid("inspect", x[1], x[0]); String l; int n = 0; while (n < 2 && (l = k.r.readLine()) != null) if (l.startsWith("OK")) { res(name + " | " + x[0] + " | " + l.substring(3)); n++; } k.p.waitFor(); }
  }
  public static void main(String[] a) throws Exception {
    if (a.length >= 3) { child(a[1], a[0], a[2]); return; }
    res("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    String base = a[0];
    scenario(base, "control_no_writer", "none");
    scenario(base, "rw_closes_then_ro_closes", "rw_closes_then_ro_closes");
    scenario(base, "ro_closes_then_rw_closes", "ro_closes_then_rw_closes");
    // opposite open order: read-write first, read-only second
    Path dir = Path.of(base + "-rwfirst"); Kid c = new Kid("create", dir.toString(), ""); c.read("OK"); c.p.waitFor();
    Kid rw = new Kid("rw", dir.toString(), ""); String o2 = rw.read("OPENED", "FAILED"); Kid ro = new Kid("ro", dir.toString(), ""); String o1 = ro.read("OPENED", "FAILED");
    res("scenario rw_first_then_ro | rw open: " + o2 + " | ro open while rw open: " + o1); rw.quit(); ro.p.waitFor();
  }
}
