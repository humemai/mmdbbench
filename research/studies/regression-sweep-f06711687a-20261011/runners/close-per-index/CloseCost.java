import com.arcadedb.database.*;
import com.arcadedb.schema.*;
import java.util.*;

/**
 * Clean close (and open) time against the number of indexes, nothing written between open and close.
 * For each N: N document types, each with one LONG property, a NOTUNIQUE LSM index on it, and 100 records;
 * then 20 open+close cycles, the first discarded; median and max per phase.
 *
 *   java CloseCost <dbDir> <N,N,...> [noindex|write1]
 *     noindex: the same N types and records, no index (the control)
 *     write1:  each cycle commits one record into T0 before closing, so exactly one bucket and one index are dirty
 */
public class CloseCost {
  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", dir " + a[0]);
    String mode = a.length < 3 ? "" : a[2];
    boolean idx = !mode.equals("noindex");
    boolean write1 = mode.equals("write1");
    for (String s : a[1].split(",")) run(a[0] + "/n" + s + mode, Integer.parseInt(s), idx, write1);
  }

  static void run(String path, int n, boolean idx, boolean write1) {
    try (DatabaseFactory f = new DatabaseFactory(path)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        for (int t = 0; t < n; t++) {
          DocumentType type = db.getSchema().createDocumentType("T" + t);
          type.createProperty("k", Type.LONG);
          if (idx) db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "T" + t, "k");
        }
        db.transaction(() -> {
          for (int t = 0; t < n; t++)
            for (int i = 0; i < 100; i++) db.newDocument("T" + t).set("k", (long) i).save();
        });
      }
      List<Double> open = new ArrayList<>(), close = new ArrayList<>();
      for (int r = 0; r < 20; r++) {
        long t0 = System.nanoTime();
        Database db = f.open();
        if (write1 && n > 0) {
          final int cycle = r;
          db.transaction(() -> db.newDocument("T0").set("k", 1000L + cycle).save());
        }
        long t1 = System.nanoTime();
        db.close();
        long t2 = System.nanoTime();
        if (r > 0) { open.add((t1 - t0) / 1e6); close.add((t2 - t1) / 1e6); }
      }
      System.out.printf("RESULT %4d types, %s: close p50 %7.2f ms max %7.2f | open p50 %7.2f ms max %7.2f%n", n, (idx ? "one index each" : "no index      ") + (write1 ? ", one record written into T0" : ""),
          med(close), Collections.max(close), med(open), Collections.max(open));
    }
  }

  static double med(List<Double> v) { List<Double> s = new ArrayList<>(v); Collections.sort(s); return s.get(s.size() / 2); }
}
