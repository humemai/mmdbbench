import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;

/**
 * Deterministic search for the slot-merge lost update on growing records. K records of size S share a fresh bucket's
 * first page. A updates record i (n+1, append gA), B updates record j (n+1, append gB) and commits first, A commits.
 * Order "early": A saves before B commits. Order "late": A only reads before B commits, then modifies and commits.
 * args: db kind(vertex|doc) [verbose]
 */
public class H1Det5 {
  static Database db;
  static ExecutorService A = Executors.newSingleThreadExecutor(), B = Executors.newSingleThreadExecutor();

  static <T> T on(ExecutorService ex, Callable<T> c) throws Exception {
    try { return ex.submit(c).get(60, TimeUnit.SECONDS); } catch (ExecutionException e) { throw (Exception) e.getCause(); }
  }

  public static void main(String[] a) throws Exception {
    boolean vertex = a[1].equals("vertex");
    boolean verbose = a.length > 2;
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    int K = 4, combos = 0, bad = 0, typeSeq = 0;
    int[] sizes = {10000, 15000, 15800};
    int[] grows = {0, 2000, 20000, 60000};
    for (int S : sizes)
      for (int i = 0; i < K; i++)
        for (int j = 0; j < K; j++)
          for (int gA : grows)
            for (int gB : grows)
              for (String order : new String[] {"early", "late"}) {
                String t = "T" + (typeSeq++);
                db.command("sql", (vertex ? "CREATE VERTEX TYPE " : "CREATE DOCUMENT TYPE ") + t + " BUCKETS 1");
                RID[] r = new RID[K];
                db.transaction(() -> { for (int x = 0; x < K; x++) r[x] = (vertex ? db.newVertex(t) : db.newDocument(t)).set("n", 0).set("s", "x".repeat(S)).save().getIdentity(); });
                final int fi = i, fj = j, fgA = gA, fgB = gB;
                Document[] seen = new Document[1];
                on(A, () -> {
                  db.begin();
                  seen[0] = db.lookupByRID(r[fi], true).asDocument();
                  if (order.equals("early")) { MutableDocument d = seen[0].modify(); d.set("n", seen[0].getInteger("n") + 1); d.set("s", seen[0].getString("s") + "a".repeat(fgA)); d.save(); }
                  return null;
                });
                String bOut = "ok";
                try {
                  on(B, () -> { db.begin(); MutableDocument d = db.lookupByRID(r[fj], true).asDocument().modify(); d.set("n", d.getInteger("n") + 1); d.set("s", d.getString("s") + "b".repeat(fgB)); d.save(); db.commit(); return null; });
                } catch (Exception e) { bOut = e.getClass().getSimpleName(); on(B, () -> { if (db.isTransactionActive()) db.rollback(); return null; }); }
                String aOut = "ok";
                try {
                  on(A, () -> {
                    if (order.equals("late")) { MutableDocument d = seen[0].modify(); d.set("n", seen[0].getInteger("n") + 1); d.set("s", seen[0].getString("s") + "a".repeat(fgA)); d.save(); }
                    db.commit();
                    return null;
                  });
                } catch (Exception e) { aOut = e.getClass().getSimpleName(); on(A, () -> { if (db.isTransactionActive()) db.rollback(); return null; }); }
                // expected state
                int[] wantN = new int[K]; int[] wantLen = new int[K];
                Arrays.fill(wantLen, S);
                boolean aOk = aOut.equals("ok"), bOk = bOut.equals("ok");
                if (bOk) { wantN[fj]++; wantLen[fj] += fgB; }
                if (aOk) { wantN[fi]++; wantLen[fi] += fgA; }
                StringBuilder problems = new StringBuilder();
                for (int x = 0; x < K; x++) {
                  try {
                    Document d = db.lookupByRID(r[x], true).asDocument();
                    int n = d.getInteger("n"), len = d.getString("s").length();
                    if (n != wantN[x] || len != wantLen[x]) problems.append(" r").append(x).append(": n=").append(n).append("/").append(wantN[x]).append(" len=").append(len).append("/").append(wantLen[x]);
                    // content check: s must be x* then the appended letters in commit order
                    String s = d.getString("s");
                    for (int c = 0; c < S; c++) if (s.charAt(c) != 'x') { problems.append(" r").append(x).append(" corrupt prefix"); break; }
                  } catch (Exception e) { problems.append(" r").append(x).append(": ").append(e.getClass().getSimpleName()); }
                }
                combos++;
                if (problems.length() > 0) bad++;
                if (problems.length() > 0 || verbose)
                  System.out.printf("S=%d i=%d j=%d gA=%d gB=%d %s A=%s B=%s%s%n", S, fi, fj, fgA, fgB, order, aOut, bOut, problems.length() > 0 ? " PROBLEM" + problems : "");
                db.command("sql", "DROP TYPE " + t + " UNSAFE");
              }
    System.out.println("RESULT " + (vertex ? "vertex" : "doc") + " combos=" + combos + " bad=" + bad);
    A.shutdown(); B.shutdown();
    db.close();
  }
}
