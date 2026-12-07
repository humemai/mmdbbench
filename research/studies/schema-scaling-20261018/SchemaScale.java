import com.arcadedb.database.*;
import com.arcadedb.schema.*;
import java.io.*;
import java.nio.file.*;
import java.util.*;

/** args: dataDir kind(doc|vertex) total block. Prints CSV: B,block,types,ct_med,ct_p90,cp_med,cp_p90,total_ms,schemaJson_bytes,wchar_per_stmt,writeBytes_per_stmt */
public class SchemaScale {
  static long[] io() throws IOException {
    long w = 0, wb = 0;
    for (String l : Files.readAllLines(Path.of("/proc/self/io"))) {
      if (l.startsWith("wchar:")) w = Long.parseLong(l.substring(7).trim());
      if (l.startsWith("write_bytes:")) wb = Long.parseLong(l.substring(13).trim());
    }
    return new long[] {w, wb};
  }
  static double pct(long[] a, double p) { long[] s = a.clone(); Arrays.sort(s); return s[(int) Math.min(s.length - 1, Math.floor(p * s.length))] / 1e6; }
  public static void main(String[] a) throws Exception {
    String dir = a[0] + "/db"; String kind = a[1]; int total = Integer.parseInt(a[2]); int block = Integer.parseInt(a[3]);
    System.out.println("java=" + System.getProperty("java.version") + " kind=" + kind + " total=" + total);
    Database db = new DatabaseFactory(dir).create();
    Schema s = db.getSchema();
    int n = 0;
    for (int b = 1; n < total; b++) {
      long[] ct = new long[block], cp = new long[block];
      long[] io0 = io(); long t0 = System.nanoTime();
      for (int i = 0; i < block; i++, n++) {
        long x = System.nanoTime();
        DocumentType t = kind.equals("vertex") ? s.createVertexType("T" + n) : s.createDocumentType("T" + n);
        long y = System.nanoTime();
        t.createProperty("p", Type.STRING);
        long z = System.nanoTime();
        ct[i] = y - x; cp[i] = z - y;
      }
      long tot = (System.nanoTime() - t0) / 1_000_000; long[] io1 = io();
      long sj = Files.size(Path.of(dir, "schema.json"));
      int stmts = block * 2;
      System.out.printf(Locale.ROOT, "B,%d,%d,%.3f,%.3f,%.3f,%.3f,%d,%d,%d,%d%n", b, n, pct(ct, .5), pct(ct, .9), pct(cp, .5), pct(cp, .9), tot, sj,
          (io1[0] - io0[0]) / stmts, (io1[1] - io0[1]) / stmts);
      System.out.flush();
    }
    long x = System.nanoTime();
    s.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "T" + (total - 1), "p");
    long idx = System.nanoTime() - x;
    x = System.nanoTime();
    s.dropType("T0");
    long drop = System.nanoTime() - x;
    x = System.nanoTime();
    s.createDocumentType("Extra").createProperty("q", Type.STRING);
    long sj = Files.size(Path.of(dir, "schema.json"));
    System.out.printf(Locale.ROOT, "END,create_index_ms,%.3f,drop_type_ms,%.3f,schemaJson_bytes,%d%n", idx / 1e6, drop / 1e6, sj);
    db.close();
    x = System.nanoTime();
    Database d2 = new DatabaseFactory(dir).open();
    System.out.printf(Locale.ROOT, "OPEN,open_ms,%.3f,types,%d%n", (System.nanoTime() - x) / 1e6, d2.getSchema().getTypes().size());
    d2.close();
  }
}
