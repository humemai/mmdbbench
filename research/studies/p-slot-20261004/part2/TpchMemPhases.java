import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.engine.PageManager;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import javax.management.ObjectName;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.PrintWriter;
import java.lang.management.BufferPoolMXBean;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;

/**
 * The documents-analytics lane's ArcadeDB work at TPC-H SF1, in Java, with a memory snapshot at every phase boundary.
 *
 * Phases, in the lane's order (benchmarks/experiments/l1_tpc.py, ArcadeTPC.build and main): the schema (LineItem with
 * nine typed properties, Part, OrderNew, Payment, Crud with their UNIQUE indexes), the 6,001,215 line items through
 * newDocument/set/save with a commit every 10,000 (what insert_many's DocumentBatcher does per 10,000-row call), the
 * 200,000 parts the same way, CREATE INDEX ON LineItem (l_shipdate) NOTUNIQUE, then each of the five analytics queries
 * five times (the first is the cold run), every row materialized with toMap().
 *
 * At each boundary it writes one SNAP line: the cgroup's memory.current, memory.peak and memory.stat (anon, file,
 * kernel) and its memory.pressure stall total, the process RSS split (RssAnon, RssFile), the resident size of the Java heap's mapping (the largest
 * anonymous read-write mapping in /proc/self/smaps), heap used/committed per pool, metaspace, code cache, direct and
 * mapped buffers, thread count, GC counts and times, the page cache's own RAM figure (PageManager stats), and the
 * committed size of every Native Memory Tracking category (VM.native_memory summary, the diagnostic command jcmd
 * sends, invoked in-process so no second JVM joins the container's cgroup). The full NMT text goes to nmt-NN-phase.txt.
 *
 * Usage: java -XX:NativeMemoryTracking=summary ... TpchMemPhases <dbPath> <dataDir> <outDir> [iterations]
 */
public class TpchMemPhases {
  static final String[] NAMES = { "q1", "q6", "top_parts", "ship_mode", "by_month" };
  // Byte-identical to ARCADE_OLAP in benchmarks/experiments/l1_tpc.py.
  static final String[] QUERIES = {
      "SELECT l_returnflag, l_linestatus, sum(l_quantity) AS sum_qty, sum(l_extendedprice) AS sum_base, "
          + "sum(l_extendedprice * (1 - l_discount)) AS sum_disc, avg(l_quantity) AS avg_qty, "
          + "count(*) AS n FROM LineItem WHERE l_shipdate <= '1998-09-02' GROUP BY l_returnflag, l_linestatus "
          + "ORDER BY l_returnflag, l_linestatus",
      "SELECT sum(l_extendedprice * l_discount) AS revenue, count(*) AS n FROM LineItem "
          + "WHERE l_shipdate >= '1994-01-01' AND l_shipdate < '1995-01-01' AND l_discount BETWEEN 0.05 AND 0.07 AND l_quantity < 24",
      "SELECT l_partkey, sum(l_extendedprice * (1 - l_discount)) AS rev FROM LineItem "
          + "GROUP BY l_partkey ORDER BY rev DESC, l_partkey ASC LIMIT 10",
      "SELECT l_shipmode, count(*) AS n FROM LineItem GROUP BY l_shipmode ORDER BY l_shipmode",
      "SELECT l_shipdate.substring(0, 7) AS m, sum(l_extendedprice * (1 - l_discount)) AS rev, "
          + "count(*) AS n FROM LineItem GROUP BY m ORDER BY m" };
  static final Pattern NMT_LINE = Pattern.compile("^-\\s+(.+?) \\(reserved=(\\d+)KB, committed=(\\d+)KB\\)");

  static Path out;
  static String dbPath;
  static int seq = 0;
  static final long T0 = System.currentTimeMillis();

  public static void main(final String[] args) throws Exception {
    dbPath = args[0];
    final Path data = Paths.get(args[1]);
    out = Paths.get(args[2]);
    final int iters = args.length > 3 ? Integer.parseInt(args[3]) : 5;
    Files.createDirectories(out);
    snap("start");
    try (final DatabaseFactory factory = new DatabaseFactory(dbPath)) {
      if (factory.exists())
        factory.open().drop();
      final Database db = factory.create();
      schema(db);
      snap("schema");
      long t = System.nanoTime();
      final long n = loadLineItems(db, data.resolve("sf1_lineitem.tsv"));
      System.out.printf("%nTIME ingest_lineitem %.2f s (%,d)%n", (System.nanoTime() - t) / 1e9, n);
      snap("ingest_lineitem");
      t = System.nanoTime();
      final long p = loadParts(db, data.resolve("sf1_part.tsv"));
      System.out.printf("%nTIME ingest_part %.2f s (%,d)%n", (System.nanoTime() - t) / 1e9, p);
      snap("ingest_part");
      t = System.nanoTime();
      db.command("sql", "CREATE INDEX ON LineItem (l_shipdate) NOTUNIQUE");
      System.out.printf("%nTIME index %.2f s%n", (System.nanoTime() - t) / 1e9);
      snap("index");
      for (int q = 0; q < QUERIES.length; q++) {
        final List<Double> ms = new ArrayList<>();
        String answer = null;
        for (int i = 0; i < iters; i++) {
          final long q0 = System.nanoTime();
          final List<Map<String, Object>> rows = new ArrayList<>();
          try (final ResultSet rs = db.query("sql", QUERIES[q])) {
            while (rs.hasNext()) {
              final Result r = rs.next();
              rows.add(r.toMap());
            }
          }
          ms.add((System.nanoTime() - q0) / 1e6);
          answer = rows.size() + " rows, hash " + Integer.toHexString(rows.toString().hashCode());
          if (i == iters - 1)
            System.out.printf("%nANSWER %s %s%n", NAMES[q], rows);
        }
        final List<Double> sorted = new ArrayList<>(ms);
        Collections.sort(sorted);
        System.out.printf("%nTIME %s cold %.1f ms p50 %.1f ms all %s answer %s%n", NAMES[q], ms.get(0),
            sorted.get(sorted.size() / 2), ms, answer);
        snap("query_" + NAMES[q]);
      }
      db.close();
    }
    snap("closed");
  }

  static void schema(final Database db) {
    db.command("sql", "CREATE DOCUMENT TYPE LineItem");
    for (final String p : new String[] { "l_orderkey LONG", "l_partkey LONG", "l_quantity DOUBLE",
        "l_extendedprice DOUBLE", "l_discount DOUBLE", "l_returnflag STRING", "l_linestatus STRING",
        "l_shipdate STRING", "l_shipmode STRING" })
      db.command("sql", "CREATE PROPERTY LineItem." + p);
    db.command("sql", "CREATE DOCUMENT TYPE Part");
    db.command("sql", "CREATE PROPERTY Part.p_partkey LONG");
    db.command("sql", "CREATE INDEX ON Part (p_partkey) UNIQUE");
    db.command("sql", "CREATE DOCUMENT TYPE OrderNew");
    db.command("sql", "CREATE PROPERTY OrderNew.okey LONG");
    db.command("sql", "CREATE INDEX ON OrderNew (okey) UNIQUE");
    db.command("sql", "CREATE DOCUMENT TYPE Payment");
    db.command("sql", "CREATE DOCUMENT TYPE Crud");
    db.command("sql", "CREATE PROPERTY Crud.ckey LONG");
    db.command("sql", "CREATE INDEX ON Crud (ckey) UNIQUE");
  }

  static long loadLineItems(final Database db, final Path tsv) throws IOException {
    long n = 0;
    db.begin();
    try (final BufferedReader in = Files.newBufferedReader(tsv)) {
      String line;
      while ((line = in.readLine()) != null) {
        final String[] f = line.split("\t", -1);
        final MutableDocument d = db.newDocument("LineItem");
        d.set("l_orderkey", Long.parseLong(f[0]));
        d.set("l_partkey", Long.parseLong(f[1]));
        d.set("l_quantity", Double.parseDouble(f[2]));
        d.set("l_extendedprice", Double.parseDouble(f[3]));
        d.set("l_discount", Double.parseDouble(f[4]));
        d.set("l_returnflag", f[5]);
        d.set("l_linestatus", f[6]);
        d.set("l_shipdate", f[7]);
        d.set("l_shipmode", f[8]);
        d.save();
        if (++n % 10_000 == 0) {
          db.commit();
          db.begin();
        }
      }
    }
    db.commit();
    return n;
  }

  static long loadParts(final Database db, final Path tsv) throws IOException {
    long n = 0;
    db.begin();
    try (final BufferedReader in = Files.newBufferedReader(tsv)) {
      String line;
      while ((line = in.readLine()) != null) {
        final String[] f = line.split("\t", -1);
        final MutableDocument d = db.newDocument("Part");
        d.set("p_partkey", Long.parseLong(f[0]));
        d.set("p_retailprice", Double.parseDouble(f[1]));
        d.set("stock", 100);
        d.save();
        if (++n % 10_000 == 0) {
          db.commit();
          db.begin();
        }
      }
    }
    db.commit();
    return n;
  }

  static void snap(final String phase) throws Exception {
    final long now = System.currentTimeMillis();
    final Map<String, Object> s = new LinkedHashMap<>();
    s.put("phase", phase);
    s.put("epoch_ms", now);
    s.put("t_s", (now - T0) / 1000.0);
    s.put("cg_current_mib", mib(readLong("/sys/fs/cgroup/memory.current")));
    s.put("cg_peak_mib", mib(readLong("/sys/fs/cgroup/memory.peak")));
    final Map<String, Long> stat = keyValues("/sys/fs/cgroup/memory.stat", " ");
    s.put("cg_anon_mib", mib(stat.getOrDefault("anon", -1L)));
    s.put("cg_file_mib", mib(stat.getOrDefault("file", -1L)));
    s.put("cg_kernel_mib", mib(stat.getOrDefault("kernel", -1L)));
    s.put("cg_psi_some_us", psiSomeTotal("/sys/fs/cgroup/memory.pressure"));
    final Map<String, Long> status = keyValues("/proc/self/status", ":");
    s.put("rss_anon_mib", status.getOrDefault("RssAnon", -1L) / 1024.0);
    s.put("rss_file_mib", status.getOrDefault("RssFile", -1L) / 1024.0);
    s.put("heap_mapping", heapMapping());
    final Map<String, Object> pools = new LinkedHashMap<>();
    for (final MemoryPoolMXBean b : ManagementFactory.getMemoryPoolMXBeans())
      pools.put(b.getName(), String.format("used %.1f committed %.1f", b.getUsage().getUsed() / 1048576.0,
          b.getUsage().getCommitted() / 1048576.0));
    s.put("pools_mib", pools);
    final Map<String, Object> buffers = new LinkedHashMap<>();
    for (final BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class))
      buffers.put(b.getName(), String.format("count %d used %.1f", b.getCount(), b.getMemoryUsed() / 1048576.0));
    s.put("buffers_mib", buffers);
    s.put("threads", ManagementFactory.getThreadMXBean().getThreadCount());
    s.put("threads_peak", ManagementFactory.getThreadMXBean().getPeakThreadCount());
    final Map<String, Object> gcs = new LinkedHashMap<>();
    for (final GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans())
      gcs.put(g.getName(), g.getCollectionCount() + " in " + g.getCollectionTime() + " ms");
    s.put("gc", gcs);
    try {
      final PageManager.PPageManagerStats p = PageManager.INSTANCE.getStats();
      s.put("pagecache_ram_mib", mib(p.readCacheRAM));
      s.put("pagecache_max_mib", mib(p.maxRAM));
      s.put("pages_read", p.pagesRead);
      s.put("pages_evicted", p.pagesEvicted);
    } catch (final Throwable e) {
      s.put("pagecache", e.toString());
    }
    s.put("db_files_mib", mib(dirSize(Paths.get(dbPath))));
    final String nmt = (String) ManagementFactory.getPlatformMBeanServer().invoke(
        new ObjectName("com.sun.management:type=DiagnosticCommand"), "vmNativeMemory", new Object[] { new String[] { "summary" } },
        new String[] { String[].class.getName() });
    Files.writeString(out.resolve(String.format("nmt-%02d-%s.txt", seq++, phase)), nmt);
    final Map<String, Object> cats = new LinkedHashMap<>();
    for (final String line : nmt.split("\n")) {
      final Matcher m = NMT_LINE.matcher(line.trim());
      if (m.find())
        cats.put(m.group(1).trim(), Math.round(Long.parseLong(m.group(3)) / 102.4) / 10.0);
    }
    s.put("nmt_committed_mib", cats);
    System.out.println("\nSNAP " + toJson(s));
    System.out.flush();
  }

  /** Size and resident set of the largest anonymous read-write mapping: the Java heap at -Xms = -Xmx. */
  static String heapMapping() throws IOException {
    long bestSize = -1, bestRss = -1;
    String bestRange = null, range = null;
    long size = 0;
    boolean anonRw = false;
    for (final String line : Files.readAllLines(Paths.get("/proc/self/smaps"))) {
      final String[] f = line.trim().split("\\s+");
      if (f[0].matches("[0-9a-f]+-[0-9a-f]+")) {
        range = f[0];
        anonRw = f[1].startsWith("rw") && f.length == 5;
      } else if (f[0].equals("Size:")) {
        size = Long.parseLong(f[1]);
      } else if (f[0].equals("Rss:") && anonRw && size > bestSize) {
        bestSize = size;
        bestRss = Long.parseLong(f[1]);
        bestRange = range;
      }
    }
    return String.format("%s size %.1f MiB rss %.1f MiB", bestRange, bestSize / 1024.0, bestRss / 1024.0);
  }

  /** The "some" line's total= of a PSI file: microseconds in which at least one task stalled on memory. */
  static long psiSomeTotal(final String path) {
    try {
      for (final String line : Files.readAllLines(Paths.get(path)))
        if (line.startsWith("some"))
          return Long.parseLong(line.substring(line.indexOf("total=") + 6).trim());
    } catch (final Exception ignored) {
    }
    return -1;
  }

  static long dirSize(final Path p) throws IOException {
    if (!Files.exists(p))
      return 0;
    try (final Stream<Path> w = Files.walk(p)) {
      return w.filter(Files::isRegularFile).mapToLong(f -> {
        try {
          return Files.size(f);
        } catch (final IOException e) {
          return 0;
        }
      }).sum();
    }
  }

  static long readLong(final String path) {
    try {
      return Long.parseLong(Files.readString(Paths.get(path)).trim());
    } catch (final Exception e) {
      return -1;
    }
  }

  static Map<String, Long> keyValues(final String path, final String sep) {
    final Map<String, Long> m = new LinkedHashMap<>();
    try {
      for (final String line : Files.readAllLines(Paths.get(path))) {
        final int i = line.indexOf(sep);
        if (i > 0)
          try {
            m.put(line.substring(0, i).trim(), Long.parseLong(line.substring(i + 1).trim().split("\\s+")[0]));
          } catch (final NumberFormatException ignored) {
          }
      }
    } catch (final IOException ignored) {
    }
    return m;
  }

  static double mib(final long bytes) {
    return bytes < 0 ? -1 : Math.round(bytes / 104857.6) / 10.0;
  }

  static String toJson(final Object o) {
    if (o instanceof Map<?, ?> m) {
      final StringBuilder b = new StringBuilder("{");
      for (final Map.Entry<?, ?> e : m.entrySet()) {
        if (b.length() > 1)
          b.append(", ");
        b.append('"').append(e.getKey()).append("\": ").append(toJson(e.getValue()));
      }
      return b.append('}').toString();
    }
    if (o instanceof Number)
      return o.toString();
    return "\"" + String.valueOf(o).replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
  }
}
