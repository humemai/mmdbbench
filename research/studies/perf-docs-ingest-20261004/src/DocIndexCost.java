import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;

import java.io.File;
import java.nio.file.Path;
import java.util.Random;

/**
 * The index the documents lane builds after its load: N LineItem-shaped documents (the DocIngestCost generator,
 * same seed) loaded single-thread with commits every 10,000, then each index below built on its own fresh copy
 * of the load and timed alone. One fresh database per rep, first pass discarded as warm-up.
 *   shipdate  CREATE INDEX ON LineItem (l_shipdate) NOTUNIQUE   (the lane's index: STRING, about 2,500 distinct values)
 *   partkey   CREATE INDEX ON LineItem (l_partkey) NOTUNIQUE    (control: LONG key, about 200,000 distinct values)
 * With -Djfr.index=<name> the last rep's shipdate build is recorded to /out/<name>.jfr.
 * Usage: java DocIndexCost <dir> <rows> <reps>
 */
public class DocIndexCost {
  static final String[] MODES = { "RAIL", "SHIP", "TRUCK", "AIR", "MAIL", "FOB", "REG AIR" };
  static final String[] PROPS = { "l_orderkey LONG", "l_partkey LONG", "l_quantity DOUBLE", "l_extendedprice DOUBLE",
      "l_discount DOUBLE", "l_returnflag STRING", "l_linestatus STRING", "l_shipdate STRING", "l_shipmode STRING" };

  public static void main(final String[] args) throws Exception {
    final String dir = args[0];
    final int n = Integer.parseInt(args[1]);
    final int reps = Integer.parseInt(args[2]);
    final String jfr = System.getProperty("jfr.index");
    System.out.printf("engine %s %s, java %s, cores %d, rows %,d, reps %d (+1 warm-up)%n",
        com.arcadedb.Constants.getRawVersion(), com.arcadedb.Constants.getBuildNumber(), System.getProperty("java.version"),
        Runtime.getRuntime().availableProcessors(), n, reps);
    for (int rep = 0; rep <= reps; rep++)
      for (final String which : new String[] { "shipdate", "partkey" }) {
        final String path = dir + "/" + which;
        deleteTree(new File(path));
        try (final DatabaseFactory f = new DatabaseFactory(path); final Database db = f.create()) {
          db.command("sql", "CREATE DOCUMENT TYPE LineItem");
          for (final String p : PROPS)
            db.command("sql", "CREATE PROPERTY LineItem." + p);
          load(db, n);
          jdk.jfr.Recording rec = null;
          if (jfr != null && rep == reps && which.equals("shipdate")) {
            rec = new jdk.jfr.Recording(jdk.jfr.Configuration.getConfiguration("profile"));
            rec.start();
          }
          final long t0 = System.nanoTime();
          db.command("sql", "CREATE INDEX ON LineItem (l_" + which + ") NOTUNIQUE");
          final double secs = (System.nanoTime() - t0) / 1e9;
          if (rec != null) {
            rec.stop();
            rec.dump(Path.of("/out/" + jfr + ".jfr"));
            rec.close();
            System.out.println("JFR /out/" + jfr + ".jfr");
          }
          final long entries = db.getSchema().getType("LineItem").getPolymorphicIndexByProperties("l_" + which).countEntries();
          if (entries != n)
            throw new IllegalStateException(which + " index holds " + entries + " of " + n);
          if (rep > 0)
            System.out.printf("INDEX rep %d %-9s %7.2f s %,10.0f entries/s%n", rep, which, secs, n / secs);
          db.drop();
        }
      }
  }

  static void load(final Database db, final int n) {
    final Random rnd = new Random(7);
    db.begin();
    for (int i = 0; i < n; i++) {
      final MutableDocument d = db.newDocument("LineItem");
      d.set("l_orderkey", (long) (i / 4));
      d.set("l_partkey", (long) rnd.nextInt(200_000));
      d.set("l_quantity", (double) (1 + rnd.nextInt(50)));
      d.set("l_extendedprice", Math.round((900 + rnd.nextDouble() * 104_100) * 100) / 100.0);
      d.set("l_discount", rnd.nextInt(11) / 100.0);
      d.set("l_returnflag", String.valueOf("ARN".charAt(rnd.nextInt(3))));
      d.set("l_linestatus", String.valueOf("OF".charAt(rnd.nextInt(2))));
      d.set("l_shipdate", String.format("199%d-%02d-%02d", 2 + rnd.nextInt(7), 1 + rnd.nextInt(12), 1 + rnd.nextInt(28)));
      d.set("l_shipmode", MODES[rnd.nextInt(MODES.length)]);
      d.save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
  }

  static void deleteTree(final File f) {
    final File[] kids = f.listFiles();
    if (kids != null)
      for (final File k : kids)
        deleteTree(k);
    f.delete();
  }
}
