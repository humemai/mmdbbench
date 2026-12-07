package com.arcadedb.index.vector;

import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.index.TypeIndex;
import io.github.jbellis.jvector.graph.disk.OnDiskGraphIndex;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import java.io.File;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

/**
 * UNTIMED recall / size check on SIFT-1M (not a unit test: copied into engine/src/test at run time, tag benchmark).
 * System properties: sift.arm NONE|PRODUCT|FUSED|FUSEDNVQ|NVQ, sift.n, sift.queries, sift.db, sift.data. One arm per JVM. Prints lines starting with "SIFT ".
 * No time is reported on purpose: this run proves correctness, recall and size only.
 */
@Tag("benchmark")
class NvqSiftCheck {
  static final int DIM = 128, K = 10;

  @Test
  void run() throws Exception {
    final String arm = System.getProperty("sift.arm", "PRODUCT");
    final int n = Integer.getInteger("sift.n", 1_000_000);
    final int nq = Integer.getInteger("sift.queries", 10_000);
    final String dbPath = System.getProperty("sift.db");
    final String data = System.getProperty("sift.data", "/bench-data/dense1m");
    final float[] train = null;
    final String meta = switch (arm) {
      case "NONE" -> "\"quantization\": \"NONE\"";
      case "PRODUCT" -> "\"quantization\": \"PRODUCT\", \"pqSubspaces\": 32, \"pqClusters\": 256, \"rerankOversample\": 10, \"fusedPQ\": false";
      case "FUSED" -> "\"quantization\": \"PRODUCT\", \"pqSubspaces\": 32, \"pqClusters\": 256, \"rerankOversample\": 10, \"fusedPQ\": true";
      case "NVQ" -> "\"quantization\": \"PRODUCT\", \"pqSubspaces\": 32, \"pqClusters\": 256, \"rerankOversample\": 10, \"fusedPQ\": false, \"nvq\": true";
      case "FUSEDNVQ" -> "\"quantization\": \"PRODUCT\", \"pqSubspaces\": 32, \"pqClusters\": 256, \"rerankOversample\": 10, \"fusedPQ\": true, \"nvq\": true";
      default -> throw new IllegalArgumentException(arm);
    };

    final boolean exists = new File(dbPath).exists();
    if (!exists) {
      final long t0 = System.nanoTime();
      try (final DatabaseFactory factory = new DatabaseFactory(dbPath); final Database db = factory.create()) {
        db.transaction(() -> {
          db.command("sql", "CREATE DOCUMENT TYPE Doc");
          db.command("sql", "CREATE PROPERTY Doc.id LONG");
          db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        });
        try (final RandomAccessFile f = new RandomAccessFile(data + "/sift_train.npy", "r"); final FileChannel ch = f.getChannel()) {
          final int chunk = 20_000;
          final ByteBuffer buf = ByteBuffer.allocate(chunk * DIM * 4).order(ByteOrder.LITTLE_ENDIAN);
          for (int s = 0; s < n; s += chunk) {
            final int c = Math.min(chunk, n - s);
            buf.clear();
            buf.limit(c * DIM * 4);
            ch.read(buf, 128L + (long) s * DIM * 4);
            buf.flip();
            final float[][] block = new float[c][DIM];
            for (int i = 0; i < c; i++)
              for (int j = 0; j < DIM; j++)
                block[i][j] = buf.getFloat();
            final int start = s;
            db.transaction(() -> {
              for (int i = 0; i < c; i++) {
                final MutableDocument d = db.newDocument("Doc");
                d.set("id", (long) (start + i));
                d.set("embedding", block[i]);
                d.save();
              }
            });
          }
        }
        System.out.printf("SIFT arm=%s phase=load n=%d done%n", arm, n);
        db.transaction(() -> db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA { \"dimensions\": " + DIM
            + ", \"similarity\": \"EUCLIDEAN\", " + meta + " }"));
        final LSMVectorIndex index = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()[0];
        index.buildVectorGraphNow();
        System.out.printf("SIFT arm=%s phase=build done%n", arm);
      }
    } else
      System.out.printf("SIFT arm=%s database exists, reusing %s%n", arm, dbPath);

    // sizes
    long total = 0;
    final File[] files = new File(dbPath).listFiles();
    Arrays.sort(files);
    for (final File f : files)
      if (f.isFile()) {
        total += f.length();
        System.out.printf("SIFT arm=%s FILE %s %d%n", arm, f.getName(), f.length());
      }
    System.out.printf("SIFT arm=%s FILE TOTAL %d%n", arm, total);

    // queries and ground truth (ann-benchmarks gt: ids of the exact nearest neighbours, int32, 100 per query)
    final float[][] queries = new float[nq][DIM];
    final int[][] gt = new int[nq][K];
    try (final RandomAccessFile f = new RandomAccessFile(data + "/sift_test.npy", "r"); final FileChannel ch = f.getChannel()) {
      final ByteBuffer b = ByteBuffer.allocate(nq * DIM * 4).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(b, 128L);
      b.flip();
      for (int i = 0; i < nq; i++)
        for (int j = 0; j < DIM; j++)
          queries[i][j] = b.getFloat();
    }
    try (final RandomAccessFile f = new RandomAccessFile(data + "/sift_neighbors.npy", "r"); final FileChannel ch = f.getChannel()) {
      final ByteBuffer b = ByteBuffer.allocate(nq * 100 * 4).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(b, 128L);
      b.flip();
      for (int i = 0; i < nq; i++)
        for (int j = 0; j < 100; j++) {
          final int v = b.getInt();
          if (j < K)
            gt[i][j] = v;
        }
    }

    // a fresh session: the index is searched through the graph file
    try (final DatabaseFactory factory = new DatabaseFactory(dbPath); final Database db = factory.open()) {
      final LSMVectorIndex index = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()[0];
      try (final OnDiskGraphIndex g = index.getGraphFile().loadGraph()) {
        System.out.printf("SIFT arm=%s features=%s nodes=%d graphPages=%d%n", arm, g == null ? "none" : g.getFeatureSet(), g == null ? 0 : g.getIdUpperBound(),
            index.getGraphFile().getTotalPages());
      }
      System.out.printf("SIFT arm=%s metadata nvq=%b fusedPQ=%b quantization=%s rerankOversample=%d%n", arm, index.metadata.nvq, index.metadata.fusedPQ,
          index.metadata.quantizationType, index.metadata.rerankOversample);
      for (final int ef : new int[] { 10, 50, 100, 200, 400 }) {
        double hits = 0;
        int shortAnswers = 0, dups = 0;
        for (int q = 0; q < nq; q++) {
          final Set<Long> ids = new HashSet<>();
          int rows = 0;
          try (final ResultSet rs = db.query("sql", "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, " + K + ", { efSearch: " + ef + " })))",
              (Object) queries[q])) {
            while (rs.hasNext()) {
              ids.add(((Number) rs.next().getProperty("id")).longValue());
              rows++;
            }
          }
          if (rows < K)
            shortAnswers++;
          if (ids.size() != rows)
            dups++;
          for (int j = 0; j < K; j++)
            if (ids.contains((long) gt[q][j]))
              hits++;
        }
        System.out.printf("SIFT arm=%s ef=%d recall@10=%.5f short=%d dup=%d queries=%d%n", arm, ef, hits / (nq * (double) K), shortAnswers, dups, nq);
      }
    }
    System.out.printf("SIFT arm=%s SIFT-CHECK-DONE%n", arm);
  }
}
