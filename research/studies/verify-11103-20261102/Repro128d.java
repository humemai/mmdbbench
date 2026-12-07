// Repro128d: per-query cost of an LSM_VECTOR index with `quantization: NONE` as the dimension gets small (128 vs 1536). Engine API only (arcadedb-engine and its
// dependencies on the class path), no jvector arm: the question is where ArcadeDB's own time per query goes.
//
//   javac -cp 'lib/*' -d out Repro128d.java
//   java -Xmx4g --add-modules jdk.incubator.vector -cp 'lib/*:out' Repro128d build /tmp/r128 --dim 128
//   java -Xmx4g --add-modules jdk.incubator.vector -cp 'lib/*:out' Repro128d query /tmp/r128 --dim 128
//   (the same two steps with --dim 1536 and another directory; run.sh does all of it in a container, optionally with a JFR profile of the timed loop)
//
// build: one document type with an ARRAY_OF_FLOATS property, one bucket, then
//   CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {"dimensions": D, "similarity": "EUCLIDEAN", "quantization": "NONE"}
// and buildVectorGraphIfPending; the graph parameters stay at the engine defaults unless --max-connections / --beam-width are given (the index metadata is printed).
// query (fresh JVM, the database is reopened): warm-up queries, then Q timed queries, one at a time on one thread, each timed with System.nanoTime around the engine call.
//   The call is LSMVectorIndex.findNeighbors(q, 10, efSearch, -1, null, WorkGuard.forCommandDeadline(null)) when the engine has it (26.11.1 line), else
//   findNeighborsFromVector(q, 10, efSearch). Nothing but that call is inside the timed region; the result list is only checked for size.
// Output (stdout): INFO ..., BUILD ..., RESULT dim=<D> n=<N> queries=<Q> p50_us=<..> mean_us=<..> (plus p95_us, p99_us), RECALL ... (untimed, after the loop).
//
// Vectors: by default generated from a seeded java.util.Random (unit-normalised Gaussian; base from Random(seed), queries from Random(seed + 1)). RECALL ON RANDOM
// VECTORS IS LOW (there is no neighbourhood structure to find, so efSearch 50 reaches few of the true neighbours); the recall line is only a sanity check. The per-node
// cost of the walk is the point, and it does not depend on the vectors being real: the walk visits a number of nodes set by the graph and efSearch, and every visited node
// is one vector read and one distance. With real data pass --base file.fvecs|file.npy (float32, N x D) and --queries file.fvecs|file.npy; N and D then come from the file.
//
// Options (all with defaults): --dim 128 --n 100000 --queries 30000 --warm 10000 --ef 50 --seed 20261025 --nq 1000 (distinct query vectors, cycled)
//   --recall 100 (queries checked against an exact scan, 0 = skip) --base F --queries-file F --max-connections M --beam-width B
// Memory: build needs the engine's graph build heap (about 3 GB of heap at 100,000 x 1536, less than 1 GB at 128); query needs far less, except that the recall check
// regenerates (or loads) the base vectors in the heap afterwards.
import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.database.RID;
import com.arcadedb.index.Index;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.WorkGuard;
import com.arcadedb.utility.Pair;

import java.io.IOException;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class Repro128d {
  static final int K = 10;
  static final String TYPE = "Doc", IDX = "Doc[embedding]";

  // ---------------------------------------------------------------- vectors
  static float[] unit(final Random r, final int dim) {
    final float[] v = new float[dim];
    double s = 0;
    for (int i = 0; i < dim; i++) {
      v[i] = (float) r.nextGaussian();
      s += (double) v[i] * v[i];
    }
    final float n = (float) Math.sqrt(s);
    for (int i = 0; i < dim; i++)
      v[i] /= n;
    return v;
  }

  static float[][] generate(final Random r, final int n, final int dim) {
    final float[][] out = new float[n][];
    for (int i = 0; i < n; i++)
      out[i] = unit(r, dim);
    return out;
  }

  /** .fvecs: per vector an int32 dimension then that many float32, little endian. .npy: float32 matrix (N, D), C order. */
  static float[][] readFile(final String file, final int limit) throws IOException {
    if (file.endsWith(".fvecs"))
      return readFvecs(Paths.get(file), limit);
    if (file.endsWith(".npy"))
      return readNpy(Paths.get(file), limit);
    throw new IOException("unknown vector file type (want .fvecs or .npy): " + file);
  }

  static float[][] readFvecs(final Path p, final int limit) throws IOException {
    try (FileChannel ch = FileChannel.open(p)) {
      final ByteBuffer h = ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(h, 0);
      final int dim = h.getInt(0);
      final long rec = 4L + 4L * dim;
      final int n = (int) Math.min(limit, ch.size() / rec);
      final float[][] out = new float[n][dim];
      final ByteBuffer b = ByteBuffer.allocate((int) rec).order(ByteOrder.LITTLE_ENDIAN);
      for (int i = 0; i < n; i++) {
        b.clear();
        ch.read(b, i * rec);
        b.flip();
        if (b.getInt() != dim)
          throw new IOException("ragged .fvecs at row " + i);
        b.asFloatBuffer().get(out[i]);
      }
      return out;
    }
  }

  static float[][] readNpy(final Path p, final int limit) throws IOException {
    try (FileChannel ch = FileChannel.open(p)) {
      final ByteBuffer b = ByteBuffer.allocate(512).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(b, 0);
      b.flip();
      final int major = b.get(6);
      final int hl = major == 1 ? (b.getShort(8) & 0xffff) : b.getInt(8);
      final int hs = major == 1 ? 10 : 12;
      final byte[] hb = new byte[hl];
      b.position(hs);
      b.get(hb);
      final String s = new String(hb);
      final Matcher d = Pattern.compile("'descr':\\s*'([^']+)'").matcher(s);
      if (!d.find() || !d.group(1).equals("<f4"))
        throw new IOException("float32 little endian expected: " + s);
      final Matcher sh = Pattern.compile("\\((\\d+),\\s*(\\d+)\\)").matcher(s);
      if (!sh.find() || s.contains("'fortran_order': True"))
        throw new IOException("C-order 2-D array expected: " + s);
      final int rows = Integer.parseInt(sh.group(1)), dim = Integer.parseInt(sh.group(2));
      final int n = Math.min(rows, limit);
      final float[][] out = new float[n][dim];
      final ByteBuffer rb = ByteBuffer.allocate(4 * dim).order(ByteOrder.LITTLE_ENDIAN);
      for (int i = 0; i < n; i++) {
        rb.clear();
        ch.read(rb, hs + hl + (long) i * dim * 4);
        rb.flip();
        rb.asFloatBuffer().get(out[i]);
      }
      return out;
    }
  }

  // ---------------------------------------------------------------- options
  static final class Opt {
    final Map<String, String> m = new HashMap<>();

    Opt(final String[] a, final int from) {
      for (int i = from; i < a.length; i += 2) {
        if (!a[i].startsWith("--") || i + 1 >= a.length)
          throw new IllegalArgumentException("bad argument " + a[i]);
        m.put(a[i].substring(2), a[i + 1]);
      }
    }

    int i(final String k, final int d) {
      return m.containsKey(k) ? Integer.parseInt(m.get(k)) : d;
    }

    String s(final String k) {
      return m.get(k);
    }
  }

  // ---------------------------------------------------------------- build
  static void build(final String dir, final Opt o) throws Exception {
    int dim = o.i("dim", 128);
    int n = o.i("n", 100000);
    float[][] base = null;
    if (o.s("base") != null) {
      base = readFile(o.s("base"), o.i("n", Integer.MAX_VALUE));
      n = base.length;
      dim = base[0].length;
    }
    final Random r = new Random(o.i("seed", 20261025));
    deleteTree(Paths.get(dir));
    Files.createDirectories(Paths.get(dir).getParent() == null ? Paths.get(".") : Paths.get(dir).getParent());
    String meta = "{\"dimensions\": " + dim + ", \"similarity\": \"EUCLIDEAN\", \"quantization\": \"NONE\"";
    if (o.s("max-connections") != null)
      meta += ", \"maxConnections\": " + o.s("max-connections");
    if (o.s("beam-width") != null)
      meta += ", \"beamWidth\": " + o.s("beam-width");
    meta += "}";
    System.out.println("INFO build engine=" + Constants.getVersion() + " java=" + System.getProperty("java.version") + " dim=" + dim + " n=" + n + " metadata=" + meta
        + " vectors=" + (base != null ? o.s("base") : "generated seed=" + o.i("seed", 20261025)));
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      final Database db = f.create();
      try {
        db.command("sql", "CREATE DOCUMENT TYPE " + TYPE);
        db.command("sql", "CREATE PROPERTY Doc.id LONG");
        db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        long t = System.nanoTime();
        for (int b = 0; b < n; b += 5000) {
          db.begin();
          for (int i = b; i < Math.min(n, b + 5000); i++) {
            final MutableDocument doc = db.newDocument(TYPE);
            doc.set("id", (long) i);
            doc.set("embedding", base != null ? base[i] : unit(r, dim));
            doc.save();
          }
          db.commit();
        }
        final double ingestS = (System.nanoTime() - t) / 1e9;
        t = System.nanoTime();
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + meta);
        final double createS = (System.nanoTime() - t) / 1e9;
        t = System.nanoTime();
        final LSMVectorIndex idx = lsm(db);
        final boolean rebuilt = idx.buildVectorGraphIfPending(null);
        final double graphS = (System.nanoTime() - t) / 1e9;
        final long cnt = idx.countEntries();
        if (cnt != n)
          throw new IllegalStateException("index holds " + cnt + " of " + n);
        System.out.printf("BUILD dim=%d n=%d ingest_s=%.1f create_index_s=%.1f build_graph_if_pending_s=%.1f graph_was_pending=%b entries=%d%n", dim, n, ingestS, createS, graphS,
            rebuilt, cnt);
      } finally {
        db.close();
      }
    }
  }

  static LSMVectorIndex lsm(final Database db) {
    final Index idx = db.getSchema().getIndexByName(IDX);
    final Index[] subs = ((TypeIndex) idx).getIndexesOnBuckets();
    if (subs.length != 1)
      throw new IllegalStateException("expected one bucket index, got " + subs.length);
    return (LSMVectorIndex) subs[0];
  }

  // ---------------------------------------------------------------- query
  static Method findNeighbors;   // null on an engine without it
  static LSMVectorIndex index;
  static int ef;
  static volatile long sink;

  @SuppressWarnings("unchecked")
  static List<Pair<RID, Float>> search(final float[] q) throws Exception {
    if (findNeighbors != null)
      return (List<Pair<RID, Float>>) findNeighbors.invoke(index, q, K, ef, -1, null, WorkGuard.forCommandDeadline(null));
    return index.findNeighborsFromVector(q, K, ef);
  }

  static void query(final String dir, final Opt o) throws Exception {
    ef = o.i("ef", 50);
    final int q = o.i("queries", 30000), warm = o.i("warm", 10000), nq = o.i("nq", 1000), recallQ = o.i("recall", 100), seed = o.i("seed", 20261025);
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (!f.exists())
        throw new IllegalStateException("not built: " + dir);
      final Database db = f.open();
      try {
        index = lsm(db);
        try {
          findNeighbors = LSMVectorIndex.class.getMethod("findNeighbors", float[].class, int.class, int.class, int.class, Set.class, WorkGuard.class);
        } catch (final NoSuchMethodException e) {
          findNeighbors = null;
        }
        final int n = (int) index.countEntries();
        int dim = index.getMetadata().dimensions;
        float[][] queries;
        if (o.s("queries-file") != null) {
          queries = readFile(o.s("queries-file"), nq);
          dim = queries[0].length;
        } else
          queries = generate(new Random(seed + 1L), nq, dim);
        System.out.println("INFO query engine=" + Constants.getVersion() + " java=" + System.getProperty("java.version") + " cpus=" + Runtime.getRuntime().availableProcessors()
            + " maxHeapMB=" + (Runtime.getRuntime().maxMemory() >> 20) + " dim=" + dim + " n=" + n + " ef=" + ef + " api="
            + (findNeighbors != null ? "findNeighbors(q,10,ef,-1,null,guard)" : "findNeighborsFromVector(q,10,ef)") + " metadata_maxConnections=" + index.getMetadata().maxConnections
            + " beamWidth=" + index.getMetadata().beamWidth + " quantization=" + index.getMetadata().quantizationType);
        for (int i = 0; i < nq; i++)          // one pass over every query vector: loads what the walk touches
          if (search(queries[i]).isEmpty())
            throw new IllegalStateException("empty result");
        warmLoop(queries, warm);
        System.out.println("TIMED_START " + System.currentTimeMillis());
        final long[] lat = timedLoop(queries, q);
        System.out.println("TIMED_END " + System.currentTimeMillis());
        Arrays.sort(lat);
        double sum = 0;
        for (final long l : lat)
          sum += l;
        System.out.printf("RESULT dim=%d n=%d queries=%d p50_us=%.1f mean_us=%.1f p95_us=%.1f p99_us=%.1f%n", dim, n, q, lat[q / 2] / 1e3, sum / q / 1e3, lat[(int) (q * 0.95)] / 1e3,
            lat[Math.min(q - 1, (int) (q * 0.99))] / 1e3);
        if (recallQ > 0)
          recall(db, o, queries, Math.min(recallQ, nq), n, dim, seed);
      } finally {
        db.close();
      }
    }
  }

  // Distinct methods so a profile can keep only the samples whose stack holds timedLoop (warm-up, open and JIT excluded).
  static void warmLoop(final float[][] queries, final int count) throws Exception {
    long acc = 0;
    for (int i = 0; i < count; i++)
      acc += search(queries[i % queries.length]).size();
    sink = acc;
  }

  static long[] timedLoop(final float[][] queries, final int count) throws Exception {
    final long[] lat = new long[count];
    long acc = 0;
    for (int i = 0; i < count; i++) {
      final float[] qv = queries[i % queries.length];
      final long t0 = System.nanoTime();
      final List<Pair<RID, Float>> res = search(qv);
      lat[i] = System.nanoTime() - t0;
      acc += res.size();
    }
    sink = acc;
    return lat;
  }

  /** Untimed: recall@10 of the first `rq` queries against an exact Euclidean scan of the same base vectors (regenerated from the seed, or read from --base). */
  static void recall(final Database db, final Opt o, final float[][] queries, final int rq, final int n, final int dim, final int seed) throws Exception {
    final float[][] base = o.s("base") != null ? readFile(o.s("base"), n) : generate(new Random(seed), n, dim);
    long hit = 0;
    for (int qi = 0; qi < rq; qi++) {
      final float[] qv = queries[qi];
      final Integer[] order = new Integer[n];
      final float[] d = new float[n];
      for (int i = 0; i < n; i++) {
        float s = 0;
        final float[] b = base[i];
        for (int j = 0; j < dim; j++) {
          final float x = b[j] - qv[j];
          s += x * x;
        }
        d[i] = s;
        order[i] = i;
      }
      final Set<Integer> truth = new HashSet<>();
      Arrays.sort(order, (x, y) -> Float.compare(d[x], d[y]));
      for (int i = 0; i < K; i++)
        truth.add(order[i]);
      for (final Pair<RID, Float> p : search(qv))
        if (truth.contains(db.lookupByRID(p.getFirst(), true).asDocument().getLong("id").intValue()))
          hit++;
    }
    System.out.printf("RECALL dim=%d n=%d queries=%d recall10=%.4f (random vectors give low recall; not part of the timing)%n", dim, n, rq, (double) hit / ((double) rq * K));
  }

  // ---------------------------------------------------------------- main
  static void deleteTree(final Path p) throws IOException {
    if (!Files.exists(p))
      return;
    try (var w = Files.walk(p)) {
      for (final Path x : (Iterable<Path>) w.sorted(Comparator.reverseOrder())::iterator)
        Files.delete(x);
    }
  }

  public static void main(final String[] args) throws Exception {
    if (args.length < 2 || !(args[0].equals("build") || args[0].equals("query"))) {
      System.err.println("usage: Repro128d build|query DIR [--dim D --n N --queries Q --warm W --ef E --seed S --nq NQ --recall R --base F --queries-file F --max-connections M --beam-width B]");
      System.exit(2);
    }
    final Opt o = new Opt(args, 2);
    if (args[0].equals("build"))
      build(args[1], o);
    else
      query(args[1], o);
  }
}
