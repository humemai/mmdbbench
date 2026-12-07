// REMOVE WHEN: the indexed point-lookup regression between e5040d0339 and d9faba8ca3 is bisected, filed (or ruled out) and verified (README in this folder).
// LookupProbe: a lower-variance version of WatchProbe's lookup mode (java LookupProbe <dbDir> <n> [passes, default 10] [lookups per pass, default 100000]).
// Sizing (2026-10-24): 5 x 30000 gave a warm-pass CV of 8.8% (SQL) over 6 untimed runs, 10 x 100000 gave 1.5%; one run takes about 16 s.
// Same schema (vertex type V, LONG id, UNIQUE index, ids i * 7 + 1), n vertices built once per run. Then, for SQL and for openCypher, PASSES passes of LOOKUPS point lookups by id
// from ONE fixed-seed random order (the same order for both languages and, being fixed-seed, for both arms), each pass timed as a total. Per language three figures:
//   first pass   total of pass 1 in ms (cold: JIT, caches)
//   warm passes median   median of the totals of passes 3..PASSES in ms (the gating figure for SQL)
//   warm median latency   p50 of the single lookups of passes 3..PASSES in us
// Output: "RESULT <label> <number> <unit>" lines (tools/ab.py input through ab_jsonl.py; labels carry no digits) and "CHECK ok" lines (every lookup returned exactly its row).
// Only the engine public API: the same source compiles against every build.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.Arrays;
import java.util.Map;
import java.util.Random;

public class LookupProbe {
  /** Drains the result set; returns the id of its single row, or -1 when it has no row or more than one. */
  static long one(final ResultSet rs) { long id = -1; int c = 0; while (rs.hasNext()) { final Result r = rs.next(); c++; id = ((Number) r.getProperty("id")).longValue(); } rs.close(); return c == 1 ? id : -1; }
  static double median(final double[] v) { final double[] s = v.clone(); Arrays.sort(s); return s[s.length / 2]; }
  static void res(final String label, final double v, final String unit) { System.out.printf("RESULT %s %.3f %s%n", label, v, unit); }
  static void chk(final String what, final boolean ok) { System.out.println(ok ? "CHECK ok " + what : "CHECK BAD " + what); }

  public static void main(final String[] a) {
    final int n = Integer.parseInt(a[1]); final int PASSES = a.length > 2 ? Integer.parseInt(a[2]) : 10; final int NQ = a.length > 3 ? Integer.parseInt(a[3]) : 100000;
    System.out.println("# engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", n=" + n + ", passes " + PASSES + " x " + NQ + " lookups");
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE PROPERTY V.id LONG"); db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    for (int s = 0; s < n; s += 20000) { db.begin(); for (int i = s; i < Math.min(n, s + 20000); i++) db.newVertex("V").set("id", (long) i * 7 + 1).save(); db.commit(); }
    // fixed-seed order: NQ distinct vertices out of n (partial Fisher-Yates), the same for every language, pass and arm
    final Random rng = new Random(42); final int[] perm = new int[n]; for (int i = 0; i < n; i++) perm[i] = i;
    final long[] ids = new long[NQ]; for (int i = 0; i < NQ; i++) { final int j = i + rng.nextInt(n - i); final int t = perm[i]; perm[i] = perm[j]; perm[j] = t; ids[i] = (long) perm[i] * 7 + 1; }
    for (int lang = 0; lang < 2; lang++) {
      final String q = lang == 0 ? "SELECT FROM V WHERE id = ?" : "MATCH (n:V {id: $id}) RETURN n.id AS id", name = lang == 0 ? "SQL" : "Cypher";
      final double[] tot = new double[PASSES]; final double[] lat = new double[(PASSES - 2) * NQ]; boolean ok = true; int li = 0;
      for (int p = 0; p < PASSES; p++) {
        final long T0 = System.nanoTime();
        for (int i = 0; i < NQ; i++) {
          final long t0 = System.nanoTime();
          final long got = lang == 0 ? one(db.query("sql", q, ids[i])) : one(db.query("opencypher", q, Map.of("id", ids[i])));
          final long dt = System.nanoTime() - t0;
          ok &= got == ids[i];
          if (p >= 2) lat[li++] = dt / 1e3;
        }
        tot[p] = (System.nanoTime() - T0) / 1e6;
      }
      chk(name + " point lookup, every lookup returned its row", ok);
      res(name + " lookup first pass", tot[0], "ms");
      res(name + " lookup warm passes median", median(Arrays.copyOfRange(tot, 2, PASSES)), "ms");
      res(name + " lookup warm median latency", median(lat), "us");
    }
    db.close();
    System.exit(0);
  }
}
