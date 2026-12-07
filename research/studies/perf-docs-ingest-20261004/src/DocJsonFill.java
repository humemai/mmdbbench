import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.serializer.json.JSONArray;
import com.arcadedb.serializer.json.JSONObject;

import java.io.File;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;

/**
 * How a JSON-fed bulk insert copies each parsed row into a document, on the DocIngestCost rows (same generator and
 * seed), 10,000-row JSON arrays parsed with JSONArray, one transaction per array, fresh database per arm and rep,
 * first pass discarded:
 *   json         keySet() + isNull(key) + get(key) per key, then set (what the bindings' DocumentBatcher.fill does)
 *   json_tomap   toMap() once per row, then set per entry
 *   json_fromjson MutableDocument.fromJSON(row)
 *   parseonly    the JSONArray parse and getJSONObject(i) per row, no documents (control: the parse alone)
 *   typed        typed values, no JSON (control: the engine path)
 * Usage: java DocJsonFill <dir> <rows> <reps> [arm,arm,...]
 */
public class DocJsonFill {
  static final String[] MODES = { "RAIL", "SHIP", "TRUCK", "AIR", "MAIL", "FOB", "REG AIR" };
  static final String[] PROPS = { "l_orderkey LONG", "l_partkey LONG", "l_quantity DOUBLE", "l_extendedprice DOUBLE",
      "l_discount DOUBLE", "l_returnflag STRING", "l_linestatus STRING", "l_shipdate STRING", "l_shipmode STRING" };

  static int N;
  static long[] orderkey, partkey;
  static double[] quantity, price, discount;
  static String[] flag, status, shipdate, shipmode;
  static String[] jsonBatches;
  static double lastIndexSecs;

  public static void main(final String[] args) throws Exception {
    final String dir = args[0];
    N = Integer.parseInt(args[1]);
    final int reps = Integer.parseInt(args[2]);
    final List<String> arms = Arrays.asList(
        (args.length > 3 ? args[3] : "typed,parseonly,json,json_tomap,json_fromjson").split(","));
    final String jfrArm = args.length > 4 ? args[4] : null;
    generate();
    System.out.printf("engine %s, java %s, cores %d, rows %,d, reps %d (+1 warm-up), arms %s%n",
        com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber(),
        System.getProperty("java.version"), Runtime.getRuntime().availableProcessors(), N, reps, arms);
    for (int rep = 0; rep <= reps; rep++)
      for (final String arm : arms) {
        final boolean record = jfrArm != null && rep == reps && arm.equals(jfrArm);
        final double secs = run(dir + "/" + arm, arm, record);
        if (rep > 0)
          System.out.printf("RESULT rep %d %-10s %8.2f s %,10.0f rows/s%n", rep, arm, secs, N / secs);
        if (rep > 0 && arm.equals("typedidx"))
          System.out.printf("INDEX  rep %d %-10s %8.2f s for CREATE INDEX ON LineItem (l_shipdate) NOTUNIQUE%n", rep, arm, lastIndexSecs);
      }
  }

  static double run(final String path, final String arm, final boolean record) throws Exception {
    deleteTree(new File(path));
    try (final DatabaseFactory f = new DatabaseFactory(path); final Database db = f.create()) {
      final int buckets = arm.equals("async") ? db.async().getParallelLevel() : 1;
      db.command("sql", "CREATE DOCUMENT TYPE LineItem BUCKETS " + buckets);
      if (!arm.equals("schemaless"))
        for (final String p : PROPS)
          db.command("sql", "CREATE PROPERTY LineItem." + p);
      final int commitEvery = arm.equals("tx1k") ? 1_000 : arm.equals("tx100k") ? 100_000 : 10_000;
      if (arm.equals("nowal"))
        db.setUseWAL(false);

      jdk.jfr.Recording rec = null;
      if (record) {
        rec = new jdk.jfr.Recording(jdk.jfr.Configuration.getConfiguration("profile"));
        rec.start();
      }
      final long t0 = System.nanoTime();
      switch (arm) {
      case "buildonly" -> {
        long sink = 0;
        for (int i = 0; i < N; i++)
          sink += doc(db, i).getPropertyNames().size();
        if (sink != 9L * N)
          throw new IllegalStateException("sink " + sink);
      }
      case "json", "json_tomap", "json_fromjson" -> {
        for (final String payload : jsonBatches) {
          final JSONArray rows = new JSONArray(payload);
          db.begin();
          for (int r = 0; r < rows.length(); r++) {
            final MutableDocument d = db.newDocument("LineItem");
            final JSONObject o = rows.getJSONObject(r);
            if (arm.equals("json")) {
              for (final String k : o.keySet())
                d.set(k, o.isNull(k) ? null : o.get(k));
            } else if (arm.equals("json_tomap")) {
              for (final java.util.Map.Entry<String, Object> e : o.toMap().entrySet())
                d.set(e.getKey(), e.getValue());
            } else
              d.fromJSON(o);
            d.save();
          }
          db.commit();
        }
      }
      case "parseonly" -> {
        long sink = 0;
        for (final String payload : jsonBatches) {
          final JSONArray rows = new JSONArray(payload);
          for (int r = 0; r < rows.length(); r++)
            sink += rows.getJSONObject(r).length();
        }
        if (sink != 9L * N)
          throw new IllegalStateException("sink " + sink);
      }
      case "async" -> {
        db.async().setCommitEvery(10_000);
        for (int i = 0; i < N; i++)
          db.async().createRecord(doc(db, i), null);
        db.async().waitCompletion();
      }
      default -> {
        db.begin();
        for (int i = 0; i < N; i++) {
          doc(db, i).save();
          if ((i + 1) % commitEvery == 0) {
            db.commit();
            db.begin();
          }
        }
        db.commit();
      }
      }
      final double secs = (System.nanoTime() - t0) / 1e9;
      if (rec != null) {
        rec.stop();
        final Path out = Path.of("/out/" + System.getProperty("jfr.name", "DocJsonFill-" + arm) + ".jfr");
        rec.dump(out);
        rec.close();
        System.out.println("JFR " + out);
      }
      if (!arm.equals("buildonly") && !arm.equals("parseonly")) {
        final long count = db.countType("LineItem", false);
        if (count != N)
          throw new IllegalStateException(arm + " landed " + count + " of " + N);
      }
      if (arm.equals("typedidx")) {
        final long i0 = System.nanoTime();
        db.command("sql", "CREATE INDEX ON LineItem (l_shipdate) NOTUNIQUE");
        lastIndexSecs = (System.nanoTime() - i0) / 1e9;
      }
      db.drop();
      return secs;
    }
  }

  static MutableDocument doc(final Database db, final int i) {
    final MutableDocument d = db.newDocument("LineItem");
    d.set("l_orderkey", orderkey[i]);
    d.set("l_partkey", partkey[i]);
    d.set("l_quantity", quantity[i]);
    d.set("l_extendedprice", price[i]);
    d.set("l_discount", discount[i]);
    d.set("l_returnflag", flag[i]);
    d.set("l_linestatus", status[i]);
    d.set("l_shipdate", shipdate[i]);
    d.set("l_shipmode", shipmode[i]);
    return d;
  }

  static void generate() {
    final Random rnd = new Random(7);
    orderkey = new long[N];
    partkey = new long[N];
    quantity = new double[N];
    price = new double[N];
    discount = new double[N];
    flag = new String[N];
    status = new String[N];
    shipdate = new String[N];
    shipmode = new String[N];
    for (int i = 0; i < N; i++) {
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
    final List<String> batches = new ArrayList<>();
    final StringBuilder sb = new StringBuilder();
    for (int s = 0; s < N; s += 10_000) {
      sb.setLength(0);
      sb.append('[');
      for (int i = s; i < Math.min(N, s + 10_000); i++) {
        if (i > s)
          sb.append(", ");
        sb.append("{\"l_orderkey\": ").append(orderkey[i]).append(", \"l_partkey\": ").append(partkey[i])
            .append(", \"l_quantity\": ").append(quantity[i]).append(", \"l_extendedprice\": ").append(price[i])
            .append(", \"l_discount\": ").append(discount[i]).append(", \"l_returnflag\": \"").append(flag[i])
            .append("\", \"l_linestatus\": \"").append(status[i]).append("\", \"l_shipdate\": \"").append(shipdate[i])
            .append("\", \"l_shipmode\": \"").append(shipmode[i]).append("\"}");
      }
      sb.append(']');
      batches.add(sb.toString());
    }
    jsonBatches = batches.toArray(new String[0]);
  }

  static void deleteTree(final File f) {
    final File[] kids = f.listFiles();
    if (kids != null)
      for (final File k : kids)
        deleteTree(k);
    f.delete();
  }
}
