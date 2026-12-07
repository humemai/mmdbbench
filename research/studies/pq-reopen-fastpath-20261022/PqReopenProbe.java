import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.schema.DocumentType;
import com.arcadedb.schema.Type;

import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Map;

/** PqReopenProbe PHASE ARM DB N: untimed laptop probe of the first vector search after a reopen (SIFT, EUCLIDEAN). */
public class PqReopenProbe {
  static final String D = System.getProperty("user.home") + "/bench-data/dense1m/";
  static final String SQL = "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, { efSearch: 100 })))";

  public static void main(final String[] a) throws Exception {
    final String phase = a[0], arm = a[1], path = a[2];
    final int n = Integer.parseInt(a[3]);
    if (phase.equals("build"))
      build(arm, path, n);
    else
      reopen(arm, path);
  }

  static MappedByteBuffer npy(final String name, final int[] shape) throws Exception {
    final FileChannel ch = FileChannel.open(Path.of(D + name), StandardOpenOption.READ);
    final MappedByteBuffer head = ch.map(FileChannel.MapMode.READ_ONLY, 0, 4096);
    final int headerLen = (head.get(8) & 0xff) | ((head.get(9) & 0xff) << 8);
    final String header = new String(Files.readAllBytes(Path.of(D + name)), 0, 10 + headerLen, StandardCharsets.US_ASCII);
    if (!header.contains("<f4") || header.contains("True"))
      throw new IllegalStateException("unexpected npy header: " + header);
    final var m = java.util.regex.Pattern.compile("\\((\\d+), (\\d+)\\)").matcher(header);
    if (!m.find())
      throw new IllegalStateException("no shape: " + header);
    shape[0] = Integer.parseInt(m.group(1));
    shape[1] = Integer.parseInt(m.group(2));
    final MappedByteBuffer data = ch.map(FileChannel.MapMode.READ_ONLY, 10 + headerLen, (long) shape[0] * shape[1] * 4);
    data.order(ByteOrder.LITTLE_ENDIAN);
    return data;
  }

  static float[] row(final MappedByteBuffer data, final int dim, final int i) {
    final float[] v = new float[dim];
    for (int d = 0; d < dim; d++)
      v[d] = data.getFloat((i * dim + d) * 4);
    return v;
  }

  static LSMVectorIndex index(final Database db) {
    return (LSMVectorIndex) db.getSchema().getType("Doc").getPolymorphicIndexByProperties("embedding").getIndexesOnBuckets()[0];
  }

  static void build(final String arm, final String path, final int n) throws Exception {
    final int[] shape = new int[2];
    final MappedByteBuffer x = npy("sift_train.npy", shape);
    final int dim = shape[1];
    try (final DatabaseFactory f = new DatabaseFactory(path)) {
      if (f.exists())
        throw new IllegalStateException("exists: " + path);
      final Database db = f.create();
      db.transaction(() -> {
        final DocumentType t = db.getSchema().createDocumentType("Doc");
        t.createProperty("id", Type.LONG);
        t.createProperty("embedding", Type.ARRAY_OF_FLOATS);
      });
      db.begin();
      for (int i = 0; i < n; i++) {
        final MutableDocument d = db.newDocument("Doc");
        d.set("id", (long) i);
        d.set("embedding", row(x, dim, i));
        d.save();
        if (i % 20000 == 19999) {
          db.commit();
          db.begin();
        }
      }
      db.commit();
      final String meta = "{\"dimensions\": " + dim + ", \"similarity\": \"EUCLIDEAN\", \"quantization\": \"" + arm + "\""
          + (arm.equals("PRODUCT") ? ", \"pqSubspaces\": 32, \"pqClusters\": 256" : "") + "}";
      long t0 = System.nanoTime();
      db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + meta);
      final double create = (System.nanoTime() - t0) / 1e9;
      t0 = System.nanoTime();
      index(db).buildVectorGraphNow();
      final double graph = (System.nanoTime() - t0) / 1e9;
      System.out.println("\nPROBE {\"phase\":\"build\",\"arm\":\"" + arm + "\",\"n\":" + n + ",\"create_s\":" + create + ",\"build_graph_now_s\":" + graph + "}");
      db.close();
    }
  }

  static void reopen(final String arm, final String path) throws Exception {
    final int[] shape = new int[2];
    final MappedByteBuffer q = npy("sift_test.npy", shape);
    final float[] query = row(q, shape[1], 0);
    try (final DatabaseFactory f = new DatabaseFactory(path)) {
      long t0 = System.nanoTime();
      final Database db = f.open();
      final double open = (System.nanoTime() - t0) / 1e9;
      final LSMVectorIndex idx = index(db);
      t0 = System.nanoTime();
      final var rs = db.query("sql", SQL, (Object) query);
      int rows = 0;
      while (rs.hasNext()) {
        rs.next();
        rows++;
      }
      final double first = (System.nanoTime() - t0) / 1e9;
      t0 = System.nanoTime();
      final var rs2 = db.query("sql", SQL, (Object) query);
      while (rs2.hasNext())
        rs2.next();
      final double second = (System.nanoTime() - t0) / 1e9;
      final Map<String, Long> s = idx.getStats();
      System.out.println("\nPROBE {\"phase\":\"reopen\",\"arm\":\"" + arm + "\",\"open_s\":" + open + ",\"first_search_s\":" + first
          + ",\"second_search_s\":" + second + ",\"rows\":" + rows + ",\"graphLoadsFromOrdinalMap\":" + s.get("graphLoadsFromOrdinalMap")
          + ",\"graphRebuildCount\":" + s.get("graphRebuildCount") + ",\"graphNodeCount\":" + s.get("graphNodeCount") + "}");
      db.close();
    }
  }
}
