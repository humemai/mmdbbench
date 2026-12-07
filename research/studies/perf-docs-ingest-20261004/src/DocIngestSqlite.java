import java.io.File;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Statement;
import java.util.Random;

/**
 * The comparator under the same Java harness: the same N LineItem-shaped rows as DocIngestCost (same generator,
 * same seed), loaded into SQLite through sqlite-jdbc on one thread, WAL + synchronous=NORMAL (the lane's
 * SQLite settings), addBatch and executeBatch + commit every 10,000 rows. One fresh file per rep, first pass
 * discarded as warm-up. Usage: java DocIngestSqlite <dir> <rows> <reps>
 */
public class DocIngestSqlite {
  static final String[] MODES = { "RAIL", "SHIP", "TRUCK", "AIR", "MAIL", "FOB", "REG AIR" };

  public static void main(final String[] args) throws Exception {
    final String dir = args[0];
    final int n = Integer.parseInt(args[1]);
    final int reps = Integer.parseInt(args[2]);
    final long[] orderkey = new long[n], partkey = new long[n];
    final double[] quantity = new double[n], price = new double[n], discount = new double[n];
    final String[] flag = new String[n], status = new String[n], shipdate = new String[n], shipmode = new String[n];
    final Random rnd = new Random(7);
    for (int i = 0; i < n; i++) {
      orderkey[i] = i / 4;
      partkey[i] = rnd.nextInt(200_000);
      quantity[i] = 1 + rnd.nextInt(50);
      price[i] = Math.round((900 + rnd.nextDouble() * 104_100) * 100) / 100.0;
      discount[i] = rnd.nextInt(11) / 100.0;
      flag[i] = new String(String.valueOf("ARN".charAt(rnd.nextInt(3))));
      status[i] = new String(String.valueOf("OF".charAt(rnd.nextInt(2))));
      shipdate[i] = String.format("199%d-%02d-%02d", 2 + rnd.nextInt(7), 1 + rnd.nextInt(12), 1 + rnd.nextInt(28));
      shipmode[i] = new String(MODES[rnd.nextInt(MODES.length)]);
    }
    new File(dir).mkdirs();
    try (Connection v = DriverManager.getConnection("jdbc:sqlite::memory:"); Statement s = v.createStatement();
        ResultSet r = s.executeQuery("select sqlite_version()")) {
      r.next();
      System.out.printf("sqlite %s, java %s, cores %d, rows %,d, reps %d (+1 warm-up)%n", r.getString(1),
          System.getProperty("java.version"), Runtime.getRuntime().availableProcessors(), n, reps);
    }
    for (int rep = 0; rep <= reps; rep++) {
      final File f = new File(dir + "/li.db");
      for (final String suf : new String[] { "", "-wal", "-shm" })
        new File(f.getPath() + suf).delete();
      try (Connection c = DriverManager.getConnection("jdbc:sqlite:" + f.getPath())) {
        try (Statement s = c.createStatement()) {
          s.execute("PRAGMA journal_mode=WAL");
          s.execute("PRAGMA synchronous=NORMAL");
          s.execute("CREATE TABLE lineitem (l_orderkey INTEGER, l_partkey INTEGER, l_quantity REAL, l_extendedprice REAL, "
              + "l_discount REAL, l_returnflag TEXT, l_linestatus TEXT, l_shipdate TEXT, l_shipmode TEXT)");
        }
        c.setAutoCommit(false);
        final long t0 = System.nanoTime();
        try (PreparedStatement ps = c.prepareStatement("INSERT INTO lineitem VALUES (?,?,?,?,?,?,?,?,?)")) {
          for (int i = 0; i < n; i++) {
            ps.setLong(1, orderkey[i]);
            ps.setLong(2, partkey[i]);
            ps.setDouble(3, quantity[i]);
            ps.setDouble(4, price[i]);
            ps.setDouble(5, discount[i]);
            ps.setString(6, flag[i]);
            ps.setString(7, status[i]);
            ps.setString(8, shipdate[i]);
            ps.setString(9, shipmode[i]);
            ps.addBatch();
            if ((i + 1) % 10_000 == 0) {
              ps.executeBatch();
              c.commit();
            }
          }
          ps.executeBatch();
          c.commit();
        }
        final double secs = (System.nanoTime() - t0) / 1e9;
        long count;
        try (Statement s = c.createStatement(); ResultSet r = s.executeQuery("SELECT count(*) FROM lineitem")) {
          r.next();
          count = r.getLong(1);
        }
        if (count != n)
          throw new IllegalStateException("landed " + count + " of " + n);
        final long i0 = System.nanoTime();
        try (Statement s = c.createStatement()) {
          s.execute("CREATE INDEX li_shipdate ON lineitem (l_shipdate)");
        }
        c.commit();
        final double isecs = (System.nanoTime() - i0) / 1e9;
        if (rep > 0) {
          System.out.printf("RESULT rep %d %-10s %8.2f s %,10.0f rows/s%n", rep, "sqlite", secs, n / secs);
          System.out.printf("INDEX  rep %d %-10s %8.2f s for CREATE INDEX li_shipdate ON lineitem (l_shipdate)%n", rep, "sqlite", isecs);
        }
      }
    }
  }
}
