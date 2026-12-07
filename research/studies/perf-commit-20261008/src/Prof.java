import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.*;
import java.util.stream.Collectors;

import jdk.jfr.Configuration;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordedStackTrace;
import jdk.jfr.consumer.RecordingFile;

/**
 * In-process JFR around a timed loop, plus a summary of the recording printed right after it.
 * Started after warm-up, stopped right after the timed loop; the .jfr file is kept under /jfr so it can be
 * printed again with `jfr print --stack-depth 64`.
 */
public final class Prof {
  private static Recording rec;
  private static long alloc0;
  private static long t0;

  static long totalAllocated() {
    return ((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean()).getTotalThreadAllocatedBytes();
  }

  public static void start() {
    try {
      rec = new Recording(Configuration.getConfiguration("profile"));
      rec.enable("jdk.ExecutionSample").withPeriod(Duration.ofMillis(2));
      rec.enable("jdk.NativeMethodSample").withPeriod(Duration.ofMillis(20));
      rec.enable("jdk.ObjectAllocationSample").with("throttle", "2000/s");
      rec.enable("jdk.JavaMonitorEnter").withThreshold(Duration.ofNanos(50_000)).withStackTrace();
      rec.enable("jdk.ThreadPark").withThreshold(Duration.ofNanos(50_000)).withStackTrace();
      rec.disable("jdk.JavaMonitorWait");
      rec.disable("jdk.ObjectAllocationInNewTLAB");
      rec.disable("jdk.ObjectAllocationOutsideTLAB");
      rec.setToDisk(true);
      rec.start();
    } catch (Exception e) {
      throw new RuntimeException(e);
    }
    alloc0 = totalAllocated();
    t0 = System.nanoTime();
  }

  /** Stops the recording, writes /jfr/name.jfr and prints the summary. ops = timed operations; unit = rows etc. */
  public static void stop(String name, long ops) {
    long wall = System.nanoTime() - t0;
    long alloc = totalAllocated() - alloc0;
    try {
      rec.stop();
      Path p = Path.of("/jfr/" + name + ".jfr");
      rec.dump(p);
      rec.close();
      summarize(name, p, ops, alloc, wall);
    } catch (Exception e) {
      e.printStackTrace();
    }
  }

  static String fname(RecordedFrame f) {
    String t = f.getMethod().getType().getName();
    int i = t.lastIndexOf('.');
    String s = i >= 0 ? t.substring(i + 1) : t;
    return s + "." + f.getMethod().getName();
  }

  static boolean ours(RecordedFrame f) {
    return f.getMethod().getType().getName().startsWith("com.arcadedb.");
  }

  /** The nearest com.arcadedb frame from the top of the stack (JDK leaves charged to their engine caller). */
  static String nearestOurs(RecordedStackTrace st) {
    if (st == null) return "(no stack)";
    for (RecordedFrame f : st.getFrames()) if (f.isJavaFrame() && ours(f)) return fname(f);
    return st.getFrames().isEmpty() ? "(empty)" : fname(st.getFrames().get(0)) + " [no engine frame]";
  }

  static String top(RecordedStackTrace st) {
    if (st == null || st.getFrames().isEmpty()) return "(no stack)";
    return fname(st.getFrames().get(0));
  }

  static void print(String title, Map<String, Double> m, double total, int n, String unit) {
    System.out.printf("JFR   %s (total %s)%n", title, fmt(total, unit));
    m.entrySet().stream().sorted((a, b) -> Double.compare(b.getValue(), a.getValue())).limit(n)
        .forEach(e -> System.out.printf("JFR     %5.1f%%  %-12s %s%n", 100.0 * e.getValue() / Math.max(1e-9, total),
            fmt(e.getValue(), unit), e.getKey()));
  }

  static String fmt(double v, String unit) {
    if (unit.equals("B")) {
      if (v > 1e9) return String.format("%.2fGB", v / 1e9);
      if (v > 1e6) return String.format("%.1fMB", v / 1e6);
      if (v > 1e3) return String.format("%.1fKB", v / 1e3);
      return String.format("%.0fB", v);
    }
    if (unit.equals("ms")) return String.format("%.1fms", v);
    return String.format("%.0f", v);
  }

  static void summarize(String name, Path p, long ops, long alloc, long wallNs) throws Exception {
    Map<String, Double> self = new HashMap<>(), near = new HashMap<>(), incl = new HashMap<>(), threads = new HashMap<>();
    Map<String, Double> allocSite = new HashMap<>(), allocCls = new HashMap<>();
    Map<String, Double> monSite = new HashMap<>(), parkSite = new HashMap<>();
    Set<Long> firstAlloc = new HashSet<>();
    double samples = 0, allocW = 0, monN = 0, monMs = 0, parkN = 0, parkMs = 0, gcN = 0, gcMs = 0;
    for (RecordedEvent e : RecordingFile.readAllEvents(p)) {
      String t = e.getEventType().getName();
      switch (t) {
        case "jdk.ExecutionSample" -> {
          samples++;
          RecordedStackTrace st = e.getStackTrace();
          self.merge(top(st), 1.0, Double::sum);
          near.merge(nearestOurs(st), 1.0, Double::sum);
          String th = e.getThread("sampledThread") == null ? "?" : e.getThread("sampledThread").getJavaName();
          threads.merge(th == null ? "?" : th.replaceAll("[0-9]+", "N"), 1.0, Double::sum);
          if (st != null) {
            Set<String> seen = new HashSet<>();
            for (RecordedFrame f : st.getFrames()) if (f.isJavaFrame() && ours(f)) seen.add(fname(f));
            for (String s : seen) incl.merge(s, 1.0, Double::sum);
          }
        }
        case "jdk.ObjectAllocationSample" -> {
          // the first sample of a thread carries every byte it allocated since its previous sample, before the
          // recording started: skip it
          long tid = e.getThread() == null ? -1 : e.getThread().getJavaThreadId();
          if (firstAlloc.add(tid)) continue;
          // a thread sampled rarely carries everything it allocated since its previous sample: cap one sample at 64 MB
          double w = Math.min(e.getLong("weight"), 64L << 20);
          allocW += w;
          allocSite.merge(nearestOurs(e.getStackTrace()) + " <- " + top(e.getStackTrace()), w, Double::sum);
          allocCls.merge(e.getClass("objectClass").getName(), w, Double::sum);
        }
        case "jdk.JavaMonitorEnter" -> {
          monN++;
          double ms = e.getDuration().toNanos() / 1e6;
          monMs += ms;
          monSite.merge(nearestOurs(e.getStackTrace()) + " on " + e.getClass("monitorClass").getName(), ms, Double::sum);
        }
        case "jdk.ThreadPark" -> {
          parkN++;
          double ms = e.getDuration().toNanos() / 1e6;
          parkMs += ms;
          String th = e.getThread() == null ? "?" : String.valueOf(e.getThread().getJavaName()).replaceAll("[0-9]+", "N");
          parkSite.merge(nearestOurs(e.getStackTrace()) + " [" + th + "]", ms, Double::sum);
        }
        case "jdk.GarbageCollection" -> {
          gcN++;
          gcMs += e.getDuration().toNanos() / 1e6;
        }
        default -> { }
      }
    }
    System.out.printf("JFR %s: wall %.1f ms, ops %d, samples %.0f, allocated %.1f MB (%.0f B/op, exact), GC %d (%.1f ms)%n",
        name, wallNs / 1e6, ops, samples, alloc / 1e6, (double) alloc / Math.max(1, ops), (int) gcN, gcMs);
    print("threads by samples", threads, samples, 4, "n");
    print("top self frames by CPU samples", self, samples, 8, "n");
    print("nearest engine frame by CPU samples", near, samples, 8, "n");
    final double sm = samples;
    Map<String, Double> inclTop = incl.entrySet().stream()
        .filter(e -> e.getValue() < 0.97 * sm)
        .collect(Collectors.toMap(Map.Entry::getKey, Map.Entry::getValue));
    print("inclusive engine frames (<97%)", inclTop, samples, 12, "n");
    print("allocation by site (sampled weight)", allocSite, allocW, 8, "B");
    print("allocation by class (sampled weight)", allocCls, allocW, 6, "B");
    System.out.printf("JFR   contention: JavaMonitorEnter >=50us %d events %.1f ms; ThreadPark >=50us %d events %.1f ms%n",
        (int) monN, monMs, (int) parkN, parkMs);
    if (monN > 0) print("monitor enter by site", monSite, monMs, 5, "ms");
    if (parkN > 0) print("park by site", parkSite, parkMs, 5, "ms");
  }
}
