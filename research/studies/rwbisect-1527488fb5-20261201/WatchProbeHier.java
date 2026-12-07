// rwbisect-1527488fb5-20261201 copy of ../regression-sweep-1527488fb5-laptop-20261201-full/WatchProbe.java, changed only in the class name and the vector METADATA: -Dwatch.addHierarchy=true|false adds "addHierarchy" (unset: the sweep's DDL, the engine default).
// REMOVE WHEN: the campaign ends (December) and regression-watch is retired (README in ../).
// WatchProbe: the short sweep's engine figures that no older program covers, one mode per fresh JVM (java WatchProbe <dbDir> <mode> <n>):
//   sql     n vertices (g = i % 100, b random 0..999, unscanned): COUNT with a filter, GROUP BY g with count and sum; p50 of 15 after 5
//   lookup  n vertices with a UNIQUE index on id: point lookup by id, SQL and openCypher; p50 per lookup (us) and the total of 3000 (ms)
//   insert  UNIQUE index created first, then n vertices in transactions of 20000: bulk insert time (ms)
//   vector  n vectors of 64 floats, LSM_VECTOR EUCLIDEAN: index build (ms), top-10 search p50 (ms) and the total of 300 searches (ms)
// Output: "RESULT <label> <number> <unit>" lines (tools/ab.py input through ab_jsonl.py) and "CHECK ok" lines (answers against a Java oracle).
// Only the engine public API: the same source compiles against every build (SQL/Cypher statements, db.newVertex, db.query).
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.Arrays;
import java.util.Map;
import java.util.Random;

public class WatchProbeHier {
  static long drain(final ResultSet rs) { long c = 0; while (rs.hasNext()) { rs.next(); c++; } rs.close(); return c; }
  static double p50(final double[] v) { final double[] s = v.clone(); Arrays.sort(s); return s[s.length / 2]; }
  static void res(final String label, final double v, final String unit) { System.out.printf("RESULT %s %.3f %s%n", label, v, unit); }
  static void chk(final String what, final boolean ok) { System.out.println(ok ? "CHECK ok " + what : "CHECK BAD " + what); }

  public static void main(final String[] a) {
    final String mode = a[1]; final int n = Integer.parseInt(a[2]);
    System.out.println("# engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", mode " + mode + ", n=" + n);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    final Random rng = new Random(42);
    switch (mode) {
      case "sql": {
        db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE PROPERTY V.g LONG"); db.command("sql", "CREATE PROPERTY V.b LONG"); db.command("sql", "CREATE PROPERTY V.v LONG");
        final long[] cnt = new long[100], sum = new long[100]; long above = 0;
        for (int s = 0; s < n; s += 20000) {
          db.begin();
          for (int i = s; i < Math.min(n, s + 20000); i++) {
            final long b = rng.nextInt(1000), v = rng.nextInt(1000), g = i % 100;
            db.newVertex("V").set("g", g, "b", b, "v", v).save(); cnt[(int) g]++; sum[(int) g] += v; if (b > 900) above++;
          }
          db.commit();
        }
        final String[] qs = { "SELECT count(*) AS c FROM V WHERE b > 900", "SELECT g, count(*) AS c, sum(v) AS s FROM V GROUP BY g" };
        final String[] names = { "SQL filter count (scan)", "SQL group by g, count and sum" };
        for (int q = 0; q < 2; q++) {
          final double[] t = new double[15];
          for (int r = 0; r < 20; r++) {
            final long t0 = System.nanoTime(); final ResultSet rs = db.query("sql", qs[q]); long first = -1, groups = 0; boolean ok = true;
            while (rs.hasNext()) { final Result row = rs.next(); groups++; if (q == 0) first = ((Number) row.getProperty("c")).longValue();
              else { final int g = ((Number) row.getProperty("g")).intValue(); ok &= ((Number) row.getProperty("c")).longValue() == cnt[g] && ((Number) row.getProperty("s")).longValue() == sum[g]; } }
            rs.close(); final double ms = (System.nanoTime() - t0) / 1e6;
            if (r >= 5) t[r - 5] = ms;
            if (r == 0) chk(names[q], q == 0 ? first == above : ok && groups == 100);
          }
          res(names[q] + " p50", p50(t), "ms");
        }
        break;
      }
      case "lookup": {
        db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE PROPERTY V.id LONG"); db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
        for (int s = 0; s < n; s += 20000) { db.begin(); for (int i = s; i < Math.min(n, s + 20000); i++) db.newVertex("V").set("id", (long) i * 7 + 1).save(); db.commit(); }
        final int NQ = 3000; final long[] ids = new long[NQ]; for (int i = 0; i < NQ; i++) ids[i] = (long) rng.nextInt(n) * 7 + 1;
        for (int lang = 0; lang < 2; lang++) {
          final String sql = lang == 0 ? "SELECT FROM V WHERE id = ?" : "MATCH (n:V {id: $id}) RETURN n.id AS id", name = lang == 0 ? "SQL" : "Cypher";
          for (int w = 0; w < 600; w++) drain(lang == 0 ? db.query("sql", sql, ids[w % NQ]) : db.query("opencypher", sql, Map.of("id", ids[w % NQ])));
          final double[] t = new double[NQ]; boolean ok = true; final long T0 = System.nanoTime();
          for (int i = 0; i < NQ; i++) { final long t0 = System.nanoTime(); ok &= drain(lang == 0 ? db.query("sql", sql, ids[i]) : db.query("opencypher", sql, Map.of("id", ids[i]))) == 1; t[i] = (System.nanoTime() - t0) / 1e3; }
          final double tot = (System.nanoTime() - T0) / 1e6;
          chk(name + " point lookup, one row each", ok);
          res(name + " point lookup by indexed id p50", p50(t), "us"); res(name + " point lookup by indexed id, total of 3000", tot, "ms");
        }
        break;
      }
      case "insert": {
        db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE PROPERTY V.id LONG"); db.command("sql", "CREATE PROPERTY V.name STRING"); db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
        final long t0 = System.nanoTime();
        for (int s = 0; s < n; s += 20000) { db.begin(); for (int i = s; i < Math.min(n, s + 20000); i++) db.newVertex("V").set("id", (long) i * 7919 % 2147483629L + i, "name", "v" + i).save(); db.commit(); }
        res("bulk insert with a unique index", (System.nanoTime() - t0) / 1e6, "ms");
        chk("insert count " + n, drainCount(db, "SELECT count(*) AS c FROM V") == n);
        break;
      }
      case "vector": {
        final int DIM = 64;
        db.command("sql", "CREATE DOCUMENT TYPE VV"); db.command("sql", "CREATE PROPERTY VV.id INTEGER"); db.command("sql", "CREATE PROPERTY VV.vec ARRAY_OF_FLOATS");
        for (int s = 0; s < n; s += 5000) { db.begin(); for (int j = s; j < Math.min(n, s + 5000); j++) { final float[] v = new float[DIM]; for (int d = 0; d < DIM; d++) v[d] = rng.nextFloat(); db.newDocument("VV").set("id", j, "vec", v).save(); } db.commit(); }
        final long t0 = System.nanoTime();
        db.command("sql", "CREATE INDEX ON VV (vec) LSM_VECTOR METADATA {\"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\"" + (System.getProperty("watch.addHierarchy") == null ? "" : ", \"addHierarchy\": " + Boolean.getBoolean("watch.addHierarchy")) + "}");
        res("vector index build", (System.nanoTime() - t0) / 1e6, "ms");
        final int NQ = 300; final float[][] qs = new float[NQ][DIM]; for (final float[] q : qs) for (int d = 0; d < DIM; d++) q[d] = rng.nextFloat();
        String fn = "vector.neighbors";
        try { drain(db.query("sql", "SELECT " + fn + "('VV[vec]', ?, 10) AS r", (Object) qs[0])); } catch (final Exception e) { fn = "vectorNeighbors"; drain(db.query("sql", "SELECT " + fn + "('VV[vec]', ?, 10) AS r", (Object) qs[0])); }
        System.out.println("# search function " + fn);
        for (int w = 0; w < 50; w++) drain(db.query("sql", "SELECT " + fn + "('VV[vec]', ?, 10) AS r", (Object) qs[w]));
        final double[] t = new double[NQ]; boolean ok = true; final long T0 = System.nanoTime();
        for (int i = 0; i < NQ; i++) { final long s0 = System.nanoTime(); final ResultSet rs = db.query("sql", "SELECT " + fn + "('VV[vec]', ?, 10) AS r", (Object) qs[i]);
          ok &= rs.hasNext() && rs.next().getProperty("r") != null; rs.close(); t[i] = (System.nanoTime() - s0) / 1e6; }
        chk("vector search returns a result", ok);
        res("vector search top-10 p50", p50(t), "ms"); res("vector search top-10, total of 300", (System.nanoTime() - T0) / 1e6, "ms");
        break;
      }
      default: System.out.println("unknown mode " + mode); System.exit(2);
    }
    db.close();
    System.exit(0);
  }

  static long drainCount(final Database db, final String q) { final ResultSet rs = db.query("sql", q); final long c = ((Number) rs.next().getProperty("c")).longValue(); rs.close(); return c; }
}
