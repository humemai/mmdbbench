import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;

/**
 * Deterministic two-transaction interleavings on one record of a given size. Each transaction appends a token to
 * s and increments n. Expected: either both commits survive (n=2, both tokens) or the later commit fails with a
 * ConcurrentModificationException (n=1).
 */
public class H1Det2 {
  static Database db;
  static ExecutorService A = Executors.newSingleThreadExecutor(), B = Executors.newSingleThreadExecutor();

  static <T> T on(ExecutorService ex, Callable<T> c) throws Exception {
    try {
      return ex.submit(c).get(60, TimeUnit.SECONDS);
    } catch (ExecutionException e) {
      throw (Exception) e.getCause();
    }
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE D");
    int g = Integer.parseInt(a[1]);
    int lo = Integer.parseInt(a[2]), hi = Integer.parseInt(a[3]), step = Integer.parseInt(a[4]);
    boolean third = a.length > 5 && a[5].equals("third");
    List<Integer> sl = new ArrayList<>(); for (int x = lo; x <= hi; x += step) sl.add(x);
    int[] sizes = sl.stream().mapToInt(Integer::intValue).toArray();
    String GA = ",A" + "a".repeat(g), GB = ",B" + "b".repeat(g);
    int fails = 0;
    String[] orders = {"V1", "V2", "V3"};
    for (int others : new int[] {0, 3}) {
      for (int size : sizes) {
        for (String order : orders) {
          RID[] rid = new RID[2];
          db.transaction(() -> {
            for (int i = 0; i < others; i++) rid[1] = db.newVertex("D").set("n", 0).set("s", "o".repeat(200)).save().getIdentity();
            rid[0] = db.newVertex("D").set("n", 0).set("s", "x".repeat(size)).save().getIdentity();
            for (int i = 0; i < others; i++) db.newVertex("D").set("n", 0).set("s", "o".repeat(200)).save();
          });
          final RID r = rid[0];
          String result;
          MutableVertex[] va = new MutableVertex[1];
          String aErr = "-", bErr = "-";
          try {
            if (order.equals("V1")) {
              on(A, () -> { db.begin(); va[0] = db.lookupByRID(r, true).asVertex().modify(); va[0].set("n", va[0].getInteger("n") + 1); va[0].set("s", va[0].getString("s") + GA); va[0].save(); return null; });
            } else if (order.equals("V2")) {
              on(A, () -> { db.begin(); va[0] = db.lookupByRID(r, true).asVertex().modify(); return null; });
            } else {
              on(A, () -> { db.begin(); db.lookupByRID(r, true).asVertex().getString("s"); return null; });
            }
            try {
              on(B, () -> { db.begin(); MutableVertex v = db.lookupByRID(r, true).asVertex().modify(); v.set("n", v.getInteger("n") + 1); v.set("s", v.getString("s") + GB); v.save(); db.commit(); return null; });
            } catch (Exception e) { bErr = e.getClass().getSimpleName(); on(B, () -> { if (db.isTransactionActive()) db.rollback(); return null; }); }
            if (third && others > 0) {
              final RID other = rid[1];
              try {
                on(B, () -> { db.begin(); MutableVertex v = db.lookupByRID(other, true).asVertex().modify(); v.set("n", v.getInteger("n") + 1); v.save(); db.commit(); return null; });
              } catch (Exception e) { System.out.println("third failed: " + e); e.printStackTrace(System.out); on(B, () -> { if (db.isTransactionActive()) db.rollback(); return null; }); }
            }
            try {
              on(A, () -> {
                if (order.equals("V2")) { va[0].set("n", va[0].getInteger("n") + 1); va[0].set("s", va[0].getString("s") + GA); va[0].save(); }
                else if (order.equals("V3")) { MutableVertex v = db.lookupByRID(r, true).asVertex().modify(); v.set("n", v.getInteger("n") + 1); v.set("s", v.getString("s") + GA); v.save(); }
                db.commit(); return null; });
            } catch (Exception e) { aErr = e.getClass().getSimpleName(); on(A, () -> { if (db.isTransactionActive()) db.rollback(); return null; }); }
          } catch (Exception e) {
            aErr = "setup " + e;
          }
          Vertex v = db.lookupByRID(r, true).asVertex();
          String s = v.getString("s");
          String tail = s.substring(Math.max(0, s.length() - 6));
          int commits = (aErr.equals("-") ? 1 : 0) + (bErr.equals("-") ? 1 : 0);
          boolean ok = v.getInteger("n") == commits && s.length() == size + (2 + g) * commits;
          if (!ok) fails++;
          if (!ok || a.length > 6)
          System.out.printf("others=%d size=%-6d %s  A=%-32s B=%-32s n=%d len=%d tail=%s %s%n", others, size, order, aErr, bErr, v.getInteger("n"), s.length(), tail, ok ? "OK" : "FAIL");
        }
      }
    }
    System.out.println("RESULT fails=" + fails + " of " + sizes.length * 6 + (fails == 0 ? " OK" : " FAIL"));
    A.shutdown(); B.shutdown();
    db.close();
  }
}
