import java.io.*;
import java.lang.management.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;

/** Shared helpers: npy loader, memory readings, file listing. */
public class Util {
  static final int DIM = 128;

  /** Reads rows [from, from+n) of a float32 npy file (128-byte header assumed, as in the repo's SIFT files) into one flat array. */
  static float[] loadRows(String p, int from, int n) throws Exception {
    try (RandomAccessFile f = new RandomAccessFile(p, "r"); FileChannel c = f.getChannel()) {
      float[] out = new float[n * DIM];
      final int chunkRows = 20000;
      ByteBuffer b = ByteBuffer.allocateDirect(chunkRows * DIM * 4).order(ByteOrder.LITTLE_ENDIAN);
      for (int s = 0; s < n; s += chunkRows) {
        int r = Math.min(chunkRows, n - s);
        b.clear(); b.limit(r * DIM * 4);
        long pos = 128L + (long) (from + s) * DIM * 4;
        while (b.hasRemaining()) if (c.read(b, pos + b.position()) < 0) throw new EOFException(p);
        b.flip();
        b.asFloatBuffer().get(out, s * DIM, r * DIM);
      }
      return out;
    }
  }

  static long statusKb(String key) {
    try {
      for (String l : Files.readAllLines(Paths.get("/proc/self/status")))
        if (l.startsWith(key + ":")) return Long.parseLong(l.replaceAll("[^0-9]", ""));
    } catch (Exception e) { }
    return -1;
  }
  static long cgroupBytes(String f) {
    try { return Long.parseLong(Files.readString(Paths.get("/sys/fs/cgroup/" + f)).trim()); } catch (Exception e) { return -1; }
  }
  static long heapUsedAfterGc() {
    for (int i = 0; i < 3; i++) { System.gc(); try { Thread.sleep(200); } catch (Exception e) { } }
    Runtime r = Runtime.getRuntime();
    return r.totalMemory() - r.freeMemory();
  }
  static long heapPoolPeaks() {
    long s = 0;
    for (MemoryPoolMXBean p : ManagementFactory.getMemoryPoolMXBeans())
      if (p.getType() == MemoryType.HEAP) s += p.getPeakUsage().getUsed();
    return s;
  }
  /** {total GC ms, total GC count} over all collectors since JVM start. */
  static long[] gc() {
    long ms = 0, n = 0;
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) { ms += Math.max(0, g.getCollectionTime()); n += Math.max(0, g.getCollectionCount()); }
    return new long[] { ms, n };
  }
  static String mem(String tag) {
    return String.format(Locale.ROOT, "MEM %s vmHWM_MB=%d vmRSS_MB=%d cgroupPeak_MB=%d cgroupCur_MB=%d heapPoolPeaksSum_MB=%d", tag,
        statusKb("VmHWM") / 1024, statusKb("VmRSS") / 1024, cgroupBytes("memory.peak") >> 20, cgroupBytes("memory.current") >> 20, heapPoolPeaks() >> 20);
  }
  /** Prints "FILE <tag> <name> <bytes>" for every file under dir and returns the total. */
  static long listFiles(File dir, String tag) {
    long tot = 0;
    File[] fs = dir.listFiles();
    if (fs == null) return 0;
    Arrays.sort(fs);
    for (File x : fs) {
      if (x.isDirectory()) { tot += listFiles(x, tag); continue; }
      System.out.println("FILE " + tag + " " + x.getName() + " " + x.length());
      tot += x.length();
    }
    return tot;
  }
  static long listFiles(File dir) { return listFiles(dir, "final"); }

  /** Deterministic edge targets of the GAV scaling graph: edge i*deg+k goes from vertex i to the returned value (no self loops, parallel edges possible). */
  static int[] genDst(int nv, int deg) {
    Random r = new Random(7);
    int[] dst = new int[nv * deg];
    for (int i = 0; i < nv; i++)
      for (int k = 0; k < deg; k++)
        dst[i * deg + k] = (i + 1 + r.nextInt(nv - 1)) % nv;
    return dst;
  }
  static double pct(long[] sortedNs, double p) {
    int i = (int) Math.min(sortedNs.length - 1, Math.max(0, Math.ceil(p * sortedNs.length) - 1));
    return sortedNs[i] / 1e6;
  }
}
