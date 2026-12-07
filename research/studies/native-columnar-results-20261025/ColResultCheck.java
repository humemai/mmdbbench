// JVM-side gate for ColResult (no native image): builds a database, answers queries through ColResult.read, writes every reply to OUTDIR as
// <name>.<k>.frame (the new reply) and <name>.<k>.json (the old NativeCodec.appendBatch text of the same batch); check_frames.py decodes and compares.
// usage: java -cp <jars>:<classes>:<this> org.humemai.nativelib.ColResultCheck DBDIR OUTDIR
package org.humemai.nativelib;

import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.database.RID;
import com.arcadedb.query.sql.executor.ResultSet;

import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

public class ColResultCheck {
  public static void main(final String[] a) throws Exception {
    final Path out = Path.of(a[1]);
    Files.createDirectories(out);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE M");
    for (final String p : new String[] { "id INTEGER", "l LONG", "d DOUBLE", "f FLOAT", "b BOOLEAN", "s STRING", "dt DATETIME", "dd DATE",
        "v ARRAY_OF_FLOATS", "lnk LINK" })
      db.command("sql", "CREATE PROPERTY M." + p);
    final long[] longs = { Long.MIN_VALUE, -1, 0, Integer.MAX_VALUE, 1L << 31, 1L << 53, (1L << 53) + 1, 1L << 62, Long.MAX_VALUE };
    final double[] doubles = { -0.0, 0.0, Double.POSITIVE_INFINITY, Double.NEGATIVE_INFINITY, Double.NaN, 1e-300, 0.1, Double.MAX_VALUE,
        Double.MIN_VALUE, 123456789.12345679 };
    final float[] floats = { 0.1f, -0.0f, 3.4028235e38f, 1e-45f };
    final String[] strings = { "", "plain", "café 日本語", "😀 emoji", "quote \" backslash \\ nl \n ctrl \u0001 tab \t",
        "x".repeat(300) };
    final int N = 700; // > 64 rows so that bitmaps outgrow their first 8 bytes; batches of 256 and 2048 below
    db.transaction(() -> {
      RID prev = null;
      for (int i = 0; i < N; i++) {
        final MutableDocument d = db.newDocument("M");
        d.set("id", i);
        if (i % 6 != 5)
          d.set("l", longs[i % longs.length]);
        d.set("d", doubles[i % doubles.length]);
        if (i % 4 != 3)
          d.set("f", floats[i % floats.length]);
        if (i % 5 != 0)
          d.set("b", i % 2 == 0);
        if (i % 7 != 6)
          d.set("s", strings[i % strings.length]);
        d.set("dt", LocalDateTime.of(1969 + i, 1 + i % 12, 1 + i % 28, i % 24, i % 60, i % 60, (i * 7919) % 1000 * 1000));
        d.set("dd", LocalDate.of(1900 + 3 * i, 1 + i % 12, 1 + i % 28));
        final int k = i % 6;
        d.set("v", k == 0 ? vec(32, i) : k == 1 ? vec(8, i) : k == 2 ? new float[0] : k == 3 ? vec(3, i) : k == 4 ? vec(32, i + 100) : null);
        if (i % 3 == 0)
          d.set("x", i * 11); // schemaless: absent in the other rows
        if (i % 9 == 0)
          d.set("note", "n" + i); // schemaless string
        if (i % 7 == 0)
          d.set("m", Map.of("k", i, "w", List.of(1, 2))); // a nested map: a batch holding it goes as JSON
        if (prev != null && i % 2 == 1)
          d.set("lnk", prev);
        d.save();
        prev = d.getIdentity();
      }
    });
    db.command("sql", "CREATE DOCUMENT TYPE P");
    db.command("sql", "CREATE DOCUMENT TYPE Q");
    db.transaction(() -> {
      for (int i = 0; i < 20; i++) { // dense records: every property in every row, same order
        final MutableDocument d = db.newDocument("P");
        d.set("id", i);
        d.set("name", strings[i % strings.length]);
        d.set("score", i / 7.0);
        d.set("vec", vec(32, i));
        d.save();
      }
      for (int i = 0; i < 12; i++) { // sparse records: b absent every third row, c an explicit null every fourth
        final MutableDocument d = db.newDocument("Q");
        d.set("a", i);
        if (i % 3 != 0)
          d.set("b", "b" + i);
        d.set("c", i % 4 == 0 ? null : i * 0.5);
        d.save();
      }
    });
    db.command("sql", "CREATE DOCUMENT TYPE D");
    for (final String p : new String[] { "id INTEGER", "grp INTEGER", "val DOUBLE", "cat STRING", "txt STRING", "vec ARRAY_OF_FLOATS" })
      db.command("sql", "CREATE PROPERTY D." + p);
    db.transaction(() -> { // the probe's wide table: dense records, 256 rows in the first batch
      for (int i = 0; i < 700; i++) {
        final MutableDocument d = db.newDocument("D");
        d.set("id", i);
        d.set("grp", i % 10);
        d.set("val", i * 0.37);
        d.set("cat", "category-" + (i % 20));
        d.set("txt", "t" + "x".repeat(5 + i % 25));
        d.set("vec", vec(32, i));
        d.save();
      }
    });
    // name, query, batch size, minRows
    final Object[][] qs = {
        { "records", "SELECT FROM M ORDER BY id", 1000, 1 },
        { "records_small", "SELECT FROM M WHERE m IS NULL ORDER BY id", 1000, 1 },
        { "records_batches", "SELECT FROM M WHERE m IS NULL ORDER BY id", 5, 1 },
        { "proj", "SELECT id, l, d, f, b, s, dt, dd, v, lnk FROM M WHERE m IS NULL ORDER BY id", 1000, 1 },
        { "proj256", "SELECT id, l, d, f, b, s, dt, dd, v, lnk FROM M WHERE m IS NULL ORDER BY id", 256, 1 },
        { "proj2048", "SELECT id, l, d, f, b, s, dt, dd, v, lnk FROM M WHERE m IS NULL ORDER BY id", 2048, 1 },
        { "records_small256", "SELECT FROM M WHERE m IS NULL ORDER BY id", 256, 1 },
        { "sparse256", "SELECT id, x, note FROM M ORDER BY id", 256, 1 },
        { "proj_batches", "SELECT id, l, d, f, b, s, dt, dd, v, lnk FROM M WHERE m IS NULL ORDER BY id", 7, 1 },
        { "proj_min16", "SELECT id, l, d FROM M ORDER BY id", 1000, 16 },
        { "point", "SELECT id, s, d FROM M WHERE id = 3", 256, 1 },
        { "point_min16", "SELECT id, s, d FROM M WHERE id = 3", 256, 16 },
        { "empty", "SELECT FROM M WHERE id < 0", 256, 1 },
        { "agg", "SELECT count(*) AS c, avg(id) AS a, max(d) AS mx FROM M", 256, 1 },
        { "rids", "SELECT @rid AS r, @type AS t, id FROM M WHERE m IS NULL ORDER BY id", 1000, 1 },
        { "sparse", "SELECT id, x, note FROM M ORDER BY id", 1000, 1 },
        { "mixed_int_double", "SELECT id, ifnull(x, d) AS z FROM M ORDER BY id", 1000, 1 },
        { "lists", "SELECT id, [id, id + 1] AS l2 FROM M ORDER BY id", 1000, 1 },
        { "d_star256", "SELECT FROM D LIMIT 700", 256, 1 },
        { "d_star2048", "SELECT FROM D LIMIT 700", 2048, 1 },
        { "d_proj256", "SELECT id, grp, val, cat, txt, vec FROM D LIMIT 700", 256, 1 },
        { "dense_records", "SELECT FROM P ORDER BY id", 1000, 1 },
        { "dense_records_batches", "SELECT FROM P ORDER BY id", 6, 1 },
        { "sparse_records", "SELECT FROM Q ORDER BY a", 1000, 1 },
        { "emptyprops", "SELECT 1 AS one, 'a' AS two", 256, 1 },
    };
    for (final Object[] q : qs) {
      final String name = (String) q[0];
      final int max = (Integer) q[2], minRows = (Integer) q[3];
      final ResultSet rs1, rs2;
      try {
        rs1 = db.query("sql", (String) q[1]);
        rs2 = db.query("sql", (String) q[1]);
      } catch (final Throwable t) {
        System.out.println("QUERY FAILED " + name + ": " + t.getMessage());
        continue;
      }
      for (int k = 0; k < 100; k++) {
        final ColResult.Reply r = ColResult.read(7, rs1, max, minRows, true);
        if (r.json != null)
          System.out.println(name + " batch " + k + " as JSON: " + ColResult.lastFallback);
        ColResult.lastFallback = null;
        final ByteBuffer bb = ByteBuffer.allocate(r.size());
        r.writeTo(bb);
        Files.write(out.resolve(name + "." + k + ".frame"), bb.array());
        final StringBuilder sb = new StringBuilder("{\"ok\":true,\"rs\":0,");
        final boolean drained = NativeCodec.appendBatch(sb, rs2, max);
        Files.writeString(out.resolve(name + "." + k + ".json"), sb.append('}').toString());
        if (r.drained != drained)
          throw new IllegalStateException(name + " batch " + k + ": drained " + r.drained + " vs " + drained);
        if (drained)
          break;
      }
    }
    db.close();
    System.out.println("ColResultCheck wrote " + out);
  }

  private static float[] vec(final int n, final int seed) {
    final float[] v = new float[n];
    for (int j = 0; j < n; j++)
      v[j] = (float) (((seed * 31 + j * 17) % 1000) / 37.0 - 5.0);
    if (n >= 8) {
      v[1] = Float.NEGATIVE_INFINITY;
      v[2] = -0.0f;
    }
    return v;
  }
}
