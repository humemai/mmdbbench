import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.*;
import java.nio.file.*;
import java.util.*;

/** args: dbDir npy mode(lane|rid) batch. Deletes 1000 Article vertices by vid, as the Python harness does. Prints one JSON line. */
public class DeleteBench {
  public static void main(String[] a) throws Exception {
    String dir = a[0], npy = a[1], mode = a[2];
    int batch = Integer.parseInt(a[3]);
    int n = 0;
    float[][] q = new float[20][128];
    try (RandomAccessFile f = new RandomAccessFile(npy, "r")) {
      byte[] all = new byte[(int) Math.min(f.length(), 1 << 26)];
      f.readFully(all, 0, all.length);
      int hdr = 10 + ((all[8] & 0xff) | ((all[9] & 0xff) << 8));
      ByteBuffer bb = ByteBuffer.wrap(all).order(ByteOrder.LITTLE_ENDIAN);
      for (int i = 0; i < 20; i++) for (int j = 0; j < 128; j++) q[i][j] = bb.getFloat(hdr + (i * 128 + j) * 4);
      n = (int) ((f.length() - hdr) / 512);
    }
    Random r = new Random(3);
    TreeSet<Integer> s = new TreeSet<>();
    while (s.size() < 1000) s.add(r.nextInt(n));
    List<Integer> vic = new ArrayList<>(s);
    com.sun.management.OperatingSystemMXBean os = (com.sun.management.OperatingSystemMXBean) ManagementFactory.getOperatingSystemMXBean();
    Database db = new DatabaseFactory(dir).open();
    for (int i = 0; i < 20; i++) {
      ResultSet rs = db.query("sql", "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance", "Article[embedding]", q[i], 10, 100);
      while (rs.hasNext()) rs.next();
    }
    List<String> rids = new ArrayList<>();
    if (mode.equals("rid")) {
      ResultSet rs = db.query("sql", "SELECT @rid AS r FROM Article WHERE vid IN :ids", Map.of("ids", vic));
      while (rs.hasNext()) rids.add(rs.next().getProperty("r").toString());
    }
    long c0 = os.getProcessCpuTime(), w0 = System.nanoTime();
    for (int lo = 0; lo < 1000; lo += batch) {
      db.begin();
      if (mode.equals("rid")) db.command("sql", "DELETE FROM [" + String.join(",", rids.subList(lo, Math.min(1000, lo + batch))) + "]");
      else db.command("sql", "DELETE FROM Article WHERE vid IN :ids", Map.of("ids", vic.subList(lo, Math.min(1000, lo + batch))));
      db.commit();
    }
    double w = (System.nanoTime() - w0) / 1e9, c = (os.getProcessCpuTime() - c0) / 1e9;
    ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM Article");
    long left = ((Number) rs.next().getProperty("c")).longValue();
    db.close();
    System.out.println("{\"wall_s\":" + w + ",\"cpu_s\":" + c + ",\"left\":" + left + "}");
  }
}
