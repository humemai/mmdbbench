// REMOVE WHEN: the vector recall probe (2026-10-21, bulk vs incremental LSM_VECTOR build vs hnswlib) is read and anything real filed.
// java VecRecall.java DBDIR N DIM METHOD MAXCONN BEAM BUCKETS TXSIZE DATADIR
// METHOD: bulk (load rows, then CREATE INDEX), incr (CREATE INDEX, then load rows in transactions of TXSIZE, first query builds the graph),
// incrwarm (as incr, but a query after the first 10% builds the graph, so the rest arrives as inserts into a built index),
// rebuild (bulk, then DROP INDEX + CREATE INDEX), rebuildcmd (bulk, then REBUILD INDEX).
// Same vectors as VecChurn (Random(7), unit Gaussian), same 200 queries (Random(99), perturbed 0.05). Writes vec.bin/q.bin/truth.txt into DATADIR for hnswlib.
// Prints recall@10 at the 3-arg default and at efSearch 10/64/200/400. Correctness only, no timings.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;

public class VecRecall {
  static int DIM, N; static Database db; static float[][] vecs; static float[][] qs; static Set<Long>[] truth; static String IDX = "CREATE INDEX ON P (e) LSM_VECTOR METADATA ";
  static String meta;
  public static void main(String[] a) throws Exception {
    N = Integer.parseInt(a[1]); DIM = Integer.parseInt(a[2]); String method = a[3]; int mc = Integer.parseInt(a[4]), bw = Integer.parseInt(a[5]), buckets = Integer.parseInt(a[6]), tx = Integer.parseInt(a[7]); String data = a[8];
    meta = "{ \"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\", \"maxConnections\": " + mc + ", \"beamWidth\": " + bw + " }";
    Random R = new Random(7); vecs = new float[N][]; for (int i = 0; i < N; i++) vecs[i] = rv(R);
    Random q = new Random(99); qs = new float[200][]; for (int i = 0; i < 200; i++) { float[] v = vecs[q.nextInt(N)].clone(); for (int d = 0; d < DIM; d++) v[d] += (float) (q.nextGaussian() * 0.05); qs[i] = v; }
    truth = new Set[200]; for (int i = 0; i < 200; i++) truth[i] = brute(qs[i]);
    String tag = "n" + N + "-d" + DIM + "-";
    dump(Paths.get(data, tag + "vec.bin"), vecs); dump(Paths.get(data, tag + "q.bin"), qs);
    try (PrintWriter w = new PrintWriter(Paths.get(data, tag + "truth.txt").toFile())) { for (Set<Long> t : truth) { StringBuilder s = new StringBuilder(); for (long x : t) s.append(x).append(' '); w.println(s.toString().trim()); } }
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    String cfg = "engine " + com.arcadedb.Constants.getBuildNumber().substring(0, 10) + " n " + N + " dim " + DIM + " method " + method + " maxConn " + mc + " beam " + bw + " buckets " + buckets + " tx " + tx;
    System.out.println("RESULT " + cfg);
    var t = db.getSchema().buildVertexType().withName("P").withTotalBuckets(buckets).create(); t.createProperty("pid", com.arcadedb.schema.Type.LONG); t.createProperty("e", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
    switch (method) {
      case "bulk", "rebuild", "rebuildcmd" -> { load(0, N, tx); db.command("sql", IDX + meta); measure(method + "-1");
        if (method.equals("rebuild")) { db.command("sql", "DROP INDEX `P[e]`"); db.command("sql", IDX + meta); measure("rebuild-2"); }
        if (method.equals("rebuildcmd")) { db.command("sql", "REBUILD INDEX `P[e]`"); measure("rebuildcmd-2"); } }
      case "incr" -> { db.command("sql", IDX + meta); load(0, N, tx); measure("incr"); }
      case "incrwarm" -> { db.command("sql", IDX + meta); int n0 = N / 10; load(0, n0, tx); try (ResultSet rs = db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors('P[e]', ?, 10, 64)))", (Object) qs[0])) { while (rs.hasNext()) rs.next(); }
        load(n0, N, tx); measure("incrwarm"); }
    }
    db.close(); System.out.println("RESULT DONE"); System.exit(0);
  }
  static void load(int from, int to, int tx) { for (int i = from; i < to; i += tx) { final int s = i, m = Math.min(tx, to - i); db.transaction(() -> { for (int j = 0; j < m; j++) db.newVertex("P").set("pid", (long) (s + j)).set("e", vecs[s + j]).save(); }); } }
  static void measure(String phase) {
    for (int ef : new int[] { -1, 10, 64, 200, 400 }) {
      String sql = ef < 0 ? "SELECT pid FROM (SELECT expand(vectorNeighbors('P[e]', ?, 10)))" : "SELECT pid FROM (SELECT expand(vectorNeighbors('P[e]', ?, 10, " + ef + ")))";
      double rec = 0; int short_ = 0;
      for (int i = 0; i < 200; i++) { Set<Long> got = new HashSet<>();
        try (ResultSet rs = db.query("sql", sql, (Object) qs[i])) { while (rs.hasNext()) { Object p = rs.next().getProperty("pid"); if (p != null) got.add(((Number) p).longValue()); } }
        int hit = 0; for (Long g : got) if (truth[i].contains(g)) hit++; rec += hit / 10.0; if (got.size() < 10) short_++; }
      System.out.printf("RESULT recall %s ef %s recall@10 %.4f short-answers %d%n", phase, ef < 0 ? "default" : "" + ef, rec / 200, short_);
    }
  }
  static Set<Long> brute(float[] v) { PriorityQueue<double[]> top = new PriorityQueue<>((x, y) -> Double.compare(y[0], x[0]));
    for (int k = 0; k < N; k++) { double s = 0; float[] w = vecs[k]; for (int d = 0; d < DIM; d++) { double z = w[d] - v[d]; s += z * z; } if (top.size() < 10) top.add(new double[] { s, k }); else if (s < top.peek()[0]) { top.poll(); top.add(new double[] { s, k }); } }
    Set<Long> r = new TreeSet<>(); for (double[] x : top) r.add((long) x[1]); return r; }
  static void dump(Path p, float[][] m) throws IOException { Files.createDirectories(p.getParent()); ByteBuffer b = ByteBuffer.allocate(m.length * DIM * 4).order(ByteOrder.LITTLE_ENDIAN); for (float[] v : m) for (float x : v) b.putFloat(x); Files.write(p, b.array()); }
  static float[] rv(Random r) { float[] v = new float[DIM]; double s = 0; for (int i = 0; i < DIM; i++) { v[i] = (float) r.nextGaussian(); s += v[i] * v[i]; } s = Math.sqrt(s); for (int i = 0; i < DIM; i++) v[i] /= s; return v; }
}
