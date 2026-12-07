import com.arcadedb.database.*;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.query.sql.executor.ResultSet;
import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;

/** Allocation per phase of the scale probe (docs, graph, reads, vector) on the JVM. UNTIMED: bytes only. args: ndoc nv ne nreads nvec dim nq phases.tsv */
public class AllocPhases {
  static final ThreadMXBean tm = (ThreadMXBean) ManagementFactory.getThreadMXBean();
  static StringBuilder log = new StringBuilder();
  static long t0, b0; static String name;
  static void begin(String n) { name = n; b0 = tm.getTotalThreadAllocatedBytes(); t0 = System.currentTimeMillis(); }
  static void end(long units) {
    long t1 = System.currentTimeMillis(), b = tm.getTotalThreadAllocatedBytes() - b0;
    log.append(name).append('\t').append(t0).append('\t').append(t1).append('\t').append(b).append('\t').append(units).append('\n');
    System.out.printf("PHASE %s %d units, %d bytes (all threads), %.1f B/unit%n", name, units, b, b / (double) Math.max(1, units));
  }
  static long drain(ResultSet rs) { long h = 0; try (rs) { while (rs.hasNext()) { rs.next(); h++; } } return h; }
  public static void main(String[] a) throws Exception {
    final int ND = Integer.parseInt(a[0]), NV = Integer.parseInt(a[1]), NE = Integer.parseInt(a[2]), NREAD = Integer.parseInt(a[3]),
        NVEC = Integer.parseInt(a[4]), DIM = Integer.parseInt(a[5]), NQ = Integer.parseInt(a[6]);
    Path dir = Files.createTempDirectory(Paths.get(System.getProperty("user.dir")), "allocdb");
    Database db = new DatabaseFactory(dir.resolve("db").toString()).create();
    db.command("sql", "CREATE DOCUMENT TYPE D");
    for (String[] p : new String[][] { { "id", "INTEGER" }, { "grp", "INTEGER" }, { "cat", "STRING" }, { "val", "DOUBLE" }, { "txt", "STRING" } })
      db.command("sql", "CREATE PROPERTY D." + p[0] + " " + p[1]);
    db.command("sql", "CREATE INDEX ON D (id) UNIQUE");
    db.begin();
    for (int k = -2000; k < 0; k++) db.newDocument("D").set("id", k, "grp", 1, "cat", "w", "val", 1.5, "txt", "w").save();
    db.commit();

    begin("docs");
    final int chunk = 10_000;
    for (int lo = 0; lo < ND; lo += chunk) {
      db.begin();
      for (int k = lo; k < Math.min(ND, lo + chunk); k++)
        db.newDocument("D").set("id", k, "grp", k % 1000, "cat", "c" + (k % 20), "val", (k * 37L % 10007) / 7.0, "txt", "row-" + k + "-" + "x".repeat(k % 24)).save();
      db.commit();
    }
    end(ND);

    db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE PROPERTY V.id INTEGER");
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE"); db.command("sql", "CREATE EDGE TYPE E");
    begin("graph");
    Random rng = new Random(100);
    try (GraphBatch gb = db.batch().withExpectedEdgeCount(NE).withParallelFlush(true).build()) {
      Object[][] props = new Object[NV][];
      for (int k = 0; k < NV; k++) props[k] = new Object[] { "id", k };
      RID[] rids = gb.createVertices("V", props);
      for (int j = 0; j < NE; j++) gb.newEdge(rids[rng.nextInt(NV)], "E", rids[rng.nextInt(NV)]);
    }
    end((long) NV + NE);

    // reads split three ways so the scan does not hide the point lookups: NREAD/2 point lookups, NREAD/2 expand(out), NREAD/10000 full scans
    rng = new Random(7); long hits = 0;
    begin("reads_point");
    for (int k = 0; k < NREAD / 2; k++) hits += drain(db.query("sql", "SELECT FROM D WHERE id = ?", rng.nextInt(ND)));
    end(NREAD / 2);
    begin("reads_expand");
    for (int k = 0; k < NREAD / 2; k++) hits += drain(db.query("sql", "SELECT expand(out('E')) FROM V WHERE id = ?", rng.nextInt(NV)));
    end(NREAD / 2);
    begin("reads_scan");
    int ns = Math.max(1, NREAD / 10000);
    for (int k = 0; k < ns; k++) hits += drain(db.query("sql", "SELECT count(*) AS c FROM D WHERE grp = ?", rng.nextInt(1000)));
    end((long) ns * ND);
    System.out.println("read hits " + hits);

    if (NVEC > 0) {
      db.command("sql", "CREATE DOCUMENT TYPE VV"); db.command("sql", "CREATE PROPERTY VV.id INTEGER"); db.command("sql", "CREATE PROPERTY VV.vec ARRAY_OF_FLOATS");
      begin("vec_load");
      Random vr = new Random(1000);
      for (int s = 0; s < NVEC; s += 50_000) {
        db.begin();
        for (int j = s; j < Math.min(NVEC, s + 50_000); j++) {
          float[] v = new float[DIM]; for (int d = 0; d < DIM; d++) v[d] = vr.nextFloat();
          db.newDocument("VV").set("id", j, "vec", v).save();
        }
        db.commit();
      }
      end(NVEC);
      begin("vec_build");
      db.command("sql", "CREATE INDEX ON VV (vec) LSM_VECTOR METADATA {\"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\"}");
      end(NVEC);
      float[][] qs = new float[NQ][DIM]; for (float[] q : qs) for (int d = 0; d < DIM; d++) q[d] = vr.nextFloat();
      drain(db.query("sql", "SELECT vectorNeighbors('VV[vec]', ?, 10) AS r", (Object) qs[0]));
      begin("vec_search");
      for (float[] q : qs) drain(db.query("sql", "SELECT vectorNeighbors('VV[vec]', ?, 10) AS r", (Object) q));
      end(NQ);
    }
    Files.writeString(Paths.get(a[7]), log.toString());
    db.close();
    System.exit(0);
  }
}
