// REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;

/** Minimal .npy reader for C-order float32/int32 2-D arrays (header is 128 bytes in these files). */
public final class Npy {
  public final int rows, cols;
  public final MappedByteBuffer buf;
  public Npy(String path) throws IOException {
    try (FileChannel ch = FileChannel.open(Path.of(path), StandardOpenOption.READ)) {
      ByteBuffer h = ByteBuffer.allocate(256).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(h, 0);
      int hl = h.getShort(8) & 0xffff;
      String hdr = new String(h.array(), 10, hl);
      int i = hdr.indexOf("'shape': (") + 10;
      String[] sh = hdr.substring(i, hdr.indexOf(')', i)).split(",");
      rows = Integer.parseInt(sh[0].trim());
      cols = Integer.parseInt(sh[1].trim());
      buf = ch.map(FileChannel.MapMode.READ_ONLY, 10 + hl, ch.size() - 10 - hl);
      buf.order(ByteOrder.LITTLE_ENDIAN);
    }
  }
  public float[] floats(int row) {
    float[] v = new float[cols];
    buf.asFloatBuffer().get(row * cols, v);
    return v;
  }
  public int[] ints(int row, int n) {
    int[] v = new int[n];
    buf.asIntBuffer().get(row * cols, v);
    return v;
  }
  public static long vmKb(String key) {
    try {
      for (String l : Files.readAllLines(Path.of("/proc/self/status")))
        if (l.startsWith(key)) return Long.parseLong(l.replaceAll("[^0-9]", ""));
    } catch (IOException e) { }
    return -1;
  }
}
