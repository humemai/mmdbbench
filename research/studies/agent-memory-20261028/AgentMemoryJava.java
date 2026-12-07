// REMOVE WHEN: the agent-memory-20261028 study (README.md here) is reported or dropped.
// AgentMemoryJava: the agent-memory workload of am.py (`am.py run`) through the ENGINE API only, no Python and no bindings: the `java-default` arm (README amendment 2026-10-30, second).
// Same prebuilt database (a COPY, opened read-write), same data files, same SQL statements, same turn structure, same RESULT names and units, so score.py reads it like any other arm.
//   java -Xmx4g <flags of run_java.sh> -cp '<jars>:<classes>' AgentMemoryJava run UNIT ARM DBDIR        (UNIT = n<N0>, e.g. n10000; ARM is only a label, the engine settings are the defaults)
// Env (as am.py): AM_PREP (the prep data dir), AM_T, AM_EXT, AM_POLL, AM_QPT, AM_EF, AM_WALLCAP, AM_INSBASE, AM_ENGINE_BUILD (the build number of SQL version() must start with it).
// One turn = ONE `INSERT INTO Memory SET id = ?, embedding = ?` in its own transaction (begin, command, commit: timed together as the Python `with db.transaction(): db.command(...)`), then QPT queries
// `SELECT id FROM (SELECT expand(vectorNeighbors('Memory[embedding]', ?, 10, { efSearch: EF })))` with the vector bound as a float[] parameter, each timed over db.query + reading the `id` of every row
// (the Python `ask()`: query + to_list + int(r["id"])). Query 0 asks for the vector just inserted (read-your-writes), queries 1..QPT-1 come from the fixed set by plan.npy. The vectors are float[] rows
// copied from the .npy files BEFORE the timer of each call (the Python f32() conversion is also outside the timers). Rebuild detection: LSMVectorIndex.getStats() every POLL turns, outside the timers.
// Differences from am.py that cannot be avoided (README amendment): no ALTER DATABASE (the arm has no engine setting), no explicit-build arm, `rss_mb` is this process (VmHWM), `cpu_s` is the process CPU time
// of the OperatingSystemMXBean (user + system, all threads) instead of time.process_time().
import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.index.Index;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.IOException;
import java.io.InputStream;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.nio.IntBuffer;
import java.nio.LongBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

public class AgentMemoryJava {
  static final int DIM = 768;
  static final String INS = "INSERT INTO Memory SET id = ?, embedding = ?";
  static final String[] KEYS = { "par=arcadedb.vectorIndex.graphBuildParallelism", "ratio=arcadedb.vectorIndex.rebuildGraphRatio",
      "delta=arcadedb.vectorIndex.maxDeltaScanRatio", "maxp=arcadedb.vectorIndex.maxPendingMutations" };

  // ---------------------------------------------------------------- npy / npz (little-endian float32, int32, int64 only)
  static final class Npy {
    final int rows, cols;
    final ByteBuffer data;   // positioned at the first element, little-endian

    Npy(final ByteBuffer whole) {
      final ByteBuffer b = whole.duplicate().order(ByteOrder.LITTLE_ENDIAN);
      final byte[] magic = new byte[6];
      b.get(magic);
      if ((magic[0] & 0xff) != 0x93 || magic[1] != 'N')
        throw new IllegalStateException("not an npy file");
      final int major = b.get();
      b.get();
      final int hlen = major == 1 ? (b.getShort() & 0xffff) : b.getInt();
      final byte[] h = new byte[hlen];
      b.get(h);
      final String header = new String(h, StandardCharsets.US_ASCII);
      if (header.contains("'fortran_order': True"))
        throw new IllegalStateException("fortran order not supported: " + header);
      final Matcher m = Pattern.compile("'shape': \\((\\d+),?\\s*(\\d*)\\)").matcher(header);
      if (!m.find())
        throw new IllegalStateException("no shape in npy header: " + header);
      rows = Integer.parseInt(m.group(1));
      cols = m.group(2).isEmpty() ? 1 : Integer.parseInt(m.group(2));
      descr = header;
      data = b.slice().order(ByteOrder.LITTLE_ENDIAN);
    }

    final String descr;

    FloatBuffer f32() {
      if (!descr.contains("'<f4'"))
        throw new IllegalStateException("want <f4: " + descr);
      return data.asFloatBuffer();
    }

    IntBuffer i32() {
      if (!descr.contains("'<i4'"))
        throw new IllegalStateException("want <i4: " + descr);
      return data.asIntBuffer();
    }

    LongBuffer i64() {
      if (!descr.contains("'<i8'"))
        throw new IllegalStateException("want <i8: " + descr);
      return data.asLongBuffer();
    }
  }

  static Npy mapNpy(final Path p) throws IOException {
    try (FileChannel ch = FileChannel.open(p, StandardOpenOption.READ)) {
      return new Npy(ch.map(FileChannel.MapMode.READ_ONLY, 0, ch.size()));
    }
  }

  static Npy zipNpy(final Path zip, final String entry) throws IOException {
    try (ZipFile z = new ZipFile(zip.toFile())) {
      final ZipEntry e = z.getEntry(entry);
      if (e == null)
        throw new IllegalStateException(entry + " not in " + zip);
      try (InputStream in = z.getInputStream(e)) {
        return new Npy(ByteBuffer.wrap(in.readAllBytes()));
      }
    }
  }

  // ---------------------------------------------------------------- helpers
  static String env(final String k, final String d) {
    final String v = System.getenv(k);
    return v == null || v.isEmpty() ? d : v;
  }

  static long g(final Map<String, Long> m, final String k) {
    final Long v = m.get(k);
    return v == null ? 0L : v;
  }

  static double pc(final double[] a, final int n, final double q) {   // numpy.percentile, linear interpolation, NaN-free input of length n
    if (n == 0)
      return Double.NaN;
    final double[] s = Arrays.copyOf(a, n);
    Arrays.sort(s);
    final double pos = (n - 1) * q / 100.0;
    final int lo = (int) Math.floor(pos), hi = Math.min(lo + 1, n - 1);
    return s[lo] + (s[hi] - s[lo]) * (pos - lo);
  }

  static void result(final String name, final double v, final String unit) {
    System.out.println("RESULT " + name + " " + String.format(Locale.ROOT, "%.6g", v) + " " + unit);
  }

  static LSMVectorIndex lsm(final Database db) {
    final Index idx = db.getSchema().getIndexByName("Memory[embedding]");
    final Index[] subs = ((TypeIndex) idx).getIndexesOnBuckets();
    if (subs.length != 1)
      throw new IllegalStateException("expected one bucket index, got " + subs.length);
    return (LSMVectorIndex) subs[0];
  }

  static String versionString(final Database db) {
    try (ResultSet rs = db.query("sql", "SELECT version() AS v")) {
      final Object v = rs.next().getProperty("v");
      return String.valueOf(v);
    }
  }

  static Map<String, String> settings(final Database db) {
    final Map<String, String> by = new HashMap<>();
    try (ResultSet rs = db.query("sql", "SELECT settings FROM schema:database")) {
      final Object s = rs.next().getProperty("settings");
      if (s instanceof Iterable<?> it)
        for (final Object e : it) {
          Object k = null, v = null;
          if (e instanceof Map<?, ?> mp) {
            k = mp.get("key");
            v = mp.get("value");
          } else if (e instanceof Result rr) {
            k = rr.getProperty("key");
            v = rr.getProperty("value");
          }
          if (k != null)
            by.put(String.valueOf(k), String.valueOf(v));
        }
    }
    return by;
  }

  static void die(final String msg) {
    System.out.println(msg);
    System.out.flush();
    Runtime.getRuntime().halt(1);
  }

  static List<Long> ask(final Database db, final String qsql, final float[] v) {
    final List<Long> ids = new ArrayList<>(10);
    try (ResultSet rs = db.query("sql", qsql, new Object[] { v })) {
      while (rs.hasNext()) {
        final Object o = rs.next().getProperty("id");
        ids.add(((Number) o).longValue());
      }
    }
    return ids;
  }

  static long peakRssKb() {
    try {
      for (final String line : Files.readAllLines(Paths.get("/proc/self/status")))
        if (line.startsWith("VmHWM:"))
          return Long.parseLong(line.replaceAll("[^0-9]", ""));
    } catch (final IOException | RuntimeException e) {
      // fall through
    }
    return -1;
  }

  // ---------------------------------------------------------------- run
  public static void main(final String[] argv) throws Exception {
    if (argv.length != 4 || !argv[0].equals("run"))
      throw new IllegalArgumentException("usage: AgentMemoryJava run UNIT ARM DBDIR");
    final String unit = argv[1], arm = argv[2], dbdir = argv[3];
    final int n0 = Integer.parseInt(unit.substring(1));
    final String prep = env("AM_PREP", "/data");
    final int T = Integer.parseInt(env("AM_T", "3000")), ext = Integer.parseInt(env("AM_EXT", "0")), poll = Integer.parseInt(env("AM_POLL", "10"));
    final int qpt = Integer.parseInt(env("AM_QPT", "4")), ef = Integer.parseInt(env("AM_EF", "100"));
    final double wallcap = Double.parseDouble(env("AM_WALLCAP", "5400"));
    final int insbase = Integer.parseInt(env("AM_INSBASE", "100000"));
    final String want = env("AM_ENGINE_BUILD", "");
    final String qsql = "SELECT id FROM (SELECT expand(vectorNeighbors('Memory[embedding]', ?, 10, { efSearch: " + ef + " })))";

    // the JVM that runs: the flags are an input of the arm (run_java.sh), so read them back
    final String compact;
    String c = "unknown";
    try {
      c = String.valueOf(ManagementFactory.getPlatformMXBean(com.sun.management.HotSpotDiagnosticMXBean.class).getVMOption("UseCompactObjectHeaders").getValue());
    } catch (final RuntimeException e) {
      // keep "unknown"
    }
    compact = c;
    final Runtime rt = Runtime.getRuntime();

    try (DatabaseFactory factory = new DatabaseFactory(dbdir)) {
      final Database db = factory.open();
      final String vstr = versionString(db);
      final Matcher bm = Pattern.compile("\\(build ([^/)]*)/").matcher(vstr);
      final String build = bm.find() ? bm.group(1).trim() : "";
      if (!want.isEmpty() && !build.startsWith(want))
        die("CHECK FAIL ENGINE build '" + build + "' != " + want + " (version() = " + vstr + ")");
      final Map<String, String> by = settings(db);
      final Map<String, String> sif = new HashMap<>();
      for (final String kv : KEYS)
        sif.put(kv.substring(0, kv.indexOf('=')), by.get(kv.substring(kv.indexOf('=') + 1)));
      System.out.println("\nINFO wheel none pkg java-engine-api engine_build " + build + " engine_version " + vstr + " constants_version " + Constants.getVersion() + " java " + System.getProperty("java.version")
          + " vm " + System.getProperty("java.vm.name") + " unit " + unit + " arm " + arm + " cfg {} heap_max_mb " + (rt.maxMemory() >> 20) + " cpus_seen " + rt.availableProcessors() + " compact_headers " + compact
          + " T " + T + " ext " + ext + " poll " + poll + " qpt " + qpt + " ef " + ef);
      System.out.println("INFO jvm args " + ManagementFactory.getRuntimeMXBean().getInputArguments());
      System.out.println("INFO config in force (java, read back through SQL): graphBuildParallelism " + sif.get("par") + " (0 = auto = cores - 1) rebuildGraphRatio " + sif.get("ratio") + " maxDeltaScanRatio " + sif.get("delta")
          + " maxPendingMutations " + sif.get("maxp"));
      final List<String> bad = new ArrayList<>();
      if (!compact.equals("true"))
        bad.add("UseCompactObjectHeaders is " + compact + ", the Python JVM runs with it");

      final int NT = T + ext;
      final Npy insN = mapNpy(Paths.get(prep, "ins768.npy")), planN = mapNpy(Paths.get(prep, "plan.npy")), qsetN = mapNpy(Paths.get(prep, "qset.npy")), isimN = mapNpy(Paths.get(prep, "ins_sims.npy"));
      final Npy preIds = zipNpy(Paths.get(prep, "pre_top_" + n0 + ".npz"), "ids.npy"), preSims = zipNpy(Paths.get(prep, "pre_top_" + n0 + ".npz"), "sims.npy");
      final FloatBuffer ins = insN.f32(), qset = qsetN.f32(), isims = isimN.f32(), psims = preSims.f32();
      final IntBuffer plan = planN.i32();
      final LongBuffer pids = preIds.i64();
      if (insN.cols != DIM || qsetN.cols != DIM || insN.rows < NT || planN.rows < NT || planN.cols < qpt - 1)
        die("CHECK FAIL data shorter than T + EXT or wrong shape (ins " + insN.rows + "x" + insN.cols + ", plan " + planN.rows + "x" + planN.cols + ", qset " + qsetN.rows + "x" + qsetN.cols + ")");
      final int qs = qsetN.rows, isimCols = isimN.cols;

      final LSMVectorIndex idx = lsm(db);
      idx.warmUp();
      Map<String, Long> s0 = idx.getStats();
      final long baseCnt = g(s0, "graphRebuildCount");
      final long floor = g(s0, "mutationsThreshold");
      final double ratio = Double.parseDouble(sif.get("ratio") == null ? "0" : sif.get("ratio"));
      final long maxp = (long) Double.parseDouble(sif.get("maxp") == null ? "0" : sif.get("maxp"));
      final long wantThr;
      if (ratio > 0) {
        final long scaled = (long) (n0 * ratio);
        wantThr = Math.max(floor, maxp > 0 ? Math.min(scaled, maxp) : scaled);
      } else
        wantThr = floor;
      final long gotThr = s0.containsKey("effectiveMutationsThreshold") ? s0.get("effectiveMutationsThreshold") : -1;
      System.out.println("INFO stats at open " + s0);
      System.out.println("INFO effective rebuild threshold " + gotThr + ", expected " + wantThr + " (floor " + floor + ", ratio " + ratio + ", ceiling " + maxp + ")");
      if (Math.abs(gotThr - wantThr) > Math.max(2, 0.01 * wantThr))
        bad.add("effective threshold " + gotThr + " != expected " + wantThr);
      if (g(s0, "totalVectors") < n0)
        bad.add("index holds " + g(s0, "totalVectors") + " < " + n0 + " vectors");
      if (!bad.isEmpty()) {
        for (final String b : bad)
          System.out.println("CHECK FAIL SETTING " + b);
        System.out.flush();
        Runtime.getRuntime().halt(1);
      }

      for (int i = 0; i < 200; i++) {     // untimed warm-up of the query path (JIT), not part of any figure
        final float[] w = new float[DIM];
        qset.get((i % qs) * DIM, w);
        ask(db, qsql, w);
      }

      final double[][] qlat = new double[NT][qpt];
      for (final double[] r : qlat)
        Arrays.fill(r, Double.NaN);
      final double[] inslat = new double[NT];
      Arrays.fill(inslat, Double.NaN);
      final boolean[] inrb = new boolean[NT];
      final List<Long>[][] ret = newRet(NT, qpt - 1);
      final List<double[]> series = new ArrayList<>();   // t, wall, cpu, state, count, delta, muts
      final List<Double> pollsMs = new ArrayList<>();
      int miss = 0, shortReads = 0, t = 0;
      long state = 0;
      boolean capped = false;
      final com.sun.management.OperatingSystemMXBean os = (com.sun.management.OperatingSystemMXBean) ManagementFactory.getOperatingSystemMXBean();
      final long cpu0 = os.getProcessCpuTime();
      final long w0 = System.nanoTime();
      while (true) {
        if (t >= T && state == 0)
          break;
        if (t >= NT || (System.nanoTime() - w0) / 1e9 > wallcap) {
          capped = true;
          break;
        }
        if (t % poll == 0 || t >= T) {
          final long p0 = System.nanoTime();
          final Map<String, Long> st = idx.getStats();
          pollsMs.add((System.nanoTime() - p0) / 1e6);
          state = g(st, "asyncRebuildInProgress");
          series.add(new double[] { t, (System.nanoTime() - w0) / 1e9, (os.getProcessCpuTime() - cpu0) / 1e9, state, g(st, "graphRebuildCount"), g(st, "deltaVectorsCount"), g(st, "mutationsSinceRebuild") });
        }
        inrb[t] = state != 0;
        final float[] jv = new float[DIM];
        ins.get(t * DIM, jv);
        final float[][] jq = new float[qpt - 1][DIM];
        for (int j = 0; j < qpt - 1; j++)
          qset.get(plan.get(t * planN.cols + j) * DIM, jq[j]);
        final Long gid = (long) insbase + t;
        long a = System.nanoTime();
        db.begin();
        try (ResultSet ignored = db.command("sql", INS, new Object[] { gid, jv })) {
          // the INSERT result is not read, as in the Python arm
        }
        db.commit();
        inslat[t] = (System.nanoTime() - a) / 1e6;
        a = System.nanoTime();
        List<Long> ids = ask(db, qsql, jv);
        qlat[t][0] = (System.nanoTime() - a) / 1e6;
        if (!ids.contains(gid))
          miss++;
        if (ids.size() < 10)
          shortReads++;
        for (int j = 0; j < qpt - 1; j++) {
          a = System.nanoTime();
          ids = ask(db, qsql, jq[j]);
          qlat[t][j + 1] = (System.nanoTime() - a) / 1e6;
          ret[t][j] = ids;
          if (ids.size() < 10)
            shortReads++;
        }
        t++;
      }
      final double loopWall = (System.nanoTime() - w0) / 1e9, cpu = (os.getProcessCpuTime() - cpu0) / 1e9;
      final int nturn = t;
      final Map<String, Long> fin = idx.getStats();
      final double rssMb = peakRssKb() / 1024.0;
      final long finalCnt = g(fin, "graphRebuildCount");

      // ---- after the loop (untimed): rebuild windows from the polls, recall against the exact truth of the live set
      final List<double[]> wins = new ArrayList<>();   // turn_from, turn_to, seconds, cores
      double[] cur = null;
      for (final double[] s : series) {
        if (s[3] != 0 && cur == null)
          cur = new double[] { s[0], s[1], s[2] };
        if (s[3] == 0 && cur != null) {
          final double dw = s[1] - cur[1];
          wins.add(new double[] { cur[0], s[0], dw, (s[2] - cur[2]) / Math.max(dw, 1e-9) });
          cur = null;
        }
      }
      if (cur != null) {
        final double[] last = series.get(series.size() - 1);
        final double dw = last[1] - cur[1];
        wins.add(new double[] { cur[0], nturn, dw, (last[2] - cur[2]) / Math.max(dw, 1e-9) });
      }
      double rbTotal = 0, rbCoresNum = 0;
      for (final double[] w : wins) {
        rbTotal += w[2];
        rbCoresNum += w[3] * w[2];
      }
      final double rbCores = rbTotal > 0 ? rbCoresNum / rbTotal : Double.NaN;

      final double[][] rec = new double[nturn][qpt - 1];
      for (final double[] r : rec)
        Arrays.fill(r, Double.NaN);
      for (int tt = 0; tt < nturn; tt++)
        for (int j = 0; j < qpt - 1; j++) {
          final List<Long> got = ret[tt][j];
          if (got == null)
            continue;
          final int qi = plan.get(tt * planN.cols + j);
          final double[] bs = new double[10];
          final long[] bi = new long[10];
          int nb = 0;
          for (int k = 0; k < 10; k++)       // candidates: the preload top-10 ...
            nb = offer(bs, bi, nb, psims.get(qi * 10 + k), pids.get(qi * 10 + k));
          for (int i = 0; i <= tt; i++)      // ... and every vector inserted so far, including this turn's
            nb = offer(bs, bi, nb, isims.get(qi * isimCols + i), (long) insbase + i);
          final Set<Long> truth = new HashSet<>();
          for (int k = 0; k < nb; k++)
            truth.add(bi[k]);
          int hit = 0;
          for (final Long id : new HashSet<>(got))
            if (truth.contains(id))
              hit++;
          rec[tt][j] = hit / 10.0;
        }

      final int W = Math.min(T, nturn);
      final double[] qa = new double[W * qpt], qr = new double[nturn * qpt], qo = new double[W * qpt], turn = new double[W];
      int na = 0, nr = 0, no = 0, rbTurns = 0;
      double sumA = 0;
      for (int tt = 0; tt < nturn; tt++) {
        if (inrb[tt])
          rbTurns++;
        for (int j = 0; j < qpt; j++) {
          if (tt < W) {
            qa[na++] = qlat[tt][j];
            sumA += qlat[tt][j];
            if (!inrb[tt])
              qo[no++] = qlat[tt][j];
          }
          if (inrb[tt])
            qr[nr++] = qlat[tt][j];
        }
        if (tt < W) {
          double sq = 0;
          for (int j = 0; j < qpt; j++)
            sq += qlat[tt][j];
          turn[tt] = inslat[tt] + sq;
        }
      }
      double recSum = 0, recRb = 0;
      int recN = 0, recRbN = 0;
      for (int tt = 0; tt < nturn; tt++)
        for (int j = 0; j < qpt - 1; j++)
          if (!Double.isNaN(rec[tt][j])) {
            if (tt < W) {
              recSum += rec[tt][j];
              recN++;
            }
            if (inrb[tt]) {
              recRb += rec[tt][j];
              recRbN++;
            }
          }
      final double[] pollArr = new double[pollsMs.size()];
      for (int i = 0; i < pollArr.length; i++)
        pollArr[i] = pollsMs.get(i);

      final double qP50 = pc(qa, na, 50), qP99 = pc(qa, na, 99), recall10 = recN > 0 ? recSum / recN : Double.NaN, rebuilds = finalCnt - baseCnt;
      final double rbQp99 = nr >= 100 ? pc(qr, nr, 99) : Double.NaN;
      result("q_p50_ms", qP50, "ms");
      result("q_p95_ms", pc(qa, na, 95), "ms");
      result("q_p99_ms", qP99, "ms");
      result("q_mean_ms", sumA / na, "ms");
      result("out_q_p99_ms", pc(qo, no, 99), "ms");
      result("ins_p50_ms", pc(inslat, W, 50), "ms");
      result("ins_p99_ms", pc(inslat, W, 99), "ms");
      result("turn_p50_ms", pc(turn, W, 50), "ms");
      result("turn_p99_ms", pc(turn, W, 99), "ms");
      result("recall10", recall10, "frac");
      result("ryw_miss", miss, "turns");
      result("short_reads", shortReads, "queries");
      result("rebuilds", rebuilds, "count");
      result("rb_windows", wins.size(), "count");
      result("rb_total_s", rbTotal, "s");
      result("rb_turns", rbTurns, "turns");
      result("explicit_builds", 0, "count");
      result("stall_s", 0, "s");
      result("loop_wall_s", loopWall, "s");
      result("cpu_s", cpu, "s");
      result("cpu_cores", cpu / loopWall, "cores");
      result("rss_mb", rssMb, "MB");
      result("turns", nturn, "turns");
      result("poll_ms_median", pc(pollArr, pollArr.length, 50), "ms");
      if (nr >= 100) {
        result("rb_q_p50_ms", pc(qr, nr, 50), "ms");
        result("rb_q_p99_ms", rbQp99, "ms");
        result("rb_recall10", recRbN > 0 ? recRb / recRbN : Double.NaN, "frac");
      }
      if (!wins.isEmpty())
        result("rb_cores", rbCores, "cores");
      result("capped", capped ? 1 : 0, "flag");
      final StringBuilder wsb = new StringBuilder("[");
      for (final double[] w : wins)
        wsb.append(wsb.length() > 1 ? ", " : "").append(String.format(Locale.ROOT, "[%d, %d, %.2f, %.2f]", (long) w[0], (long) w[1], w[2], w[3]));
      System.out.println("INFO rebuild windows (first poll in progress .. first poll idle; turn_from turn_to seconds cores): " + wsb + "]");
      System.out.println("INFO explicit builds []");
      System.out.println("INFO stats at end " + fin);
      System.out.println(String.format(Locale.ROOT, "SUMMARY %s %s q_p50 %.2f q_p99 %.2f rb_q_p99 %.2f recall %.4f ryw_miss %d short %d rebuilds %d explicit 0 rb_s %.1f rb_cores %.2f cpu_cores %.2f wall_s %.0f", unit, arm,
          qP50, qP99, rbQp99, recall10, miss, shortReads, (long) rebuilds, rbTotal, rbCores, cpu / loopWall, loopWall));
      boolean ok = true;
      if (capped)
        System.out.println("INFO CAPPED: turn or wall cap hit with a rebuild still running (chained rebuilds); the first-T-turn figures stand, capped = 1");
      if (nturn < T) {
        System.out.println("CHECK FAIL fewer turns than T");
        ok = false;
      }
      boolean anyRow = false;
      for (int tt = 0; tt < nturn && !anyRow; tt++)
        for (int j = 0; j < qpt - 1; j++)
          if (ret[tt][j] != null && !ret[tt][j].isEmpty())
            anyRow = true;
      if (!anyRow) {
        System.out.println("CHECK FAIL EMPTY: no query returned a row");
        ok = false;
      }
      if (finalCnt - baseCnt < 1) {
        System.out.println("CHECK FAIL NOREBUILD: no graph rebuild happened in a run that must have one (T too small?)");
        ok = false;
      }
      if (ok)
        System.out.println("CHECK ok " + unit + "." + arm);
      System.out.flush();
      Runtime.getRuntime().halt(ok ? 0 : 1);   // as os._exit in am.py: no close-time work, the copy is deleted by run_one.sh
    }
  }

  @SuppressWarnings("unchecked")
  static List<Long>[][] newRet(final int rows, final int cols) {
    return (List<Long>[][]) new List[rows][cols];
  }

  /** Keep the 10 best (similarity, id) pairs in bs/bi (unsorted); returns the new count. */
  static int offer(final double[] bs, final long[] bi, final int n, final double sim, final long id) {
    if (n < bs.length) {
      bs[n] = sim;
      bi[n] = id;
      return n + 1;
    }
    int worst = 0;
    for (int k = 1; k < n; k++)
      if (bs[k] < bs[worst])
        worst = k;
    if (sim > bs[worst]) {
      bs[worst] = sim;
      bi[worst] = id;
    }
    return n;
  }
}
