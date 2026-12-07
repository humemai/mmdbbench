import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;
import java.util.*;

/**
 * Layout and plan probe for the best-practice questions (2026-10-04). Orientation only: the
 * deterministic outputs (PROFILE block counters, plan text) are the point; timings on low-power
 * cores are not cited.
 *
 *   ts <shards|0> <compactionIntervalHours|0>   TSBS-shaped TIMESERIES type, 100 hosts x 25,920 samples
 *   graph <UNIQUE|UNIQUE_HASH>                  10,000 Person vertices, Cypher point lookup by id
 */
public class BestPracticeProbe {
  static final long T0 = 1767225600000L; // 2026-01-01T00:00:00Z in ms, the lane's T0
  static final int HOSTS = 100, PER_HOST = 25_920, STEP_MS = 10_000, CHUNK = 100_000;

  public static void main(String[] a) throws Exception {
    String mode = a[0];
    String path = "/data/db-" + mode + "-" + String.join("-", Arrays.copyOfRange(a, 1, a.length));
    deleteRecursively(new File(path));
    try (DatabaseFactory f = new DatabaseFactory(path); Database db = f.create()) {
      if (mode.equals("ts"))
        ts(db, Integer.parseInt(a[1]), Integer.parseInt(a[2]));
      else
        graph(db, a[1]);
    }
  }

  static void ts(Database db, int shards, int ciHours) throws Exception {
    String ddl = "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE)"
        + (shards > 0 ? " SHARDS " + shards : "") + (ciHours > 0 ? " COMPACTION_INTERVAL " + ciHours + " HOURS" : "");
    System.out.println("DDL " + ddl);
    db.command("sql", ddl);
    Random r = new Random(42);
    long n = (long) HOSTS * PER_HOST;
    long[] ts = new long[CHUNK];
    Object[] host = new Object[CHUNK], uu = new Object[CHUNK], us = new Object[CHUNK], ui = new Object[CHUNK];
    int k = 0;
    long t0 = System.nanoTime();
    for (int step = 0; step < PER_HOST; step++)          // time-major, as the TSBS corpus is
      for (int h = 0; h < HOSTS; h++) {
        ts[k] = T0 + (long) step * STEP_MS;
        host[k] = "host_" + h;
        uu[k] = r.nextDouble() * 100; us[k] = r.nextDouble() * 100; ui[k] = r.nextDouble() * 100;
        if (++k == CHUNK) {
          db.async().appendSamples("Point", ts.clone(), host.clone(), uu.clone(), us.clone(), ui.clone());
          k = 0;
        }
      }
    if (k > 0)
      db.async().appendSamples("Point", Arrays.copyOf(ts, k), Arrays.copyOf(host, k), Arrays.copyOf(uu, k),
          Arrays.copyOf(us, k), Arrays.copyOf(ui, k));
    db.async().waitCompletion();
    System.out.printf("LOADED %d samples in %.1f s%n", n, (System.nanoTime() - t0) / 1e9);
    try (ResultSet rs = db.command("sql", "COMPACT TIMESERIES TYPE Point")) {
      while (rs.hasNext()) System.out.println("COMPACT " + rs.next().toJSON());
    }
    try (ResultSet rs = db.query("sql", "SELECT name, shards, compactionBucketIntervalMs FROM schema:types WHERE name = 'Point'")) {
      while (rs.hasNext()) System.out.println("SCHEMA " + rs.next().toJSON());
    } catch (Exception e) { System.out.println("SCHEMA n/a " + e.getMessage()); }
    long a = T0, b = T0 + 43_200_000L;
    String qGlobal = "SELECT ts.timeBucket('1h', ts) AS h, avg(uu) AS v FROM Point WHERE ts >= " + a + " AND ts < " + b
        + " GROUP BY h ORDER BY h";
    String qLast = "SELECT ts, uu FROM Point WHERE host = 'host_7' ORDER BY ts DESC LIMIT 1";
    profile(db, qGlobal);
    try (ResultSet rs = db.query("sql", qGlobal)) {
      StringBuilder sb = new StringBuilder();
      while (rs.hasNext()) { Result row = rs.next(); sb.append(row.getProperty("h").toString()).append('=').append(String.format("%.9f", ((Number) row.getProperty("v")).doubleValue())).append(';'); }
      System.out.println("ANSWER q_global " + sb + " hash=" + Integer.toHexString(sb.toString().hashCode()));
    }
    time(db, "q_global", qGlobal, 300);
    time(db, "q_last", qLast, 300);
  }

  static void graph(Database db, String indexKind) {
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE PROPERTY Person.id LONG");
    db.command("sql", "CREATE PROPERTY Person.name STRING");
    db.command("sql", "CREATE PROPERTY Person.age INTEGER");
    db.command("sql", "CREATE INDEX ON Person (id) " + indexKind);
    Random r = new Random(7);
    db.begin();
    for (int i = 0; i < 10_000; i++) {
      long id = 1000L + i * 37L;
      db.newVertex("Person").set("id", id).set("name", "p" + i).set("age", 20 + r.nextInt(40)).save();
      if (i % 5000 == 4999) { db.commit(); db.begin(); }
    }
    db.commit();
    String q = "MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age";
    try (ResultSet rs = db.query("opencypher", "PROFILE " + q, Map.of("id", 1000L + 37L * 123))) {
      while (rs.hasNext()) rs.next();
      rs.getExecutionPlan().ifPresent(p -> System.out.println("PLAN\n" + p.prettyPrint(0, 2)));
    } catch (Exception e) { System.out.println("PROFILE n/a: " + e); }
    try (ResultSet rs = db.query("sql", "SELECT name, type, typeName FROM schema:indexes")) {
      while (rs.hasNext()) System.out.println("INDEX " + rs.next().toJSON());
    }
    for (int round = 0; round < 3; round++) {
      long[] lat = new long[20_000];
      int found = 0;
      for (int i = 0; i < lat.length; i++) {
        long id = 1000L + 37L * r.nextInt(10_000);
        long s = System.nanoTime();
        try (ResultSet rs = db.query("opencypher", q, Map.of("id", id))) {
          while (rs.hasNext()) { rs.next(); found++; }
        }
        lat[i] = System.nanoTime() - s;
      }
      Arrays.sort(lat);
      System.out.printf("GRAPH %s round %d p50 %.1f us p99 %.1f us found %d%n", indexKind, round, lat[lat.length / 2] / 1e3,
          lat[(int) (lat.length * 0.99)] / 1e3, found);
    }
  }

  static void profile(Database db, String q) {
    try (ResultSet rs = db.query("sql", "PROFILE " + q)) {
      while (rs.hasNext()) {
        Result row = rs.next();
        Object s = row.getProperty("executionPlanAsString");
        if (s != null) System.out.println("PROFILE\n" + s);
      }
      rs.getExecutionPlan().ifPresent(p -> System.out.println("PLAN\n" + p.prettyPrint(0, 2)));
    }
  }

  static void time(Database db, String name, String q, int n) {
    long[] lat = new long[n];
    int rows = 0;
    for (int i = 0; i < n; i++) {
      long s = System.nanoTime();
      try (ResultSet rs = db.query("sql", q)) {
        while (rs.hasNext()) { rs.next(); rows++; }
      }
      lat[i] = System.nanoTime() - s;
    }
    Arrays.sort(lat);
    System.out.printf("TIME %s p50 %.3f ms p99 %.3f ms rows/run %d%n", name, lat[n / 2] / 1e6, lat[(int) (n * 0.99)] / 1e6, rows / n);
  }

  static void deleteRecursively(File f) {
    if (!f.exists()) return;
    File[] c = f.listFiles();
    if (c != null) for (File x : c) deleteRecursively(x);
    f.delete();
  }
}
