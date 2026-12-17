// Part of the vector crash and concurrency study of humemai/mmdbbench#107 (experiments/vector_crash/README.md). Engine API only, no maven.
// Shared helpers of CrashStudy.java and ConcStudy.java: deterministic vectors, SQL strings, schema, ledger, percentiles. Engine API only (JDK 21 and 25, release jars 26.11.1, no maven).
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.index.Index;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Random;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;

public final class Common {
  static final int DIM = Integer.getInteger("vcc.dim", 128);
  static final String META = "{\"dimensions\": " + DIM + ", \"similarity\": \"COSINE\"}";
  static final String INS_FMT = "INSERT INTO %s SET id = ?, embedding = ?";

  private Common() {
  }

  /** Unit vector of (id, version): the same bytes in the writer, the verifier and the reader threads. */
  static float[] vec(final long id, final int ver) {
    final Random r = new Random(id * 0x9E3779B97F4A7C15L + ver * 0xC2B2AE3D27D4EB4FL + 0x1234567L);
    final float[] v = new float[DIM];
    double n = 0;
    for (int i = 0; i < DIM; i++) {
      v[i] = (float) r.nextGaussian();
      n += (double) v[i] * v[i];
    }
    final float s = (float) Math.sqrt(n);
    for (int i = 0; i < DIM; i++)
      v[i] /= s;
    return v;
  }

  static String nnSql(final String type, final int k, final int ef) {
    return "SELECT id FROM (SELECT expand(vectorNeighbors('" + type + "[embedding]', ?, " + k + ", { efSearch: " + ef + " })))";
  }

  /** Exact read by id (amendment A8): the row exists and its stored vector equals the vector it was written with. */
  static boolean presentWithVector(final Database db, final String type, final long id, final float[] expected) {
    try (ResultSet rs = db.query("sql", "SELECT embedding FROM " + type + " WHERE id = ?", new Object[] { id })) {
      if (!rs.hasNext())
        return false;
      final Object e = rs.next().getProperty("embedding");
      return e instanceof float[] f && java.util.Arrays.equals(f, expected);
    }
  }

  static String exactSql(final String type, final int k) {
    return "SELECT id, vectorCosineSimilarity(embedding, ?) AS s FROM " + type + " ORDER BY s DESC LIMIT " + k;
  }

  /** Result rows of a query that carry no id (not a readable table row). Counted and reported (null_rows, zero tolerance in score.py); a reader goes on. */
  static final java.util.concurrent.atomic.AtomicLong NULL_ROWS = new java.util.concurrent.atomic.AtomicLong();
  static final java.util.concurrent.ConcurrentLinkedQueue<String> NULL_ROW_EXAMPLES = new java.util.concurrent.ConcurrentLinkedQueue<>();

  static List<Long> ids(final Database db, final String sql, final float[] q) {
    final List<Long> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", sql, new Object[] { q })) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        final Number n = r.getProperty("id");
        if (n == null) {
          if (NULL_ROWS.incrementAndGet() <= 5)
            NULL_ROW_EXAMPLES.add(String.valueOf(r).replace('\n', ' '));
          continue;
        }
        out.add(n.longValue());
      }
    }
    return out;
  }

  static void exec(final Database db, final String sql, final Object... args) {
    try (ResultSet ignored = db.command("sql", sql, args)) {
      // drain nothing: the statements used here return one summary row
    }
  }

  static void schema(final Database db, final String type) {
    exec(db, "CREATE DOCUMENT TYPE " + type);
    exec(db, "CREATE PROPERTY " + type + ".id LONG");
    exec(db, "CREATE PROPERTY " + type + ".embedding ARRAY_OF_FLOATS");
    exec(db, "CREATE INDEX ON " + type + " (id) UNIQUE");
  }

  static void vindex(final Database db, final String type) {
    exec(db, "CREATE INDEX ON " + type + " (embedding) LSM_VECTOR METADATA " + META);
  }

  /** Creates the database dir (deleting an old one), type, rows id0..id0+n-1 at version 0, the vector index (the graph is built by CREATE INDEX), one query, close. */
  static void seed(final String dir, final String type, final long id0, final int n) throws IOException {
    deleteTree(Path.of(dir));
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      final Database db = f.create();
      schema(db, type);
      for (int s = 0; s < n; s += 500) {
        db.begin();
        for (int i = s; i < Math.min(n, s + 500); i++)
          exec(db, String.format(INS_FMT, type), id0 + i, vec(id0 + i, 0));
        db.commit();
      }
      vindex(db, type);
      ids(db, nnSql(type, 10, 100), vec(-1, 0));
      db.close();
    }
  }

  static void deleteTree(final Path p) throws IOException {
    if (!Files.exists(p))
      return;
    try (Stream<Path> s = Files.walk(p)) {
      final List<Path> all = new ArrayList<>();
      s.forEach(all::add);
      all.sort(Comparator.reverseOrder());
      for (final Path x : all)
        Files.delete(x);
    }
  }

  static void copyTree(final Path from, final Path to) throws IOException {
    try (Stream<Path> s = Files.walk(from)) {
      final List<Path> all = new ArrayList<>();
      s.forEach(all::add);
      for (final Path x : all) {
        final Path y = to.resolve(from.relativize(x).toString());
        if (Files.isDirectory(x))
          Files.createDirectories(y);
        else {
          Files.createDirectories(y.getParent());
          Files.copy(x, y);
        }
      }
    }
  }

  static LSMVectorIndex lsm(final Database db, final String type) {
    final Index idx = db.getSchema().getIndexByName(type + "[embedding]");
    final Index[] subs = ((TypeIndex) idx).getIndexesOnBuckets();
    if (subs.length != 1)
      throw new IllegalStateException("expected one bucket index, got " + subs.length);
    return (LSMVectorIndex) subs[0];
  }

  static long stat(final Map<String, Long> m, final String k) {
    final Long v = m.get(k);
    return v == null ? -1 : v;
  }

  /** The value of a GlobalConfiguration key as the engine holds it (read back, never assumed). */
  static String configValue(final String key) {
    for (final GlobalConfiguration c : GlobalConfiguration.values())
      if (c.getKey().equals(key))
        return String.valueOf((Object) c.getValue());   // the cast picks String.valueOf(Object): without it the generic getValue() binds to valueOf(char[]) and throws ClassCastException (found by the 2026-11-11 dry run)
    return "UNKNOWN-KEY";
  }

  /** Prints INFO lines; returns false (after printing CHECK FAIL) when the engine build does not start with -Dvcc.engine.build. */
  static boolean engineCheck(final Database db) {
    String v = "";
    try (ResultSet rs = db.query("sql", "SELECT version() AS v")) {
      if (rs.hasNext())
        v = String.valueOf(rs.next().<Object>getProperty("v"));
    }
    final Matcher m = Pattern.compile("\\(build ([^/)]*)/").matcher(v);
    final String build = m.find() ? m.group(1).trim() : "";
    final String want = System.getProperty("vcc.engine.build", "");
    System.out.println("INFO engine version() " + v.replace(' ', '_') + " java " + System.getProperty("java.version").replace(' ', '_') + " cpus " + Runtime.getRuntime().availableProcessors()
        + " maxHeapMB " + Runtime.getRuntime().maxMemory() / (1 << 20) + " maxConcurrentRebuilds " + configValue("arcadedb.vectorIndex.maxConcurrentRebuilds"));
    if (!want.isEmpty() && !build.startsWith(want)) {
      System.out.println("CHECK FAIL ENGINE build '" + build + "' does not start with " + want);
      return false;
    }
    return true;
  }

  static double ms(final long t0ns) {
    return (System.nanoTime() - t0ns) / 1e6;
  }

  static double pct(final long[] a, final int n, final double p) {
    if (n == 0)
      return Double.NaN;
    final long[] c = Arrays.copyOf(a, n);
    Arrays.sort(c);
    final int i = (int) Math.min(n - 1, Math.max(0, Math.ceil(p / 100.0 * n) - 1));
    return c[i] / 1e6;
  }

  static final class LongBuf {
    long[] a = new long[1 << 12];
    int n;

    void add(final long v) {
      if (n == a.length)
        a = Arrays.copyOf(a, n * 2);
      a[n++] = v;
    }
  }

  /** Appends whole lines with one write() each: the data is in the OS page cache when the call returns, so a kill -9 of the JVM cannot lose a line (a power cut could; this study does not test that). */
  static final class Ledger implements AutoCloseable {
    private final RandomAccessFile f;

    Ledger(final String path) throws IOException {
      f = new RandomAccessFile(path, "rw");
      f.seek(f.length());
    }

    synchronized void line(final String s) throws IOException {
      f.write((s + "\n").getBytes(StandardCharsets.US_ASCII));
    }

    @Override
    public void close() throws IOException {
      f.close();
    }
  }

  static float[] toFloats(final Object o) {
    if (o instanceof float[] fa)
      return fa;
    if (o instanceof double[] da) {
      final float[] r = new float[da.length];
      for (int i = 0; i < da.length; i++)
        r[i] = (float) da[i];
      return r;
    }
    final Object[] arr = o instanceof List<?> l ? l.toArray() : o instanceof Object[] oa ? oa : null;
    if (arr == null)
      return null;
    final float[] r = new float[arr.length];
    for (int i = 0; i < arr.length; i++)
      r[i] = ((Number) arr[i]).floatValue();
    return r;
  }

  static double dot(final float[] a, final float[] b) {
    double s = 0;
    for (int i = 0; i < a.length; i++)
      s += (double) a[i] * b[i];
    return s;
  }

  /** Exact top-k ids by cosine (inputs are unit vectors), brute force in Java: the engine-independent ground truth. */
  static List<Long> exactTop(final float[] q, final long[] ids, final float[][] vecs, final int k) {
    final PriorityQueue<double[]> h = new PriorityQueue<>(Comparator.comparingDouble((double[] x) -> x[0]));
    for (int i = 0; i < ids.length; i++) {
      final double s = dot(q, vecs[i]);
      if (h.size() < k)
        h.add(new double[] { s, i });
      else if (s > h.peek()[0]) {
        h.poll();
        h.add(new double[] { s, i });
      }
    }
    final List<double[]> l = new ArrayList<>(h);
    l.sort((x, y) -> Double.compare(y[0], x[0]));
    final List<Long> out = new ArrayList<>();
    for (final double[] x : l)
      out.add(ids[(int) x[1]]);
    return out;
  }

  static String f(final double v) {
    return String.format(Locale.ROOT, "%.4f", v);
  }
}
