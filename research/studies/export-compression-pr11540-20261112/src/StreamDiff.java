// REMOVE WHEN: the verdict of export-compression-pr11540-20261112 is posted or dropped and its raw/ files are read.
// A differential of com.arcadedb.integration.misc.ParallelGzipOutputStream alone (the class of ArcadeData/arcadedb PR 11540, head in common.sh), on the head's jars.
// What is written is known by construction: every input comes from a seeded generator, and the expected length, CRC-32 and sha256 are computed from the bytes fed to the stream,
// never from the stream's output. The files are then read by system gzip, Java GZIPInputStream and Python (run.sh, verify_gz.py); this class also reads them with Java.
//   --mode small   sizes 0, 1, c-1, c, c+1, 2c, 5c, random 2.5c+17, repeating pattern 3c+5, text 4c+123 (c = the chunk size: 1024 through the 4-argument constructor, and
//                  1 MiB, the default, through ParallelGzipOutputStream.open) x levels 1 and 6 x threads 1, 2, 4, 8 x write schedules (8 KiB writes, mixed sizes 1..70000, single
//                  bytes for tiny inputs); the same inputs with flush() once in the middle, after every write, and around the first write and the close (head 9ae3048cef: flush()
//                  writes completed chunks); open(out, level, 0) against GZIPOutputStream byte for byte; flush() makes completed chunks reach the underlying stream; a failed flush()
//                  and a failed write(): no valid trailer; negative controls (a changed byte, a changed trailer CRC, a truncated file)
//   --mode edge --id NAME --level L --threads T --total BYTES   one stream of BYTES (more than 4 GiB) of seeded text, written in mixed-size writes, read back by Java
// Rows (JSON lines) go to --out, the files to --work/files and their expectations to --manifest (TSV: id path engine arm kind expect exp_len exp_crc exp_sha exp_body).
import com.arcadedb.integration.misc.ParallelGzipOutputStream;

import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.FilterOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.PrintStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import java.util.zip.CRC32;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public final class StreamDiff {
  static final int RANDOM = 0, PATTERN = 1, TEXT = 2;
  static final int DEFAULT_CHUNK = 1 << 20;
  static final String[] KIND_NAMES = { "random", "pattern", "text" };
  static final String[] WORDS = { "vertex", "edge", "export", "gzip", "chunk", "deflate", "member", "stream", "arcade", "record", "vector", "float", "type", "index", "bucket", "schema" };

  static PrintStream rows;
  static String jdk;
  static Path files;
  static final StringBuilder man = new StringBuilder();

  // ---------------------------------------------------------------- the generator: sequential, deterministic, fast

  static final class Gen {
    final int kind;
    long state;
    long pos;
    long lineNo;
    byte[] pend = new byte[256];
    int pendPos, pendLen;
    static final byte[] PAT = "ArcadeDB export chunk pattern 0123456789\n".getBytes(StandardCharsets.US_ASCII);

    Gen(final int kind, final long seed) {
      this.kind = kind;
      this.state = seed * 0x9E3779B97F4A7C15L + 0x1234567L;
      if (state == 0)
        state = 1;
    }

    long next() {
      long s = state;
      s ^= s << 13;
      s ^= s >>> 7;
      s ^= s << 17;
      state = s;
      return s;
    }

    void fill(final byte[] b, final int off, final int len) {
      final int end = off + len;
      if (kind == RANDOM) {
        int i = off;
        while (i + 8 <= end) {
          final long v = next();
          for (int k = 0; k < 8; k++)
            b[i + k] = (byte) (v >>> (8 * k));
          i += 8;
        }
        if (i < end) {
          final long v = next();
          for (int k = 0; i < end; k++, i++)
            b[i] = (byte) (v >>> (8 * k));
        }
      } else if (kind == PATTERN) {
        for (int i = off; i < end; i++)
          b[i] = PAT[(int) ((pos + i - off) % PAT.length)];
      } else {
        int i = off;
        while (i < end) {
          if (pendPos == pendLen)
            makeLine();
          final int n = Math.min(end - i, pendLen - pendPos);
          System.arraycopy(pend, pendPos, b, i, n);
          pendPos += n;
          i += n;
        }
      }
      pos += len;
    }

    void makeLine() {
      int p = 0;
      p = put(pend, p, "{\"id\":");
      p = putLong(pend, p, lineNo++);
      p = put(pend, p, ",\"w\":\"");
      p = put(pend, p, WORDS[(int) (next() & 15)]);
      pend[p++] = ' ';
      p = put(pend, p, WORDS[(int) (next() & 15)]);
      p = put(pend, p, "\",\"v\":");
      p = putLong(pend, p, (next() >>> 1) % 1000000L);
      pend[p++] = '}';
      pend[p++] = '\n';
      pendPos = 0;
      pendLen = p;
    }

    static int put(final byte[] b, int p, final String s) {
      for (int i = 0; i < s.length(); i++)
        b[p++] = (byte) s.charAt(i);
      return p;
    }

    static int putLong(final byte[] b, int p, long v) {
      if (v == 0) {
        b[p++] = '0';
        return p;
      }
      final int start = p;
      while (v > 0) {
        b[p++] = (byte) ('0' + (v % 10));
        v /= 10;
      }
      for (int i = start, j = p - 1; i < j; i++, j--) {
        final byte t = b[i];
        b[i] = b[j];
        b[j] = t;
      }
      return p;
    }
  }

  /** What was fed to a stream: the expectation of every reader. */
  static final class Fed {
    long len;
    final CRC32 crc = new CRC32();
    final MessageDigest sha = sha();

    String crcHex() {
      return String.format("%08x", crc.getValue());
    }

    String shaHex() {
      return hex(sha.digest());
    }
  }

  static final int W8K = 0, WMIX = 1, WBYTE = 2;
  static final String[] SCHED_NAMES = { "w8k", "wmix", "wbyte" };
  static final int F_NONE = 0, F_MID = 1, F_EVERY = 2, F_EDGE = 3;
  static final String[] FLUSH_NAMES = { "none", "mid", "every", "edge" };

  /** Feeds total bytes of the generator to out in the write schedule, with the flush mode; returns what was fed. */
  static Fed feed(final OutputStream out, final int kind, final long seed, final long total, final int sched, final int flush) throws IOException {
    final Gen g = new Gen(kind, seed);
    final Fed fed = new Fed();
    final byte[] buf = new byte[70001];
    final Gen sizes = new Gen(RANDOM, seed ^ 0x5DEECE66DL);
    boolean flushedMid = false;
    int writes = 0;
    if (flush == F_EDGE)
      out.flush();
    while (fed.len < total) {
      int n;
      if (sched == W8K)
        n = 8192;
      else if (sched == WBYTE)
        n = 1;
      else
        n = 1 + (int) ((sizes.next() >>> 1) % 70000);
      n = (int) Math.min(n, total - fed.len);
      g.fill(buf, 0, n);
      fed.crc.update(buf, 0, n);
      fed.sha.update(buf, 0, n);
      fed.len += n;
      if (sched == WBYTE)
        out.write(buf[0]);
      else
        out.write(buf, 0, n);
      writes++;
      if (flush == F_EVERY)
        out.flush();
      else if (flush == F_MID && !flushedMid && fed.len >= total / 2) {
        out.flush();
        flushedMid = true;
      } else if (flush == F_EDGE && writes == 1) {
        out.flush();
        out.flush();
      }
    }
    if (flush == F_EDGE)
      out.flush();
    return fed;
  }

  static OutputStream open(final OutputStream raw, final int level, final int threads, final int chunk) throws IOException {
    if (chunk == DEFAULT_CHUNK)
      return ParallelGzipOutputStream.open(raw, level, threads);
    return new ParallelGzipOutputStream(raw, level, threads, chunk);
  }

  public static void main(final String[] args) throws Exception {
    final Map<String, String> o = new HashMap<>();
    for (int i = 0; i < args.length; i++)
      o.put(args[i].substring(2), args[++i]);
    jdk = System.getProperty("java.version");
    files = Paths.get(o.get("work")).toAbsolutePath().normalize().resolve("files");
    Files.createDirectories(files);
    final Path outFile = Paths.get(o.get("out")).toAbsolutePath().normalize();
    Files.createDirectories(outFile.getParent());
    rows = new PrintStream(new FileOutputStream(outFile.toFile(), true), true, "UTF-8");
    final Path manifest = Paths.get(o.get("manifest")).toAbsolutePath().normalize();
    row("env", "\"java_version\":" + q(jdk) + ",\"cpus\":" + Runtime.getRuntime().availableProcessors() + ",\"mode\":" + q(o.get("mode")));
    if (o.get("mode").equals("edge"))
      edge(o.get("id"), Integer.parseInt(o.get("level")), Integer.parseInt(o.get("threads")), Long.parseLong(o.get("total")), manifest);
    else
      small(manifest);
    row("done", "\"ok\":true");
    System.exit(0);
  }

  // ---------------------------------------------------------------- the small differential

  static void small(final Path manifest) throws Exception {
    final int[] levels = { 1, 6 };
    final int[] threads = { 1, 2, 4, 8 };
    final int[] chunks = { 1024, DEFAULT_CHUNK };
    int seq = 0;
    final Map<String, String> byteSha = new HashMap<>();   // group -> file sha of the first thread count, for the thread-independence report
    for (final int c : chunks) {
      final Object[][] inputs = {
          { "empty", 0L, TEXT }, { "one", 1L, RANDOM }, { "cm1", (long) c - 1, RANDOM }, { "c", (long) c, RANDOM }, { "cp1", (long) c + 1, RANDOM },
          { "2c", 2L * c, PATTERN }, { "5c", 5L * c, TEXT }, { "rand", (long) (2.5 * c) + 17, RANDOM }, { "pat", 3L * c + 5, PATTERN }, { "text", 4L * c + 123, TEXT } };
      for (int ii = 0; ii < inputs.length; ii++) {
        final String in = (String) inputs[ii][0];
        final long size = (Long) inputs[ii][1];
        final int kind = (Integer) inputs[ii][2];
        for (final int level : levels) {
          int sched = (ii + level) % 3;
          if (sched == WBYTE && size > 8192)
            sched = WMIX;
          for (final int t : threads) {
            final String id = String.format("s%04d-c%d-%s-l%d-t%d", seq++, c, in, level, t);
            writeOne(id, "stream", in, kind, size, c, level, t, sched, F_NONE, ii * 31L + level, byteSha);
          }
        }
      }
    }
    // flush cases: the same kind of inputs, flush() in the middle, after every write, around the first write and the close
    for (final int c : chunks) {
      final Object[][] inputs = { { "empty", 0L, TEXT }, { "one", 1L, RANDOM }, { "c", (long) c, RANDOM }, { "rand", (long) (2.5 * c) + 17, RANDOM }, { "text", 4L * c + 123, TEXT } };
      for (int ii = 0; ii < inputs.length; ii++) {
        final String in = (String) inputs[ii][0];
        final long size = (Long) inputs[ii][1];
        final int kind = (Integer) inputs[ii][2];
        for (final int level : levels)
          for (final int fl : new int[] { F_MID, F_EVERY, F_EDGE })
            for (final int t : threads) {
              final String id = String.format("f%04d-c%d-%s-l%d-t%d-fl%s", seq++, c, in, level, t, FLUSH_NAMES[fl]);
              writeOne(id, "flush", in, kind, size, c, level, t, fl == F_EVERY ? W8K : WMIX, fl, ii * 17L + level + fl, byteSha);
            }
      }
    }
    // head 692de48d1a (a test of lvca's): incompressible input far past the 2 x threads chunks in flight: every chunk comes out larger than it went in
    for (final int level : new int[] { 0, 1, 9 })
      for (final int t : new int[] { 1, 2, 8 }) {
        writeOne(String.format("i%04d-c1024-rand40-l%d-t%d", seq++, level, t), "incomp", "rand40", RANDOM, 40L * 1024 + 333, 1024, level, t, WMIX, F_NONE, 70L + level, byteSha);
        writeOne(String.format("i%04d-c1048576-rand10-l%d-t%d", seq++, level, t), "incomp", "rand10", RANDOM, 10L * DEFAULT_CHUNK + 333, DEFAULT_CHUNK, level, t, WMIX, F_NONE, 80L + level, byteSha);
      }
    // threads 0 is the JDK's stream: the same bytes as GZIPOutputStream at that level
    for (final int level : levels)
      for (int k = 0; k < 3; k++) {
        final long size = k == 0 ? 0 : k == 1 ? 3L * DEFAULT_CHUNK + 5 : 700000;
        final byte[] a = viaOpen0(level, k, size);
        final byte[] b = viaJdk(level, k, size);
        row("ref0", "\"level\":" + level + ",\"input\":" + q(KIND_NAMES[k] + "-" + size) + ",\"bytes\":" + a.length + ",\"equal\":" + Arrays.equals(a, b));
      }
    flushProgress(manifest);
    failCases();
    negativeControls(seq);
    Files.writeString(manifest, man.toString(), StandardCharsets.UTF_8, StandardOpenOption.CREATE, StandardOpenOption.APPEND);
  }

  static byte[] viaOpen0(final int level, final int kind, final long size) throws IOException {
    final java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
    try (final OutputStream s = ParallelGzipOutputStream.open(bo, level, 0)) {
      feed(s, kind, 7, size, W8K, F_NONE);
    }
    return bo.toByteArray();
  }

  static byte[] viaJdk(final int level, final int kind, final long size) throws IOException {
    final java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
    try (final OutputStream s = new GZIPOutputStream(bo) {
      {
        def.setLevel(level);
      }
    }) {
      feed(s, kind, 7, size, W8K, F_NONE);
    }
    return bo.toByteArray();
  }

  static void writeOne(final String id, final String kindLabel, final String input, final int kind, final long size, final int chunk, final int level, final int threads,
      final int sched, final int flush, final long seed, final Map<String, String> byteSha) throws Exception {
    final Path f = files.resolve(id + ".gz");
    Fed fed;
    String err = "";
    try (final OutputStream raw = new FileOutputStream(f.toFile()); final OutputStream s = open(raw, level, threads, chunk)) {
      fed = feed(s, kind, seed, size, sched, flush);
    } catch (final Throwable t) {
      row("stream", "\"id\":" + q(id) + ",\"kind\":" + q(kindLabel) + ",\"write_error\":" + q(t.getClass().getSimpleName() + ": " + t.getMessage()));
      throw t;
    }
    final String fileSha = sha256File(f);
    final String group = String.format("%s-c%d-%s-l%d-s%d-f%d", kindLabel, chunk, input, level, sched, flush);
    final String first = byteSha.putIfAbsent(group, fileSha);
    final String[] jr = javaRead(f);
    row("stream", "\"id\":" + q(id) + ",\"kind\":" + q(kindLabel) + ",\"input\":" + q(input) + ",\"size\":" + size + ",\"chunk\":" + chunk + ",\"level\":" + level + ",\"threads\":" + threads
        + ",\"sched\":" + q(SCHED_NAMES[sched]) + ",\"flush\":" + q(FLUSH_NAMES[flush]) + ",\"exp_len\":" + fed.len + ",\"exp_crc\":" + q(fed.crcHex()) + ",\"exp_sha256\":" + q(fed.shaHex())
        + ",\"bytes\":" + Files.size(f) + ",\"file_sha256\":" + q(fileSha) + ",\"same_bytes_as_first_thread_count\":" + (first == null || first.equals(fileSha)) + ",\"java_len\":" + jr[0]
        + ",\"java_crc\":" + q(jr[1]) + ",\"java_sha256\":" + q(jr[2]) + ",\"java_error\":" + q(jr[3]));
    manifest(id, f, kindLabel, "ok", fed);
  }

  static void manifest(final String id, final Path f, final String kind, final String expect, final Fed fed) {
    man.append(id).append('\t').append(f).append("\thead\t").append(kind).append('\t').append(kind).append('\t').append(expect).append('\t')
        .append(fed == null ? "-" : String.valueOf(fed.len)).append('\t').append(fed == null ? "-" : fed.crcHex()).append('\t').append(fed == null ? "-" : fed.shaHex()).append("\t-\n");
  }

  /** Head 9ae3048cef: flush() writes the completed chunks. Two chunks (below the 2 x threads in flight that make a write drain) are written, the underlying stream holds the header only; then flush() is polled. */
  static void flushProgress(final Path manifest) throws Exception {
    for (final int t : new int[] { 4, 8 }) {
      final String id = "fp-t" + t;
      final Path f = files.resolve(id + ".gz");
      final CountingOut co = new CountingOut(new FileOutputStream(f.toFile()));
      final long total = 3L * DEFAULT_CHUNK + 1000;
      final Gen g = new Gen(RANDOM, 99);
      final Fed fed = new Fed();
      long before = -1, after = -1, waitedMs = -1;
      try (final OutputStream s = ParallelGzipOutputStream.open(co, 1, t)) {
        final byte[] b = new byte[(int) total];
        g.fill(b, 0, b.length);
        fed.crc.update(b, 0, b.length);
        fed.sha.update(b, 0, b.length);
        fed.len = b.length;
        s.write(b, 0, b.length);
        before = co.count;
        final long t0 = System.nanoTime();
        while ((System.nanoTime() - t0) < 10_000_000_000L) {
          s.flush();
          if (co.count > 10) {
            break;
          }
          Thread.sleep(25);
        }
        waitedMs = (System.nanoTime() - t0) / 1_000_000;
        after = co.count;
      }
      final String[] jr = javaRead(f);
      row("flush_progress", "\"id\":" + q(id) + ",\"threads\":" + t + ",\"bytes_before_flush\":" + before + ",\"bytes_after_flush\":" + after + ",\"waited_ms\":" + waitedMs
          + ",\"precondition_header_only\":" + (before == 10) + ",\"progress\":" + (after > 10) + ",\"exp_len\":" + fed.len + ",\"exp_crc\":" + q(fed.crcHex())
          + ",\"java_len\":" + jr[0] + ",\"java_crc\":" + q(jr[1]) + ",\"java_sha256\":" + q(jr[2]) + ",\"exp_sha256\":" + q(fed.shaHex()) + ",\"java_error\":" + q(jr[3]));
      manifest(id, f, "flush", "ok", fed);
    }
  }

  static final class CountingOut extends FilterOutputStream {
    volatile long count;

    CountingOut(final OutputStream out) {
      super(out);
    }

    @Override
    public void write(final int b) throws IOException {
      out.write(b);
      count++;
    }

    @Override
    public void write(final byte[] b, final int off, final int len) throws IOException {
      out.write(b, off, len);
      count += len;
    }
  }

  static final class FailingOut extends FilterOutputStream {
    final int failFlushAt;
    final int failWriteAt;
    int flushes, writes;

    FailingOut(final OutputStream out, final int failFlushAt, final int failWriteAt) {
      super(out);
      this.failFlushAt = failFlushAt;
      this.failWriteAt = failWriteAt;
    }

    @Override
    public void write(final int b) throws IOException {
      if (++writes == failWriteAt)
        throw new IOException("injected write failure");
      out.write(b);
    }

    @Override
    public void write(final byte[] b, final int off, final int len) throws IOException {
      if (++writes == failWriteAt)
        throw new IOException("injected write failure");
      out.write(b, off, len);
    }

    @Override
    public void flush() throws IOException {
      if (++flushes == failFlushAt)
        throw new IOException("injected flush failure");
      out.flush();
    }
  }

  /** A failed flush() and a failed write(): the stream must refuse more writes, and close() must not terminate the file. The file is expected broken (manifest expect = fail). */
  static void failCases() throws Exception {
    for (final int t : new int[] { 1, 4 })
      for (final int level : new int[] { 1, 6 })
        for (final String mode : new String[] { "flush", "write" }) {
          final String id = "x-" + mode + "-fail-l" + level + "-t" + t;
          final Path f = files.resolve(id + ".gz");
          final int chunk = 1024;
          final FailingOut fo = new FailingOut(new FileOutputStream(f.toFile()), mode.equals("flush") ? 1 : -1, mode.equals("write") ? 2 : -1);
          final OutputStream s = new ParallelGzipOutputStream(fo, level, t, chunk);
          final byte[] data = new byte[mode.equals("flush") ? 3584 : 12 * chunk];
          new Gen(RANDOM, 5).fill(data, 0, data.length);
          boolean firstThrew = false, writeAfterThrew = false, flushAfterThrew = false, closeThrew = false;
          String firstError = "";
          try {
            s.write(data, 0, data.length);
            if (mode.equals("flush"))
              s.flush();
          } catch (final IOException e) {
            firstThrew = true;
            firstError = e.getMessage();
          }
          try {
            s.write(7);
          } catch (final IOException e) {
            writeAfterThrew = true;
          }
          try {
            s.flush();
          } catch (final IOException e) {
            flushAfterThrew = true;
          }
          try {
            s.close();
          } catch (final IOException e) {
            closeThrew = true;
          }
          final String[] jr = javaRead(f);
          row("fail_case", "\"id\":" + q(id) + ",\"mode\":" + q(mode) + ",\"level\":" + level + ",\"threads\":" + t + ",\"first_call_threw\":" + firstThrew + ",\"first_error\":" + q(String.valueOf(firstError))
              + ",\"write_after_threw\":" + writeAfterThrew + ",\"flush_after_threw\":" + flushAfterThrew + ",\"close_threw\":" + closeThrew + ",\"bytes\":" + Files.size(f)
              + ",\"java_error\":" + q(jr[3]));
          manifest(id, f, "fail", "fail", null);
        }
  }

  /** Negative controls: a valid file with one byte of the deflate data changed, the trailer CRC changed, and the last 8 bytes cut off. Every reader must reject each. */
  static void negativeControls(final int seq) throws Exception {
    final String id = "n-base";
    final Path f = files.resolve(id + ".gz");
    final Fed fed;
    try (final OutputStream raw = new FileOutputStream(f.toFile()); final OutputStream s = ParallelGzipOutputStream.open(raw, 6, 4)) {
      fed = feed(s, RANDOM, 3, 2L * DEFAULT_CHUNK + 4321, WMIX, F_NONE);
    }
    final byte[] all = Files.readAllBytes(f);
    final byte[][] variants = new byte[3][];
    final String[] names = { "n-flipbyte", "n-badcrc", "n-trunc" };
    variants[0] = all.clone();
    variants[0][all.length / 3] ^= 0x55;
    variants[1] = all.clone();
    variants[1][all.length - 8] ^= 0x01;
    variants[2] = Arrays.copyOf(all, all.length - 8);
    for (int i = 0; i < 3; i++) {
      final Path nf = files.resolve(names[i] + ".gz");
      Files.write(nf, variants[i]);
      final String[] jr = javaRead(nf);
      row("neg_control", "\"id\":" + q(names[i]) + ",\"java_error\":" + q(jr[3]) + ",\"java_detected\":" + !jr[3].isEmpty());
      manifest(names[i], nf, "neg", "fail", null);
    }
    final String[] jb = javaRead(f);
    row("neg_base", "\"id\":" + q(id) + ",\"java_len\":" + jb[0] + ",\"java_crc\":" + q(jb[1]) + ",\"java_sha256\":" + q(jb[2]) + ",\"java_error\":" + q(jb[3]));
    manifest(id, f, "neg", "ok", fed);
  }

  // ---------------------------------------------------------------- the stream above 4 GiB

  static void edge(final String id, final int level, final int threads, final long total, final Path manifest) throws Exception {
    final Path f = files.resolve(id + ".gz");
    final long t0 = System.nanoTime();
    final Fed fed;
    try (final OutputStream raw = new FileOutputStream(f.toFile()); final OutputStream s = ParallelGzipOutputStream.open(raw, level, threads)) {
      fed = feed(s, TEXT, 4242, total, WMIX, F_NONE);
    }
    final double wrote = (System.nanoTime() - t0) / 1e9;
    final long bytes = Files.size(f);
    final long t1 = System.nanoTime();
    final String[] jr = javaRead(f);
    final double read = (System.nanoTime() - t1) / 1e9;
    row("edge", "\"id\":" + q(id) + ",\"level\":" + level + ",\"threads\":" + threads + ",\"total\":" + total + ",\"above_4gib\":" + (total >= (1L << 32)) + ",\"exp_len\":" + fed.len
        + ",\"exp_crc\":" + q(fed.crcHex()) + ",\"exp_sha256\":" + q(fed.shaHex()) + ",\"exp_isize\":" + (fed.len & 0xFFFFFFFFL) + ",\"bytes\":" + bytes + ",\"write_s\":" + String.format("%.1f", wrote)
        + ",\"read_s\":" + String.format("%.1f", read) + ",\"java_len\":" + jr[0] + ",\"java_crc\":" + q(jr[1]) + ",\"java_sha256\":" + q(jr[2]) + ",\"java_error\":" + q(jr[3]));
    manifest(id, f, "edge", "ok", fed);
    Files.writeString(manifest, man.toString(), StandardCharsets.UTF_8, StandardOpenOption.CREATE, StandardOpenOption.APPEND);
  }

  // ---------------------------------------------------------------- helpers

  /** A streaming Java read: [length, crc32 hex, sha256, error ("" when the read completed)]. */
  static String[] javaRead(final Path f) throws Exception {
    final MessageDigest md = sha();
    final CRC32 crc = new CRC32();
    long len = 0;
    String err = "";
    try (final InputStream in = new GZIPInputStream(new FileInputStream(f.toFile()), 1 << 16)) {
      final byte[] buf = new byte[1 << 20];
      int r;
      while ((r = in.read(buf)) > 0) {
        md.update(buf, 0, r);
        crc.update(buf, 0, r);
        len += r;
      }
    } catch (final Throwable t) {
      err = t.getClass().getSimpleName() + ": " + t.getMessage();
    }
    return new String[] { String.valueOf(len), String.format("%08x", crc.getValue()), hex(md.digest()), err };
  }

  static String sha256File(final Path f) throws Exception {
    final MessageDigest md = sha();
    try (final InputStream in = new FileInputStream(f.toFile())) {
      final byte[] buf = new byte[1 << 16];
      int r;
      while ((r = in.read(buf)) > 0)
        md.update(buf, 0, r);
    }
    return hex(md.digest());
  }

  static MessageDigest sha() {
    try {
      return MessageDigest.getInstance("SHA-256");
    } catch (final Exception e) {
      throw new IllegalStateException(e);
    }
  }

  static String hex(final byte[] b) {
    final StringBuilder sb = new StringBuilder();
    for (final byte x : b)
      sb.append(String.format("%02x", x));
    return sb.toString();
  }

  static String q(final String s) {
    final StringBuilder sb = new StringBuilder("\"");
    for (int i = 0; i < s.length(); i++) {
      final char c = s.charAt(i);
      if (c == '\\' || c == '"')
        sb.append('\\').append(c);
      else if (c < 0x20)
        sb.append(String.format("\\u%04x", (int) c));
      else
        sb.append(c);
    }
    return sb.append('"').toString();
  }

  static void row(final String phase, final String rest) {
    final String line = "{\"study\":\"export-compression-pr11540-20261112\",\"tool\":\"StreamDiff\",\"jdk\":" + q(jdk) + ",\"phase\":" + q(phase) + (rest.isEmpty() ? "" : "," + rest) + "}";
    rows.println(line);
    if (!phase.equals("stream"))
      System.out.println("ROW " + line);
    System.out.flush();
  }
}
