import jdk.jfr.consumer.*;
import java.nio.file.*;
import java.util.*;

/** JFR ObjectAllocationSample -> per-phase weight by (a) top frame, (b) first com.arcadedb frame, (c) inclusive arcadedb method. args: jfr phases.tsv topN */
public class Analyze {
  public static void main(String[] a) throws Exception {
    List<String[]> ph = new ArrayList<>();
    for (String l : Files.readAllLines(Paths.get(a[1]))) if (!l.isBlank()) ph.add(l.split("\t"));
    int top = Integer.parseInt(a[2]);
    Map<String, Map<String, Long>> byTop = new TreeMap<>(), byOwner = new TreeMap<>(), byIncl = new TreeMap<>();
    Map<String, Long> tot = new TreeMap<>();
    try (RecordingFile rf = new RecordingFile(Paths.get(a[0]))) {
      while (rf.hasMoreEvents()) {
        RecordedEvent e = rf.readEvent();
        if (!e.getEventType().getName().equals("jdk.ObjectAllocationSample")) continue;
        long t = e.getStartTime().toEpochMilli(); String p = null;
        for (String[] x : ph) if (t >= Long.parseLong(x[1]) && t <= Long.parseLong(x[2])) { p = x[0]; break; }
        if (p == null) continue;
        long w = e.getLong("weight");
        RecordedStackTrace st = e.getStackTrace(); if (st == null) continue;
        List<RecordedFrame> fr = st.getFrames(); if (fr.isEmpty()) continue;
        tot.merge(p, w, Long::sum);
        String cls = e.getValue("objectClass") instanceof RecordedClass rc ? rc.getName() : "?";
        byTop.computeIfAbsent(p, k -> new HashMap<>()).merge(m(fr.get(0)) + "  [" + cls + "]", w, Long::sum);
        String own = "(none)"; Set<String> seen = new HashSet<>();
        for (RecordedFrame f : fr) { String n = m(f); if (n.startsWith("com.arcadedb.") && own.equals("(none)")) own = n + ":" + f.getLineNumber(); if (n.startsWith("com.arcadedb.") && seen.add(n)) byIncl.computeIfAbsent(p, k -> new HashMap<>()).merge(n, w, Long::sum); }
        byOwner.computeIfAbsent(p, k -> new HashMap<>()).merge(own, w, Long::sum);
      }
    }
    for (String p : tot.keySet()) {
      long T = tot.get(p);
      System.out.printf("%n=== phase %s: sampled weight %.1f MB%n", p, T / 1048576.0);
      dump("-- by allocation site (top frame [class])", byTop.get(p), T, top);
      dump("-- by first com.arcadedb frame", byOwner.get(p), T, top);
      dump("-- inclusive (any com.arcadedb frame in stack)", byIncl.get(p), T, top);
    }
  }
  static String m(RecordedFrame f) { return f.getMethod().getType().getName() + "." + f.getMethod().getName(); }
  static void dump(String h, Map<String, Long> m, long T, int n) {
    System.out.println(h);
    if (m == null) return;
    m.entrySet().stream().sorted((x, y) -> Long.compare(y.getValue(), x.getValue())).limit(n)
        .forEach(e -> System.out.printf("  %5.1f%%  %s%n", 100.0 * e.getValue() / T, e.getKey()));
  }
}
