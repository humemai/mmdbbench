import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;

/** Raw disk floor on the run's filesystem: append BYTES then force(false) (fdatasync), N times; and the same into a preallocated file. */
public class FsyncFloor {
  public static void main(String[] a) throws Exception {
    final int bytes = Integer.parseInt(a[1]), n = Integer.parseInt(a[2]);
    final ByteBuffer buf = ByteBuffer.allocateDirect(bytes);
    for (int i = 0; i < bytes; i++) buf.put((byte) i);
    for (String mode : new String[] { "append", "prealloc" }) {
      final Path p = Path.of(a[0], "floor-" + mode);
      try (FileChannel ch = FileChannel.open(p, StandardOpenOption.CREATE, StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING)) {
        if (mode.equals("prealloc")) { ch.write(ByteBuffer.allocate(1), (long) bytes * n); ch.force(true); }
        long worst = 0, sum = 0;
        for (int i = 0; i < n + 20; i++) {
          buf.clear();
          final long t0 = System.nanoTime();
          ch.write(buf, (long) i * bytes);
          ch.force(false);
          final long t = System.nanoTime() - t0;
          if (i >= 20) { sum += t; worst = Math.max(worst, t); }
        }
        System.out.printf("RESULT floor %s bytes %d n %d mean_ms %.3f max_ms %.3f%n", mode, bytes, n, sum / 1e6 / n, worst / 1e6);
      }
    }
  }
}
