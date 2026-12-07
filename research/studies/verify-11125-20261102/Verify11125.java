// Verify11125: independent check of ArcadeData/arcadedb PR #11125 (fixes #11119 and #10973) through the embedded engine API. Modes (one fresh JVM each):
//   timer DBDIR                                  #11119: threads of class java.util.TimerThread around dumpMetricsEvery (GlobalConfiguration must be first touched here)
//   build DIR QUANT N DIM                        #10973: N random unit vectors, LSM_VECTOR COSINE (QUANT = NONE | INT8), graph built
//   query DIR MODE QUANT N DIM NQ                #10973: page cache after NQ queries, MODE = api (findNeighborsFromVector) | sql-rid (SELECT @rid ... expand(vectorNeighbors))
//   shape DIR                                    #10973: row shape of vectorNeighbors after the change (record, distance, stored properties), QUANT NONE and INT8
// Output lines (the runner extracts them with grep -aoE "(CHECK|OBS|RESULT) .*", engine log lines end without a newline):
//   CHECK ok|FAIL [ID] text: detail      OBS [ID] key=value ...      RESULT fails=N mode=M java=V
// The query step is the page-cache part of RidOnlyPageCache (humemai issue #73 repro, schema-pattern-73-20261030/issue); the numbers are read from OBS lines, never typed.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Document;
import com.arcadedb.database.Identifiable;
import com.arcadedb.database.RID;
import com.arcadedb.engine.PageManager;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.utility.Pair;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.TreeSet;
import java.util.function.BooleanSupplier;

public class Verify11125 {
  static final int K = 10, EF = 100;
  static int fails = 0;

  static void check(final boolean ok, final String id, final String text, final String detail) {
    if (!ok)
      fails++;
    System.out.println("CHECK " + (ok ? "ok  " : "FAIL") + " [" + id + "] " + text + ": " + detail);
  }

  // ---------------------------------------------------------------- #11119
  static List<Thread> timerThreads() {
    final List<Thread> found = new ArrayList<>();
    for (final Thread t : Thread.getAllStackTraces().keySet())
      if (t.isAlive() && t.getClass().getName().equals("java.util.TimerThread"))
        found.add(t);
    return found;
  }

  static List<Thread> dumpThreads() {
    final List<Thread> found = new ArrayList<>();
    for (final Thread t : timerThreads())
      if (t.getName().equals("ArcadeDB-DumpMetrics"))
        found.add(t);
    return found;
  }

  static String names() {
    final TreeSet<String> n = new TreeSet<>();
    for (final Thread t : timerThreads())
      n.add(t.getName());
    return "timers=" + n.size() + " names=" + (n.isEmpty() ? "none" : String.join(",", n));
  }

  static boolean waitFor(final BooleanSupplier cond, final long ms) throws InterruptedException {
    final long end = System.currentTimeMillis() + ms;
    while (!cond.getAsBoolean()) {
      if (System.currentTimeMillis() > end)
        return false;
      Thread.sleep(50);
    }
    return true;
  }

  static void timer(final String dir) throws Exception {
    final long every = GlobalConfiguration.DUMP_METRICS_EVERY.getValueAsLong();
    check(every == 0, "T0", "dumpMetricsEvery default is 0", "value=" + every);
    check(timerThreads().isEmpty(), "T1", "after reading one setting (dumpMetricsEvery=" + every + ") no timer thread exists", names());

    final DatabaseFactory factory = new DatabaseFactory(dir);
    final Database db = factory.create();
    db.close();
    factory.close();
    check(timerThreads().isEmpty(), "T2", "after a database create and close no timer thread exists", names());

    GlobalConfiguration.DUMP_METRICS_EVERY.setValue(3600L);
    final List<Thread> first = dumpThreads();
    check(first.size() == 1, "T3", "a positive period creates one ArcadeDB-DumpMetrics thread", "dumpThreads=" + first.size() + " " + names());

    GlobalConfiguration.DUMP_METRICS_EVERY.setValue(1800L);
    final boolean firstEnded = first.isEmpty() || waitFor(() -> !first.get(0).isAlive(), 30000);
    check(firstEnded && dumpThreads().size() == 1, "T4", "a second positive write replaces the timer (old one ends, one remains)",
        "oldEnded=" + firstEnded + " dumpThreads=" + dumpThreads().size() + " " + names());

    GlobalConfiguration.DUMP_METRICS_EVERY.setValue(0L);
    waitFor(() -> timerThreads().isEmpty(), 30000);
    check(timerThreads().isEmpty(), "T5", "setting the period back to 0 ends the timer thread", names());

    GlobalConfiguration.DUMP_METRICS_EVERY.setValue(3600L);
    GlobalConfiguration.DUMP_METRICS_EVERY.reset();
    waitFor(() -> timerThreads().isEmpty(), 30000);
    check(timerThreads().isEmpty(), "T6", "reset() of the setting ends the timer thread", names());
  }

  // ---------------------------------------------------------------- #10973
  static float[] unit(final Random r, final int dim) {
    final float[] v = new float[dim];
    double s = 0;
    for (int i = 0; i < dim; i++) {
      v[i] = (float) r.nextGaussian();
      s += v[i] * v[i];
    }
    final float n = (float) Math.sqrt(s);
    for (int i = 0; i < dim; i++)
      v[i] /= n;
    return v;
  }

  static String meta(final String quant, final int dim) {
    return "{\"dimensions\": " + dim + ", \"similarity\": \"COSINE\"" + (quant.equals("NONE") ? "" : ", \"quantization\": \"" + quant + "\"") + "}";
  }

  static void buildGraph(final Database db) {
    for (final IndexInternal i : ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets())
      ((LSMVectorIndex) i).buildVectorGraphNow();
  }

  static void build(final String dir, final String quant, final int n, final int dim) {
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists())
        f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1");
        db.command("sql", "CREATE PROPERTY Doc.id INTEGER");
        db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        final Random r = new Random(7);
        for (int b = 0; b < n; b += 5000) {
          final int s = b;
          db.transaction(() -> {
            for (int i = s; i < Math.min(n, s + 5000); i++)
              db.newDocument("Doc").set("id", i).set("embedding", unit(r, dim)).save();
          });
        }
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + meta(quant, dim));
        buildGraph(db);
      }
    }
  }

  static void query(final String dir, final String mode, final String quant, final int n, final int dim, final int nq) {
    try (DatabaseFactory f = new DatabaseFactory(dir); Database db = f.open()) {
      final LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()[0];
      final String sql = "SELECT @rid AS r FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, " + K + ", { efSearch: " + EF + " })))";
      final Random q = new Random(99);
      idx.findNeighborsFromVector(unit(q, dim), K, EF); // warm-up: loads the graph; the cache is read after it
      final double before = PageManager.INSTANCE.getReadCacheRAM() / 1048576.0;
      for (int i = 0; i < nq; i++) {
        final float[] v = unit(q, dim);
        int rows = 0;
        if (mode.equals("api")) {
          for (final Pair<RID, Float> p : idx.findNeighborsFromVector(v, K, EF))
            rows++; // RIDs and distances only, no record is read
        } else {
          try (ResultSet rs = db.query("sql", sql, v)) {
            while (rs.hasNext()) {
              final Object o = rs.next().getProperty("r"); // only the RID is projected
              if (o instanceof Identifiable)
                rows++;
            }
          }
        }
        if (rows != K)
          throw new IllegalStateException("query " + i + " returned " + rows + " rows");
      }
      final double after = PageManager.INSTANCE.getReadCacheRAM() / 1048576.0;
      System.out.printf(Locale.ROOT, "%nOBS [P] mode=%s quant=%s n=%d dim=%d nq=%d k=%d ef=%d before_mib=%.1f after_mib=%.1f%n", mode, quant, n, dim, nq, K, EF, before, after);
    }
  }

  static Object field(final Object row, final String key) {
    if (row instanceof Map<?, ?> m)
      return m.get(key);
    if (row instanceof Result r)
      return r.getProperty(key);
    return null;
  }

  static Document doc(final Object o) {
    if (o instanceof Document d)
      return d;
    if (o instanceof Identifiable i && i.getRecord() instanceof Document d)
      return d;
    return null;
  }

  static String lit(final float[] v) {
    final StringBuilder b = new StringBuilder("[");
    for (int i = 0; i < v.length; i++)
      b.append(i == 0 ? "" : ", ").append(String.format(Locale.ROOT, "%.6f", v[i]));
    return b.append(']').toString();
  }

  static void shapeOne(final String dir, final String quant) {
    final int n = 300, dim = 16, k = 5;
    final String q = quant + " ";
    try (DatabaseFactory f = new DatabaseFactory(dir + "/" + quant)) {
      if (f.exists())
        f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1");
        db.command("sql", "CREATE PROPERTY Doc.id INTEGER");
        db.command("sql", "CREATE PROPERTY Doc.name STRING");
        db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        final Random r = new Random(11);
        final float[][] vs = new float[n][];
        db.transaction(() -> {
          for (int i = 0; i < n; i++) {
            vs[i] = unit(r, dim);
            db.newDocument("Doc").set("id", i).set("name", "n" + i).set("embedding", vs[i]).save();
          }
        });
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + meta(quant, dim));
        buildGraph(db);

        // S1: the shape our Python bindings test (bindings/python/tests/test_vector.py, near line 594) and our harnesses rely on
        final List<Integer> ids1 = new ArrayList<>();
        String d1;
        boolean ok1 = false;
        try (ResultSet rs = db.query("sql", "SELECT vectorNeighbors('Doc[embedding]', " + lit(vs[0]) + ", " + k + ") as res")) {
          final Object res = rs.hasNext() ? rs.next().getProperty("res") : null;
          if (res instanceof List<?> l && l.size() == k) {
            ok1 = true;
            for (final Object row : l) {
              final Document dd = doc(field(row, "record"));
              final Object dist = field(row, "distance");
              if (dd == null || !(dist instanceof Number) || !(dd.get("name") instanceof String nm) || !nm.equals("n" + dd.get("id")))
                ok1 = false;
              else
                ids1.add(((Number) dd.get("id")).intValue());
            }
          }
          d1 = "rows=" + (res instanceof List<?> l2 ? l2.size() : "none") + " ids=" + ids1;
        }
        check(ok1 && ids1.contains(0), "S1", q + "`SELECT vectorNeighbors(...) as res`: " + k + " rows, each a non-null record with its stored properties and a numeric distance, own vector in the answer", d1);

        // S2: SELECT FROM (SELECT expand(...)) gives the stored properties and the distance
        final List<Integer> ids2 = new ArrayList<>();
        boolean ok2 = true;
        try (ResultSet rs = db.query("sql", "SELECT FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, " + k + ")))", vs[0])) {
          while (rs.hasNext()) {
            final Result row = rs.next();
            final Object id = row.getProperty("id"), nm = row.getProperty("name"), dist = row.getProperty("distance");
            if (!(id instanceof Number) || !(nm instanceof String s) || !s.equals("n" + id) || !(dist instanceof Number) || row.getProperty("embedding") == null)
              ok2 = false;
            else
              ids2.add(((Number) id).intValue());
          }
        }
        check(ok2 && ids2.size() == k && ids2.contains(0), "S2", q + "`SELECT FROM (SELECT expand(vectorNeighbors(...)))`: " + k + " rows with id, name, embedding and distance",
            "rows=" + ids2.size() + " ids=" + ids2);

        // S3: rid-only and rid+distance projections (the case the PR defers the record read for)
        final List<Integer> ids3 = new ArrayList<>();
        boolean ok3 = true;
        try (ResultSet rs = db.query("sql", "SELECT @rid AS r, @type AS t, distance FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, " + k + ")))", vs[0])) {
          while (rs.hasNext()) {
            final Result row = rs.next();
            final Object rid = row.getProperty("r"), t = row.getProperty("t"), dist = row.getProperty("distance");
            // 2026-11-02 diagnosis: S3 failed identically on base and head with no detail; print what each row really holds
            System.out.println("OBS [S3] " + q + "row: names=" + row.getPropertyNames() + " r=" + cls(rid) + " t=" + cls(t) + " distance=" + cls(dist)
                + " isElement=" + row.isElement() + " element=" + row.getElement().map(e -> e.getIdentity() + "/" + e.getTypeName()).orElse("none"));
            final Document dd = rid instanceof Identifiable i ? doc(i) : null;
            if (dd == null || !"Doc".equals(t) || !(dist instanceof Number))
              ok3 = false;
            else
              ids3.add(((Number) dd.get("id")).intValue());
          }
        }
        check(ok3 && ids3.size() == k && ids3.contains(0), "S3", q + "`SELECT @rid AS r, @type AS t, distance FROM (...)`: " + k + " rows, RID resolves to a record, type Doc, numeric distance",
            "rows=" + ids3.size() + " ids=" + ids3);

        // S4: the three shapes agree on the answer (same query, same index)
        check(new TreeSet<>(ids1).equals(new TreeSet<>(ids2)) && new TreeSet<>(ids2).equals(new TreeSet<>(ids3)), "S4", q + "the three shapes return the same set of records", "s1=" + ids1 + " s2=" + ids2 + " s3=" + ids3);
      }
    }
  }

  public static void main(final String[] a) throws Exception {
    final String mode = a[0];
    try {
      switch (mode) {
      case "timer" -> timer(a[1]);
      case "build" -> build(a[1], a[2], Integer.parseInt(a[3]), Integer.parseInt(a[4]));
      case "query" -> query(a[1], a[2], a[3], Integer.parseInt(a[4]), Integer.parseInt(a[5]), Integer.parseInt(a[6]));
      case "shape" -> {
        shapeOne(a[1], "NONE");
        shapeOne(a[1], "INT8");
      }
      default -> throw new IllegalArgumentException("unknown mode " + mode);
      }
    } catch (final Throwable t) {
      fails++;
      System.out.println("CHECK FAIL [X0] mode " + mode + " aborted: " + t);
      t.printStackTrace(System.out);
    }
    System.out.println("RESULT fails=" + fails + " mode=" + mode + " java=" + System.getProperty("java.version"));
    System.exit(0);
  }
  static String cls(final Object o) { return o == null ? "null" : o.getClass().getSimpleName() + ":" + o; }
}
