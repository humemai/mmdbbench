import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Document;
import com.arcadedb.database.RID;
import com.arcadedb.database.Record;
import com.arcadedb.exception.NeedRetryException;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Schema;
import com.arcadedb.schema.TypeLSMVectorIndexBuilder;
import com.arcadedb.serializer.json.JSONObject;
import com.arcadedb.utility.Pair;

import java.io.File;
import java.io.PrintStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Engine-API replay of ArcadeData/arcadedb-python#409 (tests/test_vector_read_your_writes.py).
 *
 * A corpus of BASE vectors (dimension DIM) gets an LSM vector index (graph built now). WRITERS threads then insert PER_WRITER vectors
 * each, every insert in its own transaction retried on a NeedRetryException (what db.run_in_transaction(retries=60) does), and right
 * after each commit the SAME thread searches k=5 with efSearch=400 and expects the vector it just committed to be the first hit.
 * The search is the one the Python binding runs: every LSMVectorIndex under the TypeIndex answers findNeighborsFromVector(q, k, ef),
 * each hit is loaded by RID, the union is sorted by distance and cut to k.
 *
 * Usage: java -cp ... Repro [SCENARIOS] [--writers 4] [--per-writer 50] [--base 300] [--dim 8] [--k 5] [--ef 400] [--retries 60]
 *        [--mode threads|pool] [--pool 6] [--mutations N] [--no-graph-now] [--dir WORKDIR] [--totals FILE]
 * Exit code is always 0; the result is the printed TOTALS block (also written to --totals FILE).
 */
public class Repro {
  static int DIM = 8, BASE = 300, WRITERS = 4, PER_WRITER = 50, K = 5, EF = 400, RETRIES = 60, SCENARIOS = 200, POOL = 6;
  static int MUTATIONS = -1; // -1: engine default
  static boolean GRAPH_NOW = true, POOL_MODE = false;
  static String DIR = System.getProperty("java.io.tmpdir"), TOTALS = null;
  static final int DETAIL_PER_SCENARIO = 5, DETAIL_TOTAL = 60;

  static float[] vec(int i) {
    Random rnd = new Random(i);
    double[] v = new double[DIM];
    double n = 0;
    for (int d = 0; d < DIM; d++) {
      v[d] = rnd.nextDouble() * 2.0 - 1.0;
      n += v[d] * v[d];
    }
    n = Math.sqrt(n);
    if (n == 0) n = 1;
    float[] f = new float[DIM];
    for (int d = 0; d < DIM; d++) f[d] = (float) (v[d] / n);
    return f;
  }

  static boolean hasCause(Throwable t, Class<?> c) {
    for (int guard = 0; t != null && guard < 20; guard++, t = t.getCause()) if (c.isInstance(t)) return true;
    return false;
  }

  static String brief(Throwable t) {
    StringBuilder sb = new StringBuilder(t.getClass().getSimpleName()).append(": ").append(String.valueOf(t.getMessage()).replace('\n', ' '));
    if (sb.length() > 220) sb.setLength(220);
    Throwable c = t.getCause();
    if (c != null && c != t) sb.append(" <- ").append(c.getClass().getSimpleName()).append(": ").append(String.valueOf(c.getMessage()).replace('\n', ' '), 0, Math.min(120, String.valueOf(c.getMessage()).length()));
    return sb.toString();
  }

  static String top(Throwable t) {
    StringBuilder sb = new StringBuilder();
    StackTraceElement[] st = t.getStackTrace();
    for (int i = 0; i < Math.min(8, st.length); i++) sb.append("      at ").append(st[i]).append('\n');
    return sb.toString();
  }

  /** One committed insert, retried on a conflict. Returns the number of attempts used (1 = no retry). */
  static int insert(Database db, int i, Map<String, AtomicInteger> conflictKinds) throws Exception {
    for (int attempt = 0; ; attempt++) {
      try {
        db.begin();
        db.command("sql", "INSERT INTO Doc SET vid = ?, embedding = ?", i, vec(i));
        db.commit();
        return attempt + 1;
      } catch (Throwable e) {
        try {
          if (db.isTransactionActive()) db.rollback();
        } catch (Throwable ignore) {
          // best effort, as the binding does
        }
        if (attempt >= RETRIES || !hasCause(e, NeedRetryException.class)) throw e;
        conflictKinds.computeIfAbsent(e.getClass().getSimpleName(), x -> new AtomicInteger()).incrementAndGet();
        long wait = 5L * (attempt + 1);
        Throwable c = e;
        for (int g = 0; c != null && g < 20; g++, c = c.getCause())
          if (c instanceof NeedRetryException nre) wait = Math.max(wait, nre.getRetryAfterMs());
        Thread.sleep(wait);
      }
    }
  }

  /** The binding's search: per LSM sub-index findNeighborsFromVector, hits loaded by RID, merged by distance, cut to k. */
  static List<int[]> search(Database db, List<LSMVectorIndex> subs, float[] q) {
    List<Object[]> all = new ArrayList<>(); // {vid, distance}
    for (LSMVectorIndex lsm : subs) {
      List<Pair<RID, Float>> pairs = lsm.findNeighborsFromVector(q, K, EF);
      for (Pair<RID, Float> p : pairs) {
        Record r = db.lookupByRID(p.getFirst(), true);
        Object vid = ((Document) r.asDocument()).get("vid");
        all.add(new Object[] { ((Number) vid).intValue(), p.getSecond() });
      }
    }
    all.sort(Comparator.comparingDouble(o -> ((Float) o[1])));
    List<int[]> out = new ArrayList<>();
    for (int x = 0; x < Math.min(K, all.size()); x++) out.add(new int[] { (Integer) all.get(x)[0] });
    return out;
  }

  static String ids(List<int[]> hits) {
    StringBuilder sb = new StringBuilder("[");
    for (int x = 0; x < hits.size(); x++) sb.append(x == 0 ? "" : ",").append(hits.get(x)[0]);
    return sb.append(']').toString();
  }

  record Miss(int vid, String kind, int attempts, int seq, String hits, String reSearch, boolean inDb, int entries, String exc, long visibleMs) {
    String line() {
      return "  MISS vid=" + vid + " kind=" + kind + " attempts=" + attempts + " commitSeq=" + seq + " hits=" + hits + " reSearch=" + reSearch
          + " recordInDb=" + inDb + " indexEntries=" + entries + " visibleAfterMs=" + (visibleMs == -2 ? "n/a" : visibleMs < 0 ? "never(3s)" : visibleMs)
          + (exc == null ? "" : " exc=" + exc);
    }
  }

  static String delayBucket(long ms) {
    if (ms == -2) return "n/a";
    if (ms < 0) return "never(3s)";
    if (ms == 0) return "0:found by the 3 immediate re-searches";
    if (ms < 10) return "1-9ms";
    if (ms < 100) return "10-99ms";
    if (ms < 1000) return "100-999ms";
    return "1000ms+";
  }

  static final class Totals {
    int scenarios, scenariosWithMiss, scenariosWithAny, misses, notFirst, absent, exceptions, insertFailures, finalMisses, countBad, dropErrors, hung;
    int insertsRetried, missesAfterRetry, insertsClean, missesAfterClean, transient_, persistent;
    final Map<String, Integer> excKinds = new TreeMap<>();
    final Map<String, Integer> conflictKinds = new TreeMap<>();
    final Map<Integer, Integer> seqHist = new TreeMap<>();
    final Map<String, Integer> delayHist = new TreeMap<>();
    int detailPrinted;
    long ms;
  }

  public static void main(String[] args) {
    PrintStream out = System.out;
    Totals T = new Totals();
    try {
      for (int a = 0; a < args.length; a++) {
        String s = args[a];
        switch (s) {
          case "--writers" -> WRITERS = Integer.parseInt(args[++a]);
          case "--per-writer" -> PER_WRITER = Integer.parseInt(args[++a]);
          case "--base" -> BASE = Integer.parseInt(args[++a]);
          case "--dim" -> DIM = Integer.parseInt(args[++a]);
          case "--k" -> K = Integer.parseInt(args[++a]);
          case "--ef" -> EF = Integer.parseInt(args[++a]);
          case "--retries" -> RETRIES = Integer.parseInt(args[++a]);
          case "--mode" -> POOL_MODE = args[++a].equals("pool");
          case "--pool" -> POOL = Integer.parseInt(args[++a]);
          case "--mutations" -> MUTATIONS = Integer.parseInt(args[++a]);
          case "--no-graph-now" -> GRAPH_NOW = false;
          case "--dir" -> DIR = args[++a];
          case "--totals" -> TOTALS = args[++a];
          default -> SCENARIOS = Integer.parseInt(s);
        }
      }
      out.println("engine=" + Constants.getVersion() + " build=" + Constants.getBuildNumber() + " java=" + System.getProperty("java.version")
          + " cpus=" + Runtime.getRuntime().availableProcessors() + " maxHeapMB=" + Runtime.getRuntime().maxMemory() / (1 << 20));
      out.println("args: scenarios=" + SCENARIOS + " writers=" + WRITERS + " perWriter=" + PER_WRITER + " base=" + BASE + " dim=" + DIM + " k=" + K
          + " ef=" + EF + " retries=" + RETRIES + " mode=" + (POOL_MODE ? "pool(" + POOL + ")" : "threads") + " mutationsBeforeRebuild="
          + (MUTATIONS < 0 ? "default" : MUTATIONS) + " graphNow=" + GRAPH_NOW + " dir=" + DIR);
      out.flush();
      long t0 = System.currentTimeMillis();
      for (int sc = 1; sc <= SCENARIOS; sc++) {
        boolean ok = scenario(sc, out, T);
        if (!ok) break;
      }
      T.ms = System.currentTimeMillis() - t0;
    } catch (Throwable e) {
      out.println("HARNESS ERROR: " + brief(e));
      out.print(top(e));
    }
    StringBuilder sb = new StringBuilder();
    sb.append("TOTALS scenarios=").append(T.scenarios).append(" scenariosWithMiss=").append(T.scenariosWithMiss).append(" scenariosWithAnyProblem=")
        .append(T.scenariosWithAny).append(" misses=").append(T.misses).append(" (notFirst=").append(T.notFirst).append(" absent=").append(T.absent)
        .append(") searchExceptions=").append(T.exceptions).append(" ").append(T.excKinds).append(" insertFailures=").append(T.insertFailures)
        .append(" finalSweepMisses=").append(T.finalMisses).append(" countMismatch=").append(T.countBad).append(" dropErrors=").append(T.dropErrors)
        .append(" hung=").append(T.hung).append(" elapsedSec=").append(T.ms / 1000).append('\n');
    sb.append("  misses-by-retry: insertsThatRetried=").append(T.insertsRetried).append(" missedAmongThem=").append(T.missesAfterRetry)
        .append(" insertsWithoutRetry=").append(T.insertsClean).append(" missedAmongThem=").append(T.missesAfterClean).append(" conflictKinds=")
        .append(T.conflictKinds).append('\n');
    sb.append("  recheck: missesFoundByImmediateReSearch(transient)=").append(T.transient_).append(" missesStillMissingOnReSearch(persistent)=")
        .append(T.persistent).append('\n');
    sb.append("  commitSeq-histogram (bucket of 25 commits, count of misses): ").append(T.seqHist).append('\n');
    sb.append("  visibility-delay-histogram (time from the miss until the vector is found): ").append(T.delayHist).append('\n');
    out.print(sb);
    out.flush();
    if (TOTALS != null) {
      try {
        Files.writeString(Path.of(TOTALS), sb.toString());
      } catch (Throwable e) {
        out.println("could not write totals: " + e);
      }
    }
    out.println("DONE");
    out.flush();
    Runtime.getRuntime().halt(0); // exit code 0 always, skip shutdown hooks
  }

  /** Returns false when the scenario hung (the loop stops). */
  static boolean scenario(int sc, PrintStream out, Totals T) throws Throwable {
    long t0 = System.currentTimeMillis();
    Path dir = Files.createTempDirectory(Path.of(DIR), "repro409-");
    String dbPath = dir.resolve("read_your_writes").toString();
    DatabaseFactory factory = new DatabaseFactory(dbPath);
    Database db = factory.create();
    ConcurrentLinkedQueue<Miss> misses = new ConcurrentLinkedQueue<>();
    Map<String, AtomicInteger> conflictKinds = new ConcurrentHashMap<>();
    AtomicInteger notFirst = new AtomicInteger(), absent = new AtomicInteger(), exceptions = new AtomicInteger(), insertFailures = new AtomicInteger(),
        retried = new AtomicInteger(), clean = new AtomicInteger(), missRetried = new AtomicInteger(), missClean = new AtomicInteger(),
        seq = new AtomicInteger(), transientMiss = new AtomicInteger(), persistentMiss = new AtomicInteger();
    Map<String, AtomicInteger> excKinds = new ConcurrentHashMap<>();
    boolean hung = false;
    int finalMisses = 0;
    boolean countOk = false;
    ExecutorService pool = POOL_MODE ? Executors.newFixedThreadPool(POOL) : null;
    try {
      db.command("sql", "CREATE VERTEX TYPE Doc");
      db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
      db.begin();
      for (int i = 0; i < BASE; i++) db.command("sql", "INSERT INTO Doc SET vid = ?, embedding = ?", i, vec(i));
      db.commit();

      TypeLSMVectorIndexBuilder b = (TypeLSMVectorIndexBuilder) db.getSchema().buildTypeIndex("Doc", new String[] { "embedding" })
          .withType(Schema.INDEX_TYPE.LSM_VECTOR);
      b.withDimensions(DIM);
      b.withSimilarity("cosine");
      b.withMaxConnections(32);
      b.withBeamWidth(100);
      b.withQuantization("INT8");
      JSONObject meta = new JSONObject();
      meta.put("addHierarchy", true);
      if (MUTATIONS >= 0) meta.put("mutationsBeforeRebuild", MUTATIONS);
      b.withMetadata(meta);
      TypeIndex index = b.create();
      List<LSMVectorIndex> subs = new ArrayList<>();
      for (IndexInternal s : index.getSubIndexes()) if (s instanceof LSMVectorIndex l) subs.add(l);
      if (GRAPH_NOW) for (LSMVectorIndex l : subs) l.buildVectorGraphNow();

      Callable<Object>[] none = null;
      Thread[] ws = new Thread[WRITERS];
      for (int w = 0; w < WRITERS; w++) {
        final int n = w;
        ws[w] = new Thread(() -> {
          for (int step = 0; step < PER_WRITER; step++) {
            final int i = BASE + n * PER_WRITER + step;
            int attempts;
            int mySeq;
            try {
              attempts = call(pool, () -> insert(db, i, conflictKinds));
              mySeq = seq.incrementAndGet();
            } catch (Throwable e) {
              insertFailures.incrementAndGet();
              misses.add(new Miss(i, "INSERT_FAILED", -1, seq.get(), "-", "-", false, -1, brief(e), -2));
              continue;
            }
            if (attempts > 1) retried.incrementAndGet();
            else clean.incrementAndGet();
            float[] q = vec(i);
            String kind = null, hits = "-", exc = null;
            try {
              List<int[]> h = call(pool, () -> search(db, subs, q));
              hits = ids(h);
              if (h.isEmpty() || h.get(0)[0] != i) {
                boolean among = false;
                for (int[] x : h) if (x[0] == i) among = true;
                kind = among ? "NOT_FIRST" : "ABSENT";
              }
            } catch (Throwable e) {
              kind = "EXCEPTION";
              exc = brief(e) + (excKinds.containsKey(e.getClass().getSimpleName()) ? "" : "\n" + top(e));
              excKinds.computeIfAbsent(e.getClass().getSimpleName(), x -> new AtomicInteger()).incrementAndGet();
            }
            if (kind == null) continue;
            if (kind.equals("NOT_FIRST")) notFirst.incrementAndGet();
            else if (kind.equals("ABSENT")) absent.incrementAndGet();
            else exceptions.incrementAndGet();
            if (attempts > 1) missRetried.incrementAndGet();
            else missClean.incrementAndGet();
            // diagnostics: look again right away (three times), is the record in the database, how many entries does the index hold
            StringBuilder re = new StringBuilder();
            boolean found = false;
            for (int r = 0; r < 3; r++) {
              try {
                List<int[]> h2 = search(db, subs, q);
                boolean f = !h2.isEmpty() && h2.get(0)[0] == i;
                found |= f;
                re.append(f ? "found" : "missing").append(r < 2 ? "," : "");
              } catch (Throwable e) {
                re.append("exc(").append(e.getClass().getSimpleName()).append(r < 2 ? "),"  : ")");
              }
            }
            if (found) transientMiss.incrementAndGet();
            else persistentMiss.incrementAndGet();
            // how long until the vector becomes visible: poll every millisecond for up to 3 s (0 = one of the 3 immediate re-searches found it)
            long visibleMs = found ? 0 : -1;
            if (!found) {
              long tMiss = System.nanoTime();
              while (System.nanoTime() - tMiss < 3_000_000_000L) {
                try {
                  Thread.sleep(1);
                } catch (InterruptedException ie) {
                  break;
                }
                try {
                  List<int[]> h3 = search(db, subs, q);
                  if (!h3.isEmpty() && h3.get(0)[0] == i) {
                    visibleMs = Math.max(1, (System.nanoTime() - tMiss) / 1_000_000L);
                    break;
                  }
                } catch (Throwable ignore) {
                  // keep polling
                }
              }
            }
            boolean inDb = false;
            int entries = -1;
            try {
              try (ResultSet rs = db.query("sql", "SELECT vid FROM Doc WHERE vid = ?", i)) {
                inDb = rs.hasNext();
              }
              long c = 0;
              for (LSMVectorIndex l : subs) c += l.countEntries();
              entries = (int) c;
            } catch (Throwable ignore) {
              // diagnostics only
            }
            misses.add(new Miss(i, kind, attempts, mySeq, hits, re.toString(), inDb, entries, exc, visibleMs));
          }
        }, "writer-" + w);
        ws[w].start();
      }
      long deadline = System.currentTimeMillis() + 180_000;
      for (Thread w : ws) {
        w.join(Math.max(1, deadline - System.currentTimeMillis()));
        if (w.isAlive()) hung = true;
      }
      if (hung) {
        out.println("scenario " + sc + ": HUNG after 180 s, thread stacks follow");
        for (Thread w : ws) {
          if (!w.isAlive()) continue;
          out.println("  " + w.getName());
          for (StackTraceElement e : w.getStackTrace()) out.println("      at " + e);
        }
      } else {
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM Doc")) {
          Result r = rs.next();
          countOk = ((Number) r.getProperty("n")).intValue() == BASE + WRITERS * PER_WRITER;
        }
        for (int i = BASE; i < BASE + WRITERS * PER_WRITER; i++) {
          try {
            List<int[]> h = search(db, subs, vec(i));
            if (h.isEmpty() || h.get(0)[0] != i) finalMisses++;
          } catch (Throwable e) {
            finalMisses++;
          }
        }
      }
    } finally {
      if (pool != null) pool.shutdownNow();
    }

    int dropErr = 0;
    if (!hung) {
      try {
        db.drop();
      } catch (Throwable e) {
        dropErr++;
        try {
          db.close();
        } catch (Throwable ignore) {
          // ignore
        }
      }
      try {
        factory.close();
      } catch (Throwable ignore) {
        // ignore
      }
      deleteTree(dir.toFile());
    }

    int nm = misses.size();
    T.scenarios++;
    if (nm > 0) T.scenariosWithMiss++;
    if (nm > 0 || finalMisses > 0 || !countOk || dropErr > 0 || hung) T.scenariosWithAny++;
    T.misses += notFirst.get() + absent.get();
    T.notFirst += notFirst.get();
    T.absent += absent.get();
    T.exceptions += exceptions.get();
    T.insertFailures += insertFailures.get();
    T.finalMisses += finalMisses;
    if (!countOk && !hung) T.countBad++;
    T.dropErrors += dropErr;
    if (hung) T.hung++;
    T.insertsRetried += retried.get();
    T.missesAfterRetry += missRetried.get();
    T.insertsClean += clean.get();
    T.missesAfterClean += missClean.get();
    T.transient_ += transientMiss.get();
    T.persistent += persistentMiss.get();
    excKinds.forEach((k, v) -> T.excKinds.merge(k, v.get(), Integer::sum));
    conflictKinds.forEach((k, v) -> T.conflictKinds.merge(k, v.get(), Integer::sum));
    for (Miss m : misses) {
      T.seqHist.merge(m.seq() / 25 * 25, 1, Integer::sum);
      T.delayHist.merge(delayBucket(m.visibleMs()), 1, Integer::sum);
    }

    int conflicts = conflictKinds.values().stream().mapToInt(AtomicInteger::get).sum();
    out.println("scenario " + sc + "/" + SCENARIOS + ": misses=" + (notFirst.get() + absent.get()) + " (notFirst=" + notFirst.get() + " absent=" + absent.get()
        + ") searchExceptions=" + exceptions.get() + " insertFailures=" + insertFailures.get() + " conflictRetries=" + conflicts + " finalSweepMisses="
        + finalMisses + " count=" + (hung ? "?" : countOk ? "ok" : "BAD") + (dropErr > 0 ? " dropError" : "") + " ms=" + (System.currentTimeMillis() - t0));
    int shown = 0;
    for (Miss m : misses) {
      if (shown++ >= DETAIL_PER_SCENARIO || T.detailPrinted >= DETAIL_TOTAL) break;
      out.println(m.line());
      T.detailPrinted++;
    }
    out.flush();
    return !hung;
  }

  static <R> R call(ExecutorService pool, Callable<R> c) throws Throwable {
    if (pool == null) return c.call();
    try {
      return pool.submit(c).get();
    } catch (java.util.concurrent.ExecutionException e) {
      throw e.getCause() != null ? e.getCause() : e;
    }
  }

  static void deleteTree(File f) {
    File[] kids = f.listFiles();
    if (kids != null) for (File k : kids) deleteTree(k);
    f.delete();
  }
}
