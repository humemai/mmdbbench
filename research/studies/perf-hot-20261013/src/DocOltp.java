import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * The documents lane's OLTP mix on the lane's schema (l1_tpc.py ArcadeTPC: Part, OrderNew, Payment with UNIQUE_HASH ids), the lane's statement texts
 * verbatim, one transaction per operation (begin, statements, commit), named bound parameters as the bindings pass them.
 *
 *   java DocOltp <dbDir> <parts> <ops> <passes> [loop]      one RESULT line per phase: total ms of <ops> operations (median over passes)
 * Engine settings via -D (arcadedb.txWalFlush=0 is the relaxed class). "loop" runs the new-order phase until killed, for JFR.
 */
public class DocOltp {
  public static void main(String[] a) throws Exception {
    System.out.println("ENGINE " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java "
        + System.getProperty("java.version") + " cpus " + Runtime.getRuntime().availableProcessors());
    final int parts = Integer.parseInt(a[1]), ops = Integer.parseInt(a[2]), passes = Integer.parseInt(a[3]);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    try (Database db = f.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE Part");
      db.command("sql", "CREATE PROPERTY Part.p_partkey LONG");
      db.command("sql", "CREATE INDEX ON Part (p_partkey) UNIQUE_HASH");
      db.command("sql", "CREATE DOCUMENT TYPE OrderNew");
      db.command("sql", "CREATE PROPERTY OrderNew.okey LONG");
      db.command("sql", "CREATE INDEX ON OrderNew (okey) UNIQUE_HASH");
      db.command("sql", "CREATE DOCUMENT TYPE Payment");
      db.transaction(() -> {
        for (int i = 0; i < parts; i++) {
          final MutableDocument d = db.newDocument("Part");
          d.set("p_partkey", (long) i, "p_retailprice", 900.0 + i % 100, "stock", 100);
          d.save();
        }
      });
      long okey = 0;
      final double[] no = new double[passes], pay = new double[passes];
      final boolean loop = a.length > 4 && a[4].equals("loop");
      for (int p = -1; p < passes || loop; p++) {
        final long base = okey;
        long t0 = System.nanoTime();
        for (int i = 0; i < ops; i++)
          newOrder(db, base + i, (base + i) * 7919 % parts);
        final double tNo = (System.nanoTime() - t0) / 1e6;
        okey += ops;
        if (loop)
          continue;
        t0 = System.nanoTime();
        for (int i = 0; i < ops; i++)
          payment(db, base + i);
        final double tPay = (System.nanoTime() - t0) / 1e6;
        if (p >= 0) {
          no[p] = tNo;
          pay[p] = tPay;
        }
      }
      if (!loop) {
        Arrays.sort(no);
        Arrays.sort(pay);
        System.out.printf("RESULT new_order median_ms %.1f us_per_op %.1f%n", no[passes / 2], no[passes / 2] * 1000 / ops);
        System.out.printf("RESULT payment median_ms %.1f us_per_op %.1f%n", pay[passes / 2], pay[passes / 2] * 1000 / ops);
        System.out.println("CHECK payments " + db.countType("Payment", false) + " orders " + db.countType("OrderNew", false));
      }
    }
  }

  static void newOrder(Database db, long i, long pkey) {
    db.begin();
    try (ResultSet rs = db.query("sql", "SELECT p_retailprice, stock FROM Part WHERE p_partkey=:k", Map.of("k", pkey))) {
      while (rs.hasNext())
        rs.next().toMap();
    }
    db.command("sql", "INSERT INTO OrderNew SET okey=:o, pkey=:p, qty=1, paid=0", Map.of("o", i, "p", pkey)).close();
    db.command("sql", "UPDATE Part SET stock = stock - 1 WHERE p_partkey=:k", Map.of("k", pkey)).close();
    db.commit();
  }

  static void payment(Database db, long okey) {
    db.begin();
    Object pkey = 0L;
    try (ResultSet rs = db.query("sql", "SELECT pkey, qty FROM OrderNew WHERE okey=:o", Map.of("o", okey))) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        pkey = r.getProperty("pkey");
      }
    }
    db.command("sql", "UPDATE OrderNew SET paid = 1 WHERE okey=:o", Map.of("o", okey)).close();
    db.command("sql", "INSERT INTO Payment SET okey=:o, pkey=:p, amount=1.0", Map.of("o", okey, "p", pkey)).close();
    db.commit();
  }
}
