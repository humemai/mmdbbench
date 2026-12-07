import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

/** Phase 7: MemorySegment get/set cost per element in a native image (is oracle/graal PR #13215's intrinsic in this build?). */
public class MsProbe {
  static float sink;
  public static void main(String[] args) {
    final int n = 1 << 16, reps = 2000;
    final float[] arr = new float[n];
    final MemorySegment heap = MemorySegment.ofArray(arr);
    final MemorySegment nat = Arena.global().allocate(4L * n, 4);
    for (int round = 0; round < 3; round++) {
      long t = System.nanoTime();
      float s = 0;
      for (int r = 0; r < reps; r++) for (int i = 0; i < n; i++) s += arr[i];
      final double base = (System.nanoTime() - t) / (double) ((long) n * reps);
      t = System.nanoTime();
      for (int r = 0; r < reps; r++) for (int i = 0; i < n; i++) s += heap.get(ValueLayout.JAVA_FLOAT, 4L * i);
      final double hg = (System.nanoTime() - t) / (double) ((long) n * reps);
      t = System.nanoTime();
      for (int r = 0; r < reps; r++) for (int i = 0; i < n; i++) s += nat.get(ValueLayout.JAVA_FLOAT, 4L * i);
      final double ng = (System.nanoTime() - t) / (double) ((long) n * reps);
      t = System.nanoTime();
      for (int r = 0; r < reps; r++) for (int i = 0; i < n; i++) nat.set(ValueLayout.JAVA_FLOAT, 4L * i, r);
      final double ns = (System.nanoTime() - t) / (double) ((long) n * reps);
      t = System.nanoTime();
      for (int r = 0; r < reps; r++) for (int i = 0; i < n; i++) heap.setAtIndex(ValueLayout.JAVA_FLOAT, i, r);
      final double hs = (System.nanoTime() - t) / (double) ((long) n * reps);
      sink += s;
      System.out.printf("ns/element: float[] %.3f  heap-segment get %.3f  native get %.3f  native set %.3f  heap setAtIndex %.3f%n", base, hg, ng, ns, hs);
    }
  }
}
