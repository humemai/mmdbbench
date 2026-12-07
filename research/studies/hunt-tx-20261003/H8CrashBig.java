import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * H8: crash recovery. Child JVM runs T threads; each transaction inserts D{k, t, s}, increments counter C[t % 4], and
 * creates an edge between two random vertices of V; after commit() returns it appends "s" to its log file. The parent
 * SIGKILLs the child after a random delay, reopens, and checks: every logged transaction is present, at most one
 * unlogged one per thread, the counters equal the per-counter D counts, edges == D count, the indexes agree with a
 * scan, both edge sides agree. Rounds repeat on the same database. Mode "inproc" uses db.kill() instead.
 * args: db rounds threads [inproc]
 */
public class H8CrashBig {
  static int PAYLOAD = 0;
  static final int T_COUNTERS = 4, NV = 50;

  public static void main(String[] a) throws Exception {
    if (a.length > 0 && a[0].equals("child")) { PAYLOAD = Integer.parseInt(a[5]); child(a[1], Integer.parseInt(a[2]), Integer.parseInt(a[3]), a[4]); return; }
    String path = a[0];
    int rounds = Integer.parseInt(a[1]), threads = Integer.parseInt(a[2]);
    boolean inproc = a.length > 3 && a[3].equals("inproc");
    PAYLOAD = a.length > 4 ? Integer.parseInt(a[4]) : 0;
    String logDir = path + "-logs";
    DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE D");
    db.command("sql", "CREATE PROPERTY D.k LONG");
    db.command("sql", "CREATE INDEX ON D (k) UNIQUE");
    db.command("sql", "CREATE PROPERTY D.t INTEGER");
    db.command("sql", "CREATE INDEX ON D (t) NOTUNIQUE");
    db.command("sql", "CREATE DOCUMENT TYPE C");
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE EDGE TYPE E");
    db.transaction(() -> {
      for (int i = 0; i < T_COUNTERS; i++) db.newDocument("C").set("c", i).set("n", 0L).save();
      for (int i = 0; i < NV; i++) db.newVertex("V").set("i", i).save();
    });
    db.close();
    new File(logDir).mkdirs();
    Random rnd = new Random(42);
    int failedRounds = 0;
    System.out.println("engine " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version") + " rounds=" + rounds + " threads=" + threads + " mode=" + (inproc ? "db.kill()" : "SIGKILL child JVM") + " payload=" + PAYLOAD);
    for (int round = 0; round < rounds; round++) {
      long delay = 300 + rnd.nextInt(2500);
      if (inproc) {
        inprocRound(path, threads, round, logDir, delay);
      } else {
        List<String> cmd = new ArrayList<>();
        cmd.add(Paths.get(System.getProperty("java.home"), "bin", "java").toString());
        cmd.add("-Xmx2g");
        cmd.add("--add-modules=jdk.incubator.vector");
        cmd.add("--enable-native-access=ALL-UNNAMED");
        cmd.add("-cp");
        cmd.add(System.getProperty("java.class.path"));
        cmd.add("H8CrashBig");
        cmd.add("child"); cmd.add(path); cmd.add(String.valueOf(threads)); cmd.add(String.valueOf(round)); cmd.add(logDir); cmd.add(String.valueOf(PAYLOAD));
        Process p = new ProcessBuilder(cmd).redirectErrorStream(true).redirectOutput(new File(logDir + "/child-" + round + ".out")).start();
        // wait until the child has started committing, then kill it
        long t0 = System.currentTimeMillis();
        while (!new File(logDir + "/started-" + round).exists() && System.currentTimeMillis() - t0 < 60000) Thread.sleep(20);
        Thread.sleep(delay);
        p.destroyForcibly();
        p.waitFor(60, TimeUnit.SECONDS);
      }
      if (!verify(path, round, threads, logDir, delay)) failedRounds++;
    }
    System.out.println("RESULT rounds=" + rounds + " failed=" + failedRounds + (failedRounds == 0 ? " OK" : " FAIL"));
  }

  static void child(String path, int threads, int round, String logDir) throws Exception {
    Database db = new DatabaseFactory(path).open();
    work(db, threads, round, logDir, new AtomicBoolean());
  }

  static void work(Database db, int threads, int round, String logDir, AtomicBoolean stop) throws Exception {
    RID[] counters = new RID[T_COUNTERS];
    RID[] vs = new RID[NV];
    try (ResultSet rs = db.query("sql", "SELECT @rid AS r, c FROM C")) { while (rs.hasNext()) { Result r = rs.next(); counters[(Integer) r.getProperty("c")] = r.getProperty("r"); } }
    try (ResultSet rs = db.query("sql", "SELECT @rid AS r, i FROM V")) { while (rs.hasNext()) { Result r = rs.next(); vs[(Integer) r.getProperty("i")] = r.getProperty("r"); } }
    new File(logDir + "/started-" + round).createNewFile();
    ExecutorService ex = Executors.newFixedThreadPool(threads);
    for (int t = 0; t < threads; t++) {
      final int tid = t;
      ex.submit(() -> {
        try (FileOutputStream log = new FileOutputStream(logDir + "/r" + round + "-t" + tid + ".log", true)) {
          Random r = new Random(round * 1000L + tid);
          for (long s = 0; !stop.get(); s++) {
            final long seq = s;
            final long key = ((long) round << 40) | ((long) tid << 32) | seq;
            int x = r.nextInt(NV), y = r.nextInt(NV);
            try {
              db.transaction(() -> {
                db.newDocument("D").set("k", key).set("t", tid).set("r", round).set("s", seq).set("p", PAYLOAD > 0 ? "p".repeat(PAYLOAD) : "").save();
                MutableDocument c = db.lookupByRID(counters[tid % T_COUNTERS], true).asDocument().modify();
                c.set("n", c.getLong("n") + 1);
                c.save();
                db.lookupByRID(vs[x], true).asVertex().newEdge("E", vs[y], "k", key);
              }, false, 1000);
              log.write((seq + "\n").getBytes());
              log.flush();
            } catch (Throwable e) {
              if (stop.get()) return;
            }
          }
        } catch (IOException e) { }
      });
    }
    ex.shutdown();
    ex.awaitTermination(1, TimeUnit.HOURS);
  }

  static void inprocRound(String path, int threads, int round, String logDir, long delay) throws Exception {
    Database db = new DatabaseFactory(path).open();
    AtomicBoolean stop = new AtomicBoolean();
    Thread w = new Thread(() -> { try { work(db, threads, round, logDir, stop); } catch (Exception e) { } });
    w.start();
    long t0 = System.currentTimeMillis();
    while (!new File(logDir + "/started-" + round).exists() && System.currentTimeMillis() - t0 < 60000) Thread.sleep(20);
    Thread.sleep(delay);
    stop.set(true);
    ((DatabaseInternal) db).kill();
    w.join(60000);
    try { db.close(); } catch (Exception e) { }
  }

  static boolean verify(String path, int round, int threads, String logDir, long delay) throws Exception {
    DatabaseFactory f = new DatabaseFactory(path);
    Database db = f.open();
    List<String> problems = new ArrayList<>();
    // logged seqs per (round, thread)
    Map<String, Set<Long>> logged = new HashMap<>();
    for (int r = 0; r <= round; r++)
      for (int t = 0; t < threads; t++) {
        Set<Long> s = new HashSet<>();
        File lf = new File(logDir + "/r" + r + "-t" + t + ".log");
        if (lf.exists()) for (String line : Files.readAllLines(lf.toPath())) if (!line.isBlank()) s.add(Long.parseLong(line.trim()));
        logged.put(r + ":" + t, s);
      }
    Map<String, Set<Long>> stored = new HashMap<>();
    long dCount = 0;
    long[] perCounter = new long[T_COUNTERS];
    Iterator<? extends Identifiable> it = db.iterateType("D", true);
    Set<Long> keys = new HashSet<>();
    while (it.hasNext()) {
      Document d = it.next().asDocument();
      stored.computeIfAbsent(d.getInteger("r") + ":" + d.getInteger("t"), z -> new HashSet<>()).add(d.getLong("s"));
      perCounter[d.getInteger("t") % T_COUNTERS]++;
      dCount++;
      if (!keys.add(d.getLong("k"))) problems.add("duplicate k " + d.getLong("k"));
      if (d.getString("p").length() != PAYLOAD) problems.add("payload length " + d.getString("p").length());
    }
    long lostCommitted = 0, unlogged = 0;
    for (Map.Entry<String, Set<Long>> e : logged.entrySet()) {
      Set<Long> st = stored.getOrDefault(e.getKey(), Set.of());
      for (Long s : e.getValue()) if (!st.contains(s)) lostCommitted++;
      long extra = st.stream().filter(s -> !e.getValue().contains(s)).count();
      if (extra > 1) problems.add(e.getKey() + " has " + extra + " unlogged transactions");
      unlogged += extra;
    }
    if (lostCommitted > 0) problems.add("logged-but-missing transactions: " + lostCommitted);
    // counters
    try (ResultSet rs = db.query("sql", "SELECT c, n FROM C")) {
      while (rs.hasNext()) { Result r = rs.next(); int c = r.getProperty("c"); long n = ((Number) r.getProperty("n")).longValue(); if (n != perCounter[c]) problems.add("counter " + c + " n=" + n + " but D count=" + perCounter[c]); }
    }
    long eCount = db.countType("E", true), eScan = 0;
    it = db.iterateType("E", true);
    Set<Long> edgeKeys = new HashSet<>();
    while (it.hasNext()) { Edge e = it.next().asEdge(); eScan++; edgeKeys.add(e.getLong("k")); }
    if (eScan != dCount || eCount != dCount) problems.add("edges scan=" + eScan + " countType=" + eCount + " D=" + dCount);
    if (!edgeKeys.equals(keys)) problems.add("edge keys differ from D keys");
    long outSum = 0, inSum = 0, outCnt = 0, inCnt = 0;
    it = db.iterateType("V", true);
    while (it.hasNext()) {
      Vertex v = it.next().asVertex();
      for (Edge e : v.getEdges(Vertex.DIRECTION.OUT, "E")) { outSum++; if (!e.getOut().getIdentity().equals(v.getIdentity())) problems.add("bad out edge"); }
      for (Edge e : v.getEdges(Vertex.DIRECTION.IN, "E")) { inSum++; if (!e.getIn().getIdentity().equals(v.getIdentity())) problems.add("bad in edge"); }
      outCnt += v.countEdges(Vertex.DIRECTION.OUT, "E");
      inCnt += v.countEdges(Vertex.DIRECTION.IN, "E");
    }
    if (outSum != dCount || inSum != dCount || outCnt != dCount || inCnt != dCount) problems.add("edge lists out=" + outSum + " in=" + inSum + " countOut=" + outCnt + " countIn=" + inCnt + " D=" + dCount);
    long dct = db.countType("D", true), sqlc;
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM D")) { sqlc = ((Number) rs.next().getProperty("c")).longValue(); }
    if (dct != dCount || sqlc != dCount) problems.add("D countType=" + dct + " sql=" + sqlc + " scan=" + dCount);
    // index agrees with scan: every key found once, total index entries over t equals scan
    long idxMiss = 0;
    for (Long k : keys) { IndexCursor c = db.lookupByKey("D", "k", k); int n = 0; while (c.hasNext()) { c.next(); n++; } if (n != 1) idxMiss++; }
    if (idxMiss > 0) problems.add("unique index misses " + idxMiss + " keys");
    long byT = 0;
    for (int t = 0; t < threads; t++) { IndexCursor c = db.lookupByKey("D", "t", t); while (c.hasNext()) { c.next(); byT++; } }
    if (byT != dCount) problems.add("NOTUNIQUE index entries over t=" + byT + " scan=" + dCount);
    long totalLogged = logged.values().stream().mapToLong(Set::size).sum();
    System.out.println("round " + round + " (killed after " + delay + " ms): D=" + dCount + " logged=" + totalLogged + " unlogged-present=" + unlogged + " edges=" + eScan
        + (problems.isEmpty() ? " OK" : " PROBLEMS " + problems.subList(0, Math.min(8, problems.size()))));
    db.close();
    return problems.isEmpty();
  }
}
