// Verification of ArcadeData/arcadedb#10658 (fixed by #10810): the database setting arcadedb.graph.ghostEdgeProbe (default true) turns the ghost-edge probe of the Cypher variable-length hops off.
// The probe's cost is one edge-bucket page read per vertex reached (GhostEdgeReporter.edgeRecordExists -> LocalBucket.isRecordPresent). Counted exactly: every logical page read goes through PageManager.getCachedPage, whose
// test hook PageReadFaultInjector sees the PageId; this program counts the reads of the files of the edge type's buckets, and all reads, per query.
// Graph (the issue's): VERTICES vertices V(id LONG unique index), DEGREE random outgoing edges each (type E, uniform targets, fixed seed), closed and reopened (cold cache), STARTS fixed random start vertices.
// Query per start: MATCH (a:V {id: $id})-[:E*1..4]->(b:V) RETURN count(DISTINCT b). Modes in one JVM on one database: default setting, setting false, setting true again (the setting is read per walk).
// Wall p50 per query is printed as information only (untimed lane). Usage: java Probe10658 DBDIR VERTICES DEGREE STARTS
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.engine.Bucket;
import com.arcadedb.engine.PageManager;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.Arrays;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.atomic.AtomicLongArray;

public class Probe10658 {
  static int fails = 0;
  static final String KEY = "arcadedb.graph.ghostEdgeProbe";
  static final String Q = "MATCH (a:V {id: $id})-[:E*1..4]->(b:V) RETURN count(DISTINCT b) AS x";
  static final AtomicLongArray READS = new AtomicLongArray(1 << 16);
  static volatile boolean[] edgeFile = new boolean[1 << 16];

  static void check(String what, boolean ok, Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok) fails++;
  }

  static long median(long[] v) {
    final long[] s = v.clone();
    Arrays.sort(s);
    return s[s.length / 2];
  }

  /** returns {sum of x, sum of edge-bucket reads, sum of all reads, median edge reads per query, median wall ns, digest of the answers} over the starts. */
  static long[] pass(Database db, long[] starts) {
    final long[] edgeReads = new long[starts.length], wall = new long[starts.length];
    long sumX = 0, sumEdge = 0, sumAll = 0, digest = 7;
    for (int i = 0; i < starts.length; i++) {
      for (int f = 0; f < READS.length(); f++) READS.set(f, 0);
      final long t = System.nanoTime();
      long x;
      try (ResultSet rs = db.query("opencypher", Q, Map.of("id", starts[i]))) {
        x = ((Number) rs.next().getProperty("x")).longValue();
      }
      wall[i] = System.nanoTime() - t;
      long e = 0, all = 0;
      for (int f = 0; f < READS.length(); f++) {
        final long c = READS.get(f);
        all += c;
        if (edgeFile[f]) e += c;
      }
      edgeReads[i] = e;
      sumX += x;
      sumEdge += e;
      sumAll += all;
      digest = digest * 1_000_003L + x;
    }
    return new long[] { sumX, sumEdge, sumAll, median(edgeReads), median(wall), digest };
  }

  public static void main(String[] a) {
    final int n = Integer.parseInt(a[1]), deg = Integer.parseInt(a[2]), ns = Integer.parseInt(a[3]);
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists()) f.open().drop();
      final Database w = f.create();
      w.command("sql", "CREATE VERTEX TYPE V");
      w.command("sql", "CREATE PROPERTY V.id LONG");
      w.command("sql", "CREATE INDEX ON V (id) UNIQUE");
      w.command("sql", "CREATE EDGE TYPE E");
      final RID[] rids = new RID[n];
      w.begin();
      for (int i = 0; i < n; i++) {
        final MutableVertex v = w.newVertex("V").set("id", (long) i);
        v.save();
        rids[i] = v.getIdentity();
        if ((i + 1) % 10_000 == 0) { w.commit(); w.begin(); }
      }
      w.commit();
      final Random rnd = new Random(3);
      long edges = 0;
      w.begin();
      for (int i = 0; i < n; i++) {
        for (int k = 0; k < deg; k++) {
          rids[i].asVertex().newEdge("E", rids[rnd.nextInt(n)]);
          if (++edges % 5_000 == 0) { w.commit(); w.begin(); }
        }
      }
      w.commit();
      w.close();
      final Database db = f.open();
      System.out.println("INFO engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", " + n + " vertices, " + edges + " edges");

      final boolean[] ef = new boolean[1 << 16];
      int efiles = 0;
      for (final Bucket b : db.getSchema().getType("E").getBuckets(false)) {
        ef[b.getFileId()] = true;
        efiles++;
      }
      edgeFile = ef;
      System.out.println("INFO edge-bucket files of type E: " + efiles);
      PageManager.setPageReadFaultInjector(pageId -> READS.incrementAndGet(pageId.getFileId()));

      final long[] starts = new long[ns];
      final Random sr = new Random(7);
      for (int i = 0; i < ns; i++) starts[i] = sr.nextInt(n);
      final GlobalConfiguration cfg = GlobalConfiguration.findByKey(KEY);
      check("the setting " + KEY + " exists", cfg != null, cfg == null ? "absent" : "default=" + cfg.getDefValue());
      if (cfg != null) check("its default is true", Boolean.TRUE.equals(cfg.getDefValue()), cfg.getDefValue());

      pass(db, starts);   // warm-up: JIT, caches (page-read counts do not depend on it)
      final long[] on1 = pass(db, starts);
      show("probe default", on1, ns);
      long[] off = null, on2 = null;
      if (cfg != null) {
        db.getConfiguration().setValue(cfg, false);
        off = pass(db, starts);
        show("probe false", off, ns);
        db.getConfiguration().setValue(cfg, true);
        on2 = pass(db, starts);
        show("probe true again", on2, ns);
      }
      PageManager.setPageReadFaultInjector(null);
      check("the probe (default) reads edge-bucket pages: " + on1[1] + " reads for " + on1[0] + " vertices reached", on1[1] > 0, on1[1]);
      if (cfg != null) {
        check("setting false: no edge-bucket page is read by any of the " + ns + " queries", off[1] == 0, off[1]);
        check("setting false: results identical to the probe-on results (digest of the " + ns + " answers)", off[5] == on1[5] && off[0] == on1[0], off[0] + " vs " + on1[0]);
        check("setting true again: the probe is back (edge-bucket reads equal the first probe-on pass)", on2[1] == on1[1] && on2[5] == on1[5], on2[1] + " vs " + on1[1]);
        check("setting false: fewer page reads in total", off[2] < on1[2], off[2] + " vs " + on1[2]);
        System.out.println("RESULT edge_reads_per_vertex_reached probe_on=" + String.format("%.3f", on1[1] / (double) on1[0]) + " probe_off=" + String.format("%.3f", off[1] / (double) off[0]));
        System.out.println("RESULT total_reads_probe_on_minus_off=" + (on1[2] - off[2]) + " edge_reads_probe_on=" + on1[1]);
      }
      db.close();
    }
    System.out.println("RESULT fails=" + fails);
    System.exit(fails == 0 ? 0 : 1);
  }

  static void show(String mode, long[] r, int ns) {
    System.out.printf("RESULT mode=\"%s\" queries=%d vertices_reached_sum=%d edge_bucket_page_reads_sum=%d edge_reads_median_per_query=%d all_page_reads_sum=%d wall_p50_ms=%.3f (info only) digest=%d%n", mode, ns, r[0], r[1], r[2] < 0 ? -1 : r[3], r[2], r[4] / 1e6, r[5]);
  }
}
