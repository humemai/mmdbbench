import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Document;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.engine.WALFile;
import com.arcadedb.index.IndexCursor;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

/**
 * The documents lane's new-order (l1_tpc.py ArcadeTPC.new_order, UNIQUE_HASH on Part.p_partkey and OrderNew.okey, the
 * declaration the lane uses since #9169) in one JVM, several arms interleaved batch by batch, the arm order rotating each
 * round. Per arm and round: wall, calling-thread CPU (ThreadMXBean), and whole-process CPU per transaction, plus the
 * commit call alone (wall and thread CPU). Per round: x86_pkg_temp and the core_throttle_count delta of the cores in use.
 *
 * Arms (each on its own database of 200,000 Part rows):
 *   lane        the lane's three SQL statements with parameter maps, begin()/commit(), WAL flush NO (txWalFlush=0)
 *   lane-f1     the same, WAL flush YES_NOMETADATA (txWalFlush=1)
 *   lane-f2     the same, WAL flush YES_FULL (txWalFlush=2)
 *   lane-nowal  the same, setUseWAL(false): what the WAL write costs
 *   lane-sync   the same, setAsyncFlush(false): page flush on the committing thread
 *   api         the record API: lookupByKey, newDocument().save(), modify().save()
 *   ro          begin(), the SELECT, commit(): a transaction that writes nothing
 *   empty       begin(), commit()
 *   ins         begin(), the INSERT, commit()
 *   upd         begin(), the UPDATE, commit()
 * usage: java CommitBreak DIR ROUNDS WARMROUNDS BATCH ARMS [JFR-NAME]   (a JFR recording from the first timed round to the last; give one arm)
 */
public class CommitBreak {
  static final int PARTS = 200_000;
  static final ThreadMXBean TMX = ManagementFactory.getThreadMXBean();
  static final com.sun.management.OperatingSystemMXBean OS =
      (com.sun.management.OperatingSystemMXBean) ManagementFactory.getOperatingSystemMXBean();

  static long cpu() { return TMX.getCurrentThreadCpuTime(); }

  static Database open(String path) {
    deleteTree(new File(path));
    Database db = new DatabaseFactory(path).create();
    db.command("sql", "CREATE DOCUMENT TYPE Part");
    db.command("sql", "CREATE PROPERTY Part.p_partkey LONG");
    db.command("sql", "CREATE INDEX ON Part (p_partkey) UNIQUE_HASH");
    db.command("sql", "CREATE DOCUMENT TYPE OrderNew");
    db.command("sql", "CREATE PROPERTY OrderNew.okey LONG");
    db.command("sql", "CREATE INDEX ON OrderNew (okey) UNIQUE_HASH");
    db.begin();
    for (int k = 0; k < PARTS; k++) {
      db.newDocument("Part").set("p_partkey", (long) k).set("p_retailprice", 900.0 + k % 1000).set("stock", 100L).save();
      if ((k + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    return db;
  }

  static final class Arm {
    final String name;
    final Database db;
    final int batch;
    long okey = 10_000_000L;
    long commitWall, commitCpu;

    Arm(String name, String dir, int batch) {
      this.name = name;
      this.db = open(dir + "/" + name);
      this.batch = batch;
      switch (name) {
        case "lane-f1" -> db.setWALFlush(WALFile.FlushType.YES_NOMETADATA);
        case "lane-f2" -> db.setWALFlush(WALFile.FlushType.YES_FULL);
        case "lane-nowal" -> db.setUseWAL(false);
        case "lane-sync" -> db.setAsyncFlush(false);
        default -> db.setWALFlush(WALFile.FlushType.NO);
      }
    }

    void commit() {
      long w = System.nanoTime(), c = cpu();
      db.commit();
      commitCpu += cpu() - c;
      commitWall += System.nanoTime() - w;
    }

    void sel(long pkey) {
      try (ResultSet rs = db.query("sql", "SELECT p_retailprice, stock FROM Part WHERE p_partkey=:k", Map.of("k", pkey))) {
        while (rs.hasNext())
          rs.next();
      }
    }

    void ins(long pkey) {
      db.command("sql", "INSERT INTO OrderNew SET okey=:o, pkey=:p, qty=1, paid=0", Map.of("o", okey++, "p", pkey)).close();
    }

    void upd(long pkey) {
      db.command("sql", "UPDATE Part SET stock = stock - 1 WHERE p_partkey=:k", Map.of("k", pkey)).close();
    }

    void txn(long pkey) {
      db.begin();
      switch (name) {
        case "api" -> {
          IndexCursor c = db.lookupByKey("Part", "p_partkey", pkey);
          Document part = c.next().asDocument();
          part.getDouble("p_retailprice");
          db.newDocument("OrderNew").set("okey", okey++).set("pkey", pkey).set("qty", 1).set("paid", 0).save();
          MutableDocument m = part.modify();
          m.set("stock", m.getLong("stock") - 1).save();
        }
        case "ro" -> sel(pkey);
        case "empty" -> { }
        case "ins" -> ins(pkey);
        case "upd" -> upd(pkey);
        default -> {
          sel(pkey);
          ins(pkey);
          upd(pkey);
        }
      }
      commit();
    }
  }

  static long temp() {
    try {
      for (Path z : (Iterable<Path>) Files.list(Path.of("/sys/class/thermal"))::iterator)
        if (z.getFileName().toString().startsWith("thermal_zone") && Files.readString(z.resolve("type")).trim().equals("x86_pkg_temp"))
          return Long.parseLong(Files.readString(z.resolve("temp")).trim()) / 1000;
    } catch (Exception e) { }
    return -1;
  }

  static long throttle(int[] cores) {
    long s = 0;
    try {
      for (int c : cores)
        s += Long.parseLong(Files.readString(Path.of("/sys/devices/system/cpu/cpu" + c + "/thermal_throttle/core_throttle_count")).trim());
    } catch (Exception e) { }
    return s;
  }

  public static void main(String[] a) throws Exception {
    final String dir = a[0];
    final int rounds = Integer.parseInt(a[1]), warm = Integer.parseInt(a[2]), batch = Integer.parseInt(a[3]);
    final String[] names = a[4].split(",");
    final String jfrName = a.length > 5 ? a[5] : null;
    final int[] cores = { 0, 1, 2, 3 };
    new File(dir).mkdirs();
    final List<Arm> arms = new ArrayList<>();
    for (String n : names)
      arms.add(new Arm(n, dir, n.equals("lane-f1") || n.equals("lane-f2") ? Math.max(20, batch / 20) : batch));
    System.out.println("CONF java=" + System.getProperty("java.version") + " vm=" + System.getProperty("java.vm.name")
        + " engine=" + com.arcadedb.Constants.getVersion() + " batch=" + batch + " rounds=" + rounds + " warm=" + warm
        + " heap=" + Runtime.getRuntime().maxMemory() / (1 << 20) + "MiB cpus=" + Runtime.getRuntime().availableProcessors());
    // calibration: cost of the commit timer's own reads
    long t0 = System.nanoTime(), c0 = cpu();
    for (int i = 0; i < 20000; i++) { long w = System.nanoTime(), c = cpu(); cpu(); System.nanoTime(); }
    System.out.printf("CALIB timer pair (nanoTime+threadCpu, twice) wall %.3f us per commit-timer%n", (System.nanoTime() - t0) / 1e3 / 20000);
    final int A = arms.size();
    final double[][] wall = new double[A][rounds], tcpu = new double[A][rounds], pcpu = new double[A][rounds],
        cw = new double[A][rounds], cc = new double[A][rounds];
    final Random rnd = new Random(11);
    final long[] thr = new long[rounds];
    final long[] tmp = new long[rounds];
    for (int r = 0; r < warm + rounds; r++) {
      long th0 = throttle(cores);
      if (jfrName != null && r == warm)
        Prof.start();
      for (int j = 0; j < A; j++) {
        final int x = (j + r) % A;
        final Arm arm = arms.get(x);
        arm.commitWall = arm.commitCpu = 0;
        final long w0 = System.nanoTime(), c0t = cpu(), p0 = OS.getProcessCpuTime();
        for (int b = 0; b < arm.batch; b++)
          arm.txn(rnd.nextInt(PARTS));
        final long w1 = System.nanoTime(), c1t = cpu(), p1 = OS.getProcessCpuTime();
        if (r >= warm) {
          int k = r - warm;
          wall[x][k] = (w1 - w0) / 1e3 / arm.batch;
          tcpu[x][k] = (c1t - c0t) / 1e3 / arm.batch;
          pcpu[x][k] = (p1 - p0) / 1e3 / arm.batch;
          cw[x][k] = arm.commitWall / 1e3 / arm.batch;
          cc[x][k] = arm.commitCpu / 1e3 / arm.batch;
        }
      }
      if (r >= warm) {
        thr[r - warm] = throttle(cores) - th0;
        tmp[r - warm] = temp();
      }
    }
    if (jfrName != null)
      Prof.stop(jfrName, (long) rounds * batch);
    System.out.printf("%-11s %9s %9s %9s | %9s %9s | per transaction, us: median (min-max) over %d rounds%n", "arm", "wall", "thrCPU", "procCPU", "cmt wall", "cmt CPU", rounds);
    for (int x = 0; x < A; x++)
      System.out.printf("RESULT %-11s %s %s %s | %s %s | batch %d%n", arms.get(x).name, f(wall[x]), f(tcpu[x]), f(pcpu[x]), f(cw[x]), f(cc[x]), arms.get(x).batch);
    System.out.println("ENV pkg_temp_C per round " + Arrays.toString(tmp) + " core_throttle_count delta (cpu0-3) per round " + Arrays.toString(thr));
    for (int x = 0; x < A; x++) {
      StringBuilder sb = new StringBuilder("ROUNDS " + arms.get(x).name + " wall/thrCPU/procCPU:");
      for (int r = 0; r < rounds; r++)
        sb.append(String.format(" %.1f/%.1f/%.1f", wall[x][r], tcpu[x][r], pcpu[x][r]));
      System.out.println(sb);
    }
    for (Arm arm : arms)
      arm.db.close();
  }

  static String f(double[] v) {
    double[] s = v.clone();
    Arrays.sort(s);
    double m = s.length % 2 == 1 ? s[s.length / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
    return String.format("%7.1f (%.0f-%.0f)", m, s[0], s[s.length - 1]);
  }

  static void deleteTree(File f) {
    File[] k = f.listFiles();
    if (k != null)
      for (File c : k)
        deleteTree(c);
    f.delete();
  }
}
