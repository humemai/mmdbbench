// How many bytes does a 1536-d ARRAY_OF_FLOATS row take on disk, and how many rows fit a bucket page? (2026-10-28) BinarySerializer writes each float as a zigzag varint of
// Float.floatToIntBits (putNumber), which is 5 bytes for any float of ordinary magnitude; the 26.10.2 dbpedia-1536 prep had a 936247296 B bucket for 100000 rows,
// = 14286 pages of 65536 B = 7 rows per page. Prints: the serialized size of one document (random unit vector, like an embedding), the size of the same float[] at
// 4 bytes each, the bucket's page count and page size after N rows, rows per page, and bucket bytes against N x DIM x 4.
import com.arcadedb.database.*;
import com.arcadedb.engine.LocalBucket;
import com.arcadedb.serializer.BinarySerializer;
import java.util.*;

public class RecordBytes {
  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final int n = Integer.parseInt(a[1]), dim = Integer.parseInt(a[2]);
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        final Random r = new Random(7);
        for (int b = 0; b < n; b += 2000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 2000); i++) {
          final float[] v = new float[dim]; double q = 0; for (int j = 0; j < dim; j++) { v[j] = (float) r.nextGaussian(); q += v[j] * v[j]; }
          final float inv = (float) (1 / Math.sqrt(q)); for (int j = 0; j < dim; j++) v[j] *= inv;
          db.newDocument("Doc").set("id", i).set("embedding", v).save(); } }); }
        final MutableDocument one = db.newDocument("Doc"); final float[] v = new float[dim]; for (int j = 0; j < dim; j++) v[j] = (float) (r.nextGaussian() / Math.sqrt(dim));
        one.set("id", 1).set("embedding", v);
        final Binary bin = new BinarySerializer(db.getConfiguration()).serialize((DatabaseInternal) db, one);
        System.out.println("INFO one document serialized: " + bin.size() + " B; the float[] alone at 4 B per float: " + 4 * dim + " B");
        final LocalBucket bucket = (LocalBucket) db.getSchema().getType("Doc").getBuckets(false).get(0);
        final long pages = bucket.getTotalPages(); final int pageSize = bucket.getPageSize();
        System.out.printf(Locale.ROOT, "RESULT rows %d dim %d pages %d page_size %d rows_per_page %.2f bucket_bytes %d raw_float_bytes %d ratio %.3f%n",
            n, dim, pages, pageSize, n / (double) pages, pages * pageSize, (long) n * dim * 4, pages * pageSize / ((double) n * dim * 4));
      }
    }
    System.out.println("RESULT java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
  }
}
