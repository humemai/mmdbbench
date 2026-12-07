// PR ArcadeData/arcadedb#10783 (Cypher 25 SEARCH, fixes #10776) at scale, untimed (2026-10-28). N random unit vectors (seed 7) on vertex type Doc with an
// int `grp` uniform in [0, 1000); selectivity 50/10/1/0.1% = grp < 500/100/10/1. NQ random unit queries (seed 99) per selectivity; truth = exact
// cosine top-10 over the MATCHING rows. Shapes: cypher-search (SEARCH with the inner WHERE, the PR), sql-filter (vectorNeighbors filter: subquery),
// cypher-post (queryNodes then WHERE: the shape #10685 is about). Per shape and selectivity: rows returned (mean, and queries under 10), recall@10,
// p50 ms (wall, untimed, information only). Engine errors are printed as INFO and the shape is skipped.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import java.util.*;

public class Search10783 {
  static float[] unit(Random r, int dim) { float[] v = new float[dim]; double s = 0; for (int i = 0; i < dim; i++) { v[i] = (float) r.nextGaussian(); s += v[i] * v[i]; }
    float n = (float) Math.sqrt(s); for (int i = 0; i < dim; i++) v[i] /= n; return v; }
  interface Shape { List<Integer> run(Database db, float[] q, int t); }

  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final int nq = Integer.parseInt(a[3]);
    // optional a[4] = a prepared data dir (base.npy, q.npy, meta.json): real vectors instead of random ones (random high-dimensional vectors are hard for any graph index)
    final float[][] base = a.length > 4 ? npy(java.nio.file.Paths.get(a[4], "base.npy")) : null, qs = a.length > 4 ? npy(java.nio.file.Paths.get(a[4], "q.npy")) : null;
    final boolean euclid = a.length > 4 && new String(java.nio.file.Files.readAllBytes(java.nio.file.Paths.get(a[4], "meta.json"))).contains("EUCLIDEAN");
    final int n = base != null ? base.length : Integer.parseInt(a[1]), dim = base != null ? base[0].length : Integer.parseInt(a[2]);
    final int[] T = {500, 100, 10, 1};
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS 1"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.grp INTEGER");
        db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        final Random r = new Random(7); final float[][] vec = new float[n][]; final int[] bucket = new int[n];
        for (int b = 0; b < n; b += 5000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 5000); i++) { vec[i] = base != null ? base[i] : unit(r, dim); bucket[i] = r.nextInt(1000);
          db.newVertex("Doc").set("id", i).set("grp", bucket[i]).set("embedding", vec[i]).save(); } }); }
        db.command("sql", "CREATE INDEX ON Doc (grp) NOTUNIQUE");
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"" + (euclid ? "EUCLIDEAN" : "COSINE") + "\"}");
        for (IndexInternal i : ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()) ((LSMVectorIndex) i).buildVectorGraphNow();
        System.out.println("INFO built n " + n + " dim " + dim + " data " + (base != null ? a[4] : "random") + " similarity " + (euclid ? "EUCLIDEAN" : "COSINE"));
        final Map<String, Shape> shapes = new LinkedHashMap<>();
        shapes.put("cypher-search", (d, q, t) -> ids(d, "opencypher", "MATCH (d:Doc) SEARCH d IN (VECTOR INDEX `Doc[embedding]` FOR $q WHERE d.grp < $t LIMIT 10) SCORE AS s RETURN d.id AS id", Map.of("q", toList(q), "t", t)));
        shapes.put("sql-filter", (d, q, t) -> ids(d, "sql", "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, {efSearch: 100, filter: (SELECT @rid FROM Doc WHERE grp < " + t + ")})))", q));
        shapes.put("cypher-post", (d, q, t) -> ids(d, "opencypher", "CALL db.index.vector.queryNodes('Doc[embedding]', 10, $q) YIELD node, score WHERE node.grp < $t RETURN node.id AS id", Map.of("q", toList(q), "t", t)));
        final Random qr = new Random(99); final float[][] Q = new float[nq][]; for (int i = 0; i < nq; i++) Q[i] = qs != null ? qs[i] : unit(qr, dim);
        for (int si = 0; si < T.length; si++) {
          final int t = T[si]; final int[][] truth = new int[nq][];
          for (int qi = 0; qi < nq; qi++) { final float[] q = Q[qi]; final PriorityQueue<double[]> pq = new PriorityQueue<>(Comparator.comparingDouble(x -> x[0]));
            for (int i = 0; i < n; i++) if (bucket[i] < t) { double s = 0; if (euclid) { for (int j = 0; j < dim; j++) { final double dd = q[j] - vec[i][j]; s -= dd * dd; } } else for (int j = 0; j < dim; j++) s += q[j] * vec[i][j]; pq.add(new double[]{s, i}); if (pq.size() > 10) pq.poll(); }
            truth[qi] = pq.stream().mapToInt(x -> (int) x[1]).toArray(); }
          for (Map.Entry<String, Shape> e : shapes.entrySet()) {
            try { e.getValue().run(db, Q[0], t); } catch (Exception ex) { System.out.println("INFO skip " + e.getKey() + " sel " + t / 10.0 + "%: " + ex.getClass().getSimpleName() + ": " + String.valueOf(ex.getMessage()).split("\n")[0]); continue; }
            long rows = 0, under = 0, hit = 0; final List<Double> lat = new ArrayList<>();
            for (int qi = 0; qi < nq; qi++) { final long t0 = System.nanoTime(); final List<Integer> got = e.getValue().run(db, Q[qi], t); lat.add((System.nanoTime() - t0) / 1e6);
              rows += got.size(); if (got.size() < 10) under++; final Set<Integer> want = new HashSet<>(); for (int x : truth[qi]) want.add(x); for (int g : got) if (want.contains(g)) hit++; }
            Collections.sort(lat);
            System.out.printf(Locale.ROOT, "RESULT shape %s sel %.1f%% rows_mean %.2f under10 %d/%d recall10 %.4f p50_ms %.2f%n", e.getKey(), t / 10.0, rows / (double) nq, under, nq, hit / (10.0 * nq), lat.get(lat.size() / 2));
          }
        }
      }
    }
    System.out.println("RESULT java=" + System.getProperty("java.version"));
  }
  static float[][] npy(final java.nio.file.Path p) throws java.io.IOException {   // float32 little-endian C-order 2-D, npy format 1.0
    final byte[] b = java.nio.file.Files.readAllBytes(p); final int hl = (b[8] & 0xff) | ((b[9] & 0xff) << 8); final String h = new String(b, 10, hl, java.nio.charset.StandardCharsets.ISO_8859_1);
    if (!h.contains("<f4") || h.contains("True")) throw new IllegalArgumentException("not a float32 C-order npy: " + h);
    final java.util.regex.Matcher m = java.util.regex.Pattern.compile("\\((\\d+), (\\d+)\\)").matcher(h); if (!m.find()) throw new IllegalArgumentException(h);
    final int rows = Integer.parseInt(m.group(1)), cols = Integer.parseInt(m.group(2));
    final java.nio.FloatBuffer fb = java.nio.ByteBuffer.wrap(b, 10 + hl, rows * cols * 4).order(java.nio.ByteOrder.LITTLE_ENDIAN).asFloatBuffer();
    final float[][] out = new float[rows][cols]; for (int i = 0; i < rows; i++) fb.get(out[i]); return out;
  }
  static List<Float> toList(float[] q) { final List<Float> l = new ArrayList<>(q.length); for (float x : q) l.add(x); return l; }
  static List<Integer> ids(Database db, String lang, String sql, Object... p) {
    final List<Integer> out = new ArrayList<>();
    try (ResultSet rs = p.length == 1 && p[0] instanceof Map ? db.query(lang, sql, (Map<String, Object>) p[0]) : db.query(lang, sql, p)) {
      while (rs.hasNext()) { final Result x = rs.next(); final Object v = x.getProperty("id"); if (v instanceof Number) out.add(((Number) v).intValue()); } }
    return out;
  }
}
