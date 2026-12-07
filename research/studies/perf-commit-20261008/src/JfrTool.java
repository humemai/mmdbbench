import java.nio.file.Path;
import java.util.*;

import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordedStackTrace;
import jdk.jfr.consumer.RecordingFile;

/**
 * Reads a recording made by Prof and answers targeted questions about it.
 * usage: JfrTool db file.jfr incl  Class.method [Class.method ...]   inclusive share of CPU samples per frame
 *        JfrTool db file.jfr stacks substring [depth]               the commonest CPU stacks whose frames contain substring
 *        JfrTool db file.jfr allocstacks substring [depth]          the same for allocation samples (by weight)
 *        JfrTool db file.jfr children Class.method                   CPU samples under a frame, split by its direct callee
 * (the first argument is the db path run.sh passes; unused)
 */
public class JfrTool {
  static String fname(RecordedFrame f) {
    String t = f.getMethod().getType().getName();
    int i = t.lastIndexOf('.');
    return (i >= 0 ? t.substring(i + 1) : t) + "." + f.getMethod().getName();
  }

  static boolean ours(RecordedFrame f) {
    return f.getMethod().getType().getName().startsWith("com.arcadedb.");
  }

  static String nearestOurs(RecordedStackTrace st) {
    if (st == null) return "(no stack)";
    for (RecordedFrame f : st.getFrames()) if (f.isJavaFrame() && ours(f)) return fname(f);
    return st.getFrames().isEmpty() ? "(empty)" : fname(st.getFrames().get(0)) + " [no engine frame]";
  }

  static void top(String title, Map<String, Double> m, double total, int n) {
    StringBuilder sb = new StringBuilder("SUM   " + title + ": ");
    m.entrySet().stream().sorted((x, y) -> Double.compare(y.getValue(), x.getValue())).limit(n)
        .forEach(e -> sb.append(String.format("%s %.1f%%; ", e.getKey(), 100 * e.getValue() / Math.max(1e-9, total))));
    System.out.println(sb);
  }

  public static void main(String[] a) throws Exception {
    Path p = Path.of(a[1]);
    String mode = a[2];
    List<RecordedEvent> cpu = new ArrayList<>(), alloc = new ArrayList<>(), other = new ArrayList<>();
    Set<Long> first = new HashSet<>();
    for (RecordedEvent e : RecordingFile.readAllEvents(p)) {
      if (e.getEventType().getName().equals("jdk.ExecutionSample")) cpu.add(e);
      else if (!e.getEventType().getName().equals("jdk.ObjectAllocationSample")) other.add(e);
      if (e.getEventType().getName().equals("jdk.ObjectAllocationSample")) {
        long tid = e.getThread() == null ? -1 : e.getThread().getJavaThreadId();
        if (first.add(tid)) continue;
        alloc.add(e);
      }
    }
    System.out.printf("TOOL %s: %d CPU samples, %d allocation samples%n", p.getFileName(), cpu.size(), alloc.size());
    switch (mode) {
      case "incl" -> {
        for (int k = 3; k < a.length; k++) {
          int n = 0;
          for (RecordedEvent e : cpu) {
            RecordedStackTrace st = e.getStackTrace();
            if (st == null) continue;
            for (RecordedFrame f : st.getFrames()) if (fname(f).equals(a[k])) { n++; break; }
          }
          System.out.printf("TOOL incl %5.1f%% %6d %s%n", 100.0 * n / cpu.size(), n, a[k]);
        }
      }
      case "stacks", "allocstacks" -> {
        boolean al = mode.equals("allocstacks");
        int depth = a.length > 4 ? Integer.parseInt(a[4]) : 20;
        Map<String, Double> c = new HashMap<>();
        double tot = 0, match = 0;
        for (RecordedEvent e : al ? alloc : cpu) {
          double w = al ? Math.min(e.getLong("weight"), 64L << 20) : 1;
          tot += w;
          RecordedStackTrace st = e.getStackTrace();
          if (st == null) continue;
          boolean hit = false;
          for (RecordedFrame f : st.getFrames()) if (fname(f).contains(a[3])) { hit = true; break; }
          if (!hit) continue;
          match += w;
          StringBuilder sb = new StringBuilder();
          if (al) sb.append("    [").append(e.getClass("objectClass").getName()).append("]\n");
          int d = 0;
          for (RecordedFrame f : st.getFrames()) {
            if (d++ >= depth) break;
            sb.append("    ").append(fname(f)).append(":").append(f.getLineNumber()).append("\n");
          }
          c.merge(sb.toString(), w, Double::sum);
        }
        System.out.printf("TOOL %s matching %s: %.1f%% of %s%n", mode, a[3], 100 * match / Math.max(1, tot), al ? "allocation weight" : "CPU samples");
        final double t = tot;
        c.entrySet().stream().sorted((x, y) -> Double.compare(y.getValue(), x.getValue())).limit(4)
            .forEach(x -> System.out.printf("TOOL --- %.1f%% of all%n%s", 100 * x.getValue() / t, x.getKey()));
      }
      case "children" -> {
        Map<String, Integer> c = new HashMap<>();
        int under = 0;
        for (RecordedEvent e : cpu) {
          RecordedStackTrace st = e.getStackTrace();
          if (st == null) continue;
          List<RecordedFrame> fr = st.getFrames();
          for (int i = 0; i < fr.size(); i++) {
            if (fname(fr.get(i)).equals(a[3])) {
              under++;
              String callee = i == 0 ? "(self)" : fname(fr.get(i - 1)) + ":" + fr.get(i).getLineNumber();
              c.merge(callee, 1, Integer::sum);
              break;
            }
          }
        }
        System.out.printf("TOOL children of %s: %d samples (%.1f%% of all)%n", a[3], under, 100.0 * under / cpu.size());
        final int u = under;
        c.entrySet().stream().sorted((x, y) -> y.getValue() - x.getValue()).limit(15)
            .forEach(x -> System.out.printf("TOOL   %5.1f%% of all %5.1f%% of frame  %s%n", 100.0 * x.getValue() / cpu.size(),
                100.0 * x.getValue() / u, x.getKey()));
      }
      case "events" -> {
        // events of one type (e.g. jdk.FileForce, jdk.NativeMethodSample, jdk.ThreadSleep): count, total duration, top stacks
        Map<String, double[]> c = new HashMap<>();
        int n = 0;
        double ms = 0;
        for (RecordedEvent e : other) {
          if (!e.getEventType().getName().equals(a[3])) continue;
          n++;
          double d = e.getDuration().toNanos() / 1e6;
          ms += d;
          RecordedStackTrace st = e.getStackTrace();
          StringBuilder sb = new StringBuilder();
          String th = e.hasField("sampledThread") ? String.valueOf(e.getThread("sampledThread").getJavaName())
              : (e.getThread() == null ? "?" : String.valueOf(e.getThread().getJavaName()));
          sb.append("    [").append(th.replaceAll("[0-9]+", "N")).append("]\n");
          int d0 = 0;
          if (st != null) for (RecordedFrame f : st.getFrames()) {
            if (d0++ >= (a.length > 4 ? Integer.parseInt(a[4]) : 12)) break;
            sb.append("    ").append(fname(f)).append(":").append(f.getLineNumber()).append("\n");
          }
          c.computeIfAbsent(sb.toString(), k -> new double[2]);
          c.get(sb.toString())[0]++;
          c.get(sb.toString())[1] += d;
        }
        System.out.printf("TOOL events %s: %d events, %.1f ms total%n", a[3], n, ms);
        c.entrySet().stream().sorted((x, y) -> Double.compare(y.getValue()[0] + y.getValue()[1], x.getValue()[0] + x.getValue()[1])).limit(5)
            .forEach(x -> System.out.printf("TOOL --- %.0f events, %.1f ms%n%s", x.getValue()[0], x.getValue()[1], x.getKey()));
      }
      case "types" -> {
        Map<String, Integer> c = new TreeMap<>();
        for (RecordedEvent e : other) c.merge(e.getEventType().getName(), 1, Integer::sum);
        c.forEach((k, v) -> System.out.printf("TOOL type %s %d%n", k, v));
      }
      case "summary" -> {
        // the Prof summary, re-made from the file (allocation weight capped at 64 MB a sample); a[3] = ops
        long ops = Long.parseLong(a[3]);
        Map<String, Double> self = new HashMap<>(), near = new HashMap<>(), threads = new HashMap<>(), allocSite = new HashMap<>(),
            allocCls = new HashMap<>(), monSite = new HashMap<>(), parkSite = new HashMap<>();
        double allocW = 0, monN = 0, monMs = 0, parkN = 0, parkMs = 0;
        for (RecordedEvent e : cpu) {
          RecordedStackTrace st = e.getStackTrace();
          self.merge(st == null || st.getFrames().isEmpty() ? "?" : fname(st.getFrames().get(0)), 1.0, Double::sum);
          near.merge(nearestOurs(st), 1.0, Double::sum);
          String th = e.getThread("sampledThread") == null ? "?" : String.valueOf(e.getThread("sampledThread").getJavaName());
          threads.merge(th.replaceAll("[0-9]+", "N"), 1.0, Double::sum);
        }
        for (RecordedEvent e : alloc) {
          double w = Math.min(e.getLong("weight"), 64L << 20);
          allocW += w;
          RecordedStackTrace st = e.getStackTrace();
          allocSite.merge(nearestOurs(st) + " <- " + (st == null || st.getFrames().isEmpty() ? "?" : fname(st.getFrames().get(0))), w, Double::sum);
          allocCls.merge(e.getClass("objectClass").getName(), w, Double::sum);
        }
        for (RecordedEvent e : other) {
          String t = e.getEventType().getName();
          if (t.equals("jdk.JavaMonitorEnter")) {
            monN++; double ms = e.getDuration().toNanos() / 1e6; monMs += ms;
            monSite.merge(nearestOurs(e.getStackTrace()) + " on " + e.getClass("monitorClass").getName(), ms, Double::sum);
          } else if (t.equals("jdk.ThreadPark")) {
            parkN++; double ms = e.getDuration().toNanos() / 1e6; parkMs += ms;
            String th = e.getThread() == null ? "?" : String.valueOf(e.getThread().getJavaName()).replaceAll("[0-9]+", "N");
            parkSite.merge(nearestOurs(e.getStackTrace()) + " [" + th + "]", ms, Double::sum);
          }
        }
        System.out.printf("SUM %s: ops %d, CPU samples %d, sampled allocation %.1f MB (capped)%n", p.getFileName(), ops, cpu.size(), allocW / 1e6);
        top("threads", threads, cpu.size(), 3);
        top("CPU self", self, cpu.size(), 6);
        top("CPU nearest engine frame", near, cpu.size(), 6);
        top("allocation site", allocSite, allocW, 6);
        top("allocation class", allocCls, allocW, 4);
        System.out.printf("SUM   contention: JavaMonitorEnter>=50us %d events %.1f ms; ThreadPark>=50us %d events %.1f ms%n", (int) monN, monMs, (int) parkN, parkMs);
        if (monN > 0) top("monitor enter ms", monSite, monMs, 4);
        if (parkN > 0) top("park ms", parkSite, parkMs, 4);
      }
      default -> System.out.println("unknown mode");
    }
  }
}
