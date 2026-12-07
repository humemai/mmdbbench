// REMOVE WHEN: the verdict of the allocation study of PR 11324 is posted on ArcadeData/arcadedb#11323 and recorded in DECISIONS.md (README in this folder).
// AllocProbe: bytes allocated per indexed point lookup, SQL (control) and openCypher, on the calling thread. java AllocProbe <dbDir> <n> [warm-up lookups W, default 300000] [lookups per window N, default 100000] [windows R, default 5]
// Same dataset, schema, index, statements and fixed-seed lookup order as LookupProbe.java of ../pr11324-cypher-lookup-ab-laptop-20261105 (200000 vertices of type V, LONG id, UNIQUE index, ids i * 7 + 1; N distinct ids in one fixed-seed order).
// Per language (SQL first, then Cypher, as LookupProbe): W warm-up lookups (the first W / N passes of the id order), then R consecutive windows of N lookups. Around each window:
//   com.sun.management.ThreadMXBean.getThreadAllocatedBytes(<this thread>) before and after; the per-window figure is delta / N. The per-JVM figure is the MEDIAN of the R windows (RESULT line, the only figure the verdict reads).
// Output: "RESULT <label> <number> B" lines (label ends in "bytes per op"), "WINDOWS <label> v1 v2 ..." (the R window figures, info), "CHECK ok" lines (every lookup of every window returned exactly its row),
//   and the info figure "all-thread" (sum over all live threads of getThreadAllocatedBytes, same windows: shows work done by other threads; never decides).
// Only the engine public API: the same source compiles against every build. No timing is read.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Map;
import java.util.Random;

public class AllocProbe {
  /** Drains the result set; returns the id of its single row, or -1 when it has no row or more than one. */
  static long one(final ResultSet rs) { long id = -1; int c = 0; while (rs.hasNext()) { final Result r = rs.next(); c++; id = ((Number) r.getProperty("id")).longValue(); } rs.close(); return c == 1 ? id : -1; }
  static double median(final double[] v) { final double[] s = v.clone(); Arrays.sort(s); return s[s.length / 2]; }
  static void res(final String label, final double v) { System.out.printf("RESULT %s %.3f B%n", label, v); }
  static void chk(final String what, final boolean ok) { System.out.println(ok ? "CHECK ok " + what : "CHECK BAD " + what); }
  static long allThreads(final com.sun.management.ThreadMXBean mx) { final long[] ids = mx.getAllThreadIds(); long s = 0; for (final long b : mx.getThreadAllocatedBytes(ids)) if (b > 0) s += b; return s; }

  public static void main(final String[] a) {
    final int n = Integer.parseInt(a[1]); final int W = a.length > 2 ? Integer.parseInt(a[2]) : 300000; final int NQ = a.length > 3 ? Integer.parseInt(a[3]) : 100000; final int R = a.length > 4 ? Integer.parseInt(a[4]) : 5;
    final com.sun.management.ThreadMXBean mx = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
    if (!mx.isThreadAllocatedMemorySupported()) { System.out.println("CHECK BAD thread allocated memory not supported"); System.exit(3); }
    mx.setThreadAllocatedMemoryEnabled(true);
    final long tid = Thread.currentThread().threadId();
    System.out.println("# engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", n=" + n + ", warmup " + W + ", window " + NQ + " lookups x " + R + " windows");
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE PROPERTY V.id LONG"); db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    for (int s = 0; s < n; s += 20000) { db.begin(); for (int i = s; i < Math.min(n, s + 20000); i++) db.newVertex("V").set("id", (long) i * 7 + 1).save(); db.commit(); }
    // fixed-seed order: NQ distinct vertices out of n (partial Fisher-Yates), the same for every language, window and arm (as LookupProbe)
    final Random rng = new Random(42); final int[] perm = new int[n]; for (int i = 0; i < n; i++) perm[i] = i;
    final long[] ids = new long[NQ]; for (int i = 0; i < NQ; i++) { final int j = i + rng.nextInt(n - i); final int t = perm[i]; perm[i] = perm[j]; perm[j] = t; ids[i] = (long) perm[i] * 7 + 1; }
    for (int lang = 0; lang < 2; lang++) {
      final String q = lang == 0 ? "SELECT FROM V WHERE id = ?" : "MATCH (n:V {id: $id}) RETURN n.id AS id", name = lang == 0 ? "SQL" : "Cypher";
      boolean ok = true;
      for (int i = 0; i < W; i++) {   // warm-up: the id order repeated, no figure taken
        final long id = ids[i % NQ];
        final long got = lang == 0 ? one(db.query("sql", q, id)) : one(db.query("opencypher", q, Map.of("id", id)));
        ok &= got == id;
      }
      final double[] win = new double[R], winAll = new double[R];
      for (int w = 0; w < R; w++) {
        final long b0 = mx.getThreadAllocatedBytes(tid), a0 = allThreads(mx);
        for (int i = 0; i < NQ; i++) {
          final long got = lang == 0 ? one(db.query("sql", q, ids[i])) : one(db.query("opencypher", q, Map.of("id", ids[i])));
          ok &= got == ids[i];
        }
        final long b1 = mx.getThreadAllocatedBytes(tid), a1 = allThreads(mx);
        win[w] = (double) (b1 - b0) / NQ; winAll[w] = (double) (a1 - a0) / NQ;
      }
      chk(name + " point lookup, every lookup returned its row", ok);
      final StringBuilder sb = new StringBuilder("WINDOWS " + name + " lookup bytes per op"); for (final double v : win) sb.append(String.format(" %.3f", v)); System.out.println(sb);
      res(name + " lookup bytes per op", median(win));
      res(name + " lookup all-thread bytes per op", median(winAll));
    }
    db.close();
    System.exit(0);
  }
}
