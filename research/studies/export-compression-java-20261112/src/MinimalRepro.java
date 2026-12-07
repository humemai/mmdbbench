import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.integration.exporter.Exporter;

import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.zip.*;

/** usage: MinimalRepro <vertices> <empty work dir>. Engine API only: no server, no Python. */
public class MinimalRepro {
  static final class Gz extends GZIPOutputStream { // GZIPOutputStream with a deflate level
    Gz(OutputStream o, int level) throws IOException { super(o); def.setLevel(level); }
  }

  public static void main(String[] a) throws Exception {
    int n = Integer.parseInt(a[0]);
    File dir = new File(a[1]);
    Database db = new DatabaseFactory(new File(dir, "db").getPath()).create();
    db.command("sql", "CREATE VERTEX TYPE Item");
    db.command("sql", "CREATE PROPERTY Item.p_vec ARRAY_OF_FLOATS");
    Random r = new Random(1);
    for (int s = 0; s < n; s += 1000) {
      db.begin();
      for (int i = s; i < Math.min(n, s + 1000); i++) {
        float[] v = new float[768];
        for (int k = 0; k < v.length; k++) v[k] = r.nextFloat() * 2f - 1f;
        db.newVertex("Item").set("p_id", (long) i).set("p_vec", v).save();
      }
      db.commit();
    }
    // 1. the engine's own export: JsonlExporterFormat wraps the file in a GZIPOutputStream (default level, one thread)
    File tgz = new File(dir, "exp.jsonl.tgz"), plain = new File(dir, "exp.jsonl");
    long t = System.nanoTime();
    new Exporter(db, tgz.getPath()).setOverwrite(true).setFormat("jsonl").exportDatabase();
    System.out.printf("engine export, gzip default: %7.2f s %,13d bytes%n", (System.nanoTime() - t) / 1e9, tgz.length());
    // 2. the plain text the exporter fed to gzip
    try (InputStream in = new GZIPInputStream(new FileInputStream(tgz)); OutputStream out = new FileOutputStream(plain)) {
      in.transferTo(out);
    }
    // 3. the same plain bytes: gzip level 6 (the default), level 1, 4 threads at level 6, no compression
    for (String mode : new String[] {"gzip-6", "gzip-1", "gzip-6-4-threads", "none"}) {
      File f = new File(dir, mode + ".jsonl.tgz");
      t = System.nanoTime();
      if (mode.equals("gzip-6-4-threads")) parallel(plain, f, 4, 6);
      else if (mode.equals("none")) java.nio.file.Files.copy(plain.toPath(), (f = new File(dir, "none.jsonl")).toPath());
      else try (InputStream in = new FileInputStream(plain); OutputStream out = new Gz(new FileOutputStream(f), Integer.parseInt(mode.substring(5)))) {
        in.transferTo(out);
      }
      System.out.printf("%-28s %7.2f s %,13d bytes%n", mode, (System.nanoTime() - t) / 1e9, f.length());
    }
    db.close();
    System.exit(0);
  }

  /** 8 MiB blocks, each a complete gzip member, written in order: a valid multi-member .gz that gunzip and the importer read. */
  static void parallel(File in, File out, int threads, int level) throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(threads);
    ArrayDeque<Future<byte[]>> pending = new ArrayDeque<>();
    try (InputStream is = new FileInputStream(in); OutputStream os = new FileOutputStream(out)) {
      byte[] b;
      while ((b = is.readNBytes(8 << 20)).length > 0) {
        byte[] blk = b;
        pending.add(pool.submit(() -> {
          ByteArrayOutputStream bo = new ByteArrayOutputStream();
          try (OutputStream g = new Gz(bo, level)) { g.write(blk); }
          return bo.toByteArray();
        }));
        if (pending.size() >= 2 * threads) os.write(pending.removeFirst().get());
      }
      while (!pending.isEmpty()) os.write(pending.removeFirst().get());
    } finally {
      pool.shutdown();
    }
  }
}
