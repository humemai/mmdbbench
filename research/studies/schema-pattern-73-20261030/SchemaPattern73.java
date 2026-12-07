// OPEN-ITEMS #73 step 1 (2026-10-30): does an own-type embedding (Emb, linked to Entity) keep INT8's page-cache saving through SQL? See README.md.
//   build DIR N DIM QUANT SCHEMA    SCHEMA = inline (Doc: id,title,score,embedding) | split (Entity: id,title,score,emb; Emb: eid,entity,embedding); LSM_VECTOR COSINE, QUANT = NONE | INT8
//   query DIR SCHEMA MODE NQ DIM IDSFILE   one fresh JVM per step; prints RESULT lines (page cache, heap after GC, RSS, before/after NQ queries), then writes the sorted top-10 entity ids of the first 200 queries
// Exit 3 on a wrong row. Untimed (us_per_query is information only).
import com.arcadedb.database.*;
import com.arcadedb.engine.PageManager;
import com.arcadedb.index.Index;
import com.arcadedb.index.IndexCursor;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Type;
import com.arcadedb.utility.Pair;
import java.nio.file.*;
import java.util.*;

public class SchemaPattern73 {
  static final int K = 10, EF = 100, NDIGEST = 200;

  static float[] unit(Random r, int dim) { float[] v = new float[dim]; double s = 0; for (int i = 0; i < dim; i++) { v[i] = (float) r.nextGaussian(); s += v[i] * v[i]; }
    float n = (float) Math.sqrt(s); for (int i = 0; i < dim; i++) v[i] /= n; return v; }
  static long rssKB() throws Exception { for (String l : Files.readAllLines(Path.of("/proc/self/status"))) if (l.startsWith("VmRSS:")) return Long.parseLong(l.replaceAll("\\D", "")); return -1; }
  static long heapAfterGC() { for (int i = 0; i < 3; i++) { System.gc(); try { Thread.sleep(200); } catch (InterruptedException e) { } } Runtime r = Runtime.getRuntime(); return r.totalMemory() - r.freeMemory(); }
  static void mem(String tag) throws Exception {
    System.out.printf(Locale.ROOT, "RESULT %s page_cache_MiB %.1f heap_gc_MiB %.1f rss_MiB %.1f%n", tag, PageManager.INSTANCE.getReadCacheRAM() / 1048576.0, heapAfterGC() / 1048576.0, rssKB() / 1024.0);
  }
  static void bad(String m) { System.out.println("RESULT WRONG-ROW " + m); System.exit(3); }

  // ---- build ----
  static void build(String dir, int n, int dim, String quant, String schema) throws Exception {
    final String meta = "{\"dimensions\": " + dim + ", \"similarity\": \"COSINE\"" + (quant.equals("NONE") ? "" : ", \"quantization\": \"" + quant + "\"") + "}";
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        final Random r = new Random(7);
        final String vt;
        if (schema.equals("inline")) {
          vt = "Doc";
          db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.title STRING");
          db.command("sql", "CREATE PROPERTY Doc.score DOUBLE"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
          for (int b = 0; b < n; b += 5000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 5000); i++)
            db.newDocument("Doc").set("id", i).set("title", "entity-" + i).set("score", i * 0.5).set("embedding", unit(r, dim)).save(); }); }
        } else {
          vt = "Emb";
          db.command("sql", "CREATE DOCUMENT TYPE Entity BUCKETS 1"); db.command("sql", "CREATE DOCUMENT TYPE Emb BUCKETS 1");
          db.command("sql", "CREATE PROPERTY Entity.id INTEGER"); db.command("sql", "CREATE PROPERTY Entity.title STRING"); db.command("sql", "CREATE PROPERTY Entity.score DOUBLE");
          db.getSchema().getType("Entity").createProperty("emb", Type.LINK, "Emb");
          db.command("sql", "CREATE PROPERTY Emb.eid INTEGER"); db.getSchema().getType("Emb").createProperty("entity", Type.LINK, "Entity");
          db.command("sql", "CREATE PROPERTY Emb.embedding ARRAY_OF_FLOATS");
          for (int b = 0; b < n; b += 5000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 5000); i++) {
            final MutableDocument e = db.newDocument("Entity").set("id", i).set("title", "entity-" + i).set("score", i * 0.5); e.save();
            final MutableDocument m = db.newDocument("Emb").set("eid", i).set("entity", e.getIdentity()).set("embedding", unit(r, dim)); m.save();
            e.set("emb", m.getIdentity()); e.save(); } }); }
          db.command("sql", "CREATE INDEX ON Entity (emb) UNIQUE");
        }
        db.command("sql", "CREATE INDEX ON " + vt + " (embedding) LSM_VECTOR METADATA " + meta);
        for (IndexInternal i : ((TypeIndex) db.getSchema().getIndexByName(vt + "[embedding]")).getIndexesOnBuckets()) ((LSMVectorIndex) i).buildVectorGraphNow();
        System.out.println("RESULT build n " + n + " dim " + dim + " quant " + quant + " schema " + schema + " index " + db.getSchema().getIndexByName(vt + "[embedding]").getClass().getSimpleName());
      }
    }
  }

  // ---- query ----
  static Database db; static LSMVectorIndex idx; static Index entityByEmb; static String schema, mode;
  static String vt() { return schema.equals("inline") ? "Doc" : "Emb"; }
  static String VN() { return "(SELECT expand(vectorNeighbors('" + vt() + "[embedding]', ?, " + K + ", { efSearch: " + EF + " })))"; }

  static Document load(RID rid) { return db.lookupByRID(rid, true).asDocument(); }
  static RID rid(Object o) { return o instanceof RID ? (RID) o : ((Identifiable) o).getIdentity(); }
  static void check(int id, String title, double score) {
    if (title == null || !title.equals("entity-" + id) || score != id * 0.5) bad("entity " + id + " title " + title + " score " + score);
  }
  static int row(Document d, List<Integer> ids) { int id = d.getInteger("id"); check(id, d.getString("title"), d.getDouble("score")); if (ids != null) ids.add(id); return 1; }

  static List<RID> neighbors(float[] v) { List<RID> o = new ArrayList<>(K); for (Pair<RID, Float> p : idx.findNeighborsFromVector(v, K, EF)) o.add(p.getFirst()); return o; }
  static List<RID> sqlRids(float[] v) { List<RID> o = new ArrayList<>(K);
    try (ResultSet rs = db.query("sql", "SELECT @rid AS r FROM " + VN(), v)) { while (rs.hasNext()) o.add(rid(rs.next().getProperty("r"))); } return o; }
  // resolve entity ids of result RIDs after the measurement (RID-only modes)
  static void resolve(List<RID> rids, List<Integer> ids) {
    for (RID r : rids) { Document d = load(r); if (schema.equals("inline")) ids.add(d.getInteger("id")); else row(load(rid(d.get("entity"))), ids); }
  }

  /** one query; returns the number of rows; ids != null: also collect the entity ids */
  static int exec(float[] v, List<Integer> ids) throws Exception {
    int n = 0;
    switch (mode) {
      case "api-search": { List<RID> r = neighbors(v); n = r.size(); if (ids != null) resolve(r, ids); break; }
      case "sql-rid": { List<RID> r = sqlRids(v); n = r.size(); if (ids != null) resolve(r, ids); break; }
      case "api-fetch": for (RID r : neighbors(v)) n += row(load(r), ids); break;
      case "api-fwd": for (RID r : neighbors(v)) n += row(load(rid(load(r).get("entity"))), ids); break;
      case "api-rev": for (RID r : neighbors(v)) { try (IndexCursor c = entityByEmb.get(new Object[] { r })) { if (!c.hasNext()) bad("no entity for " + r); n += row(load(c.next().getIdentity()), ids); } } break;
      case "sql-id": try (ResultSet rs = db.query("sql", "SELECT id FROM " + VN(), v)) { while (rs.hasNext()) { int id = ((Number) rs.next().getProperty("id")).intValue(); n++; if (ids != null) ids.add(id); } } break;
      case "sql-fields": case "sql-fwd": {
        final String q = mode.equals("sql-fields") ? "SELECT id, title, score FROM " : "SELECT entity.id AS id, entity.title AS title, entity.score AS score FROM ";
        try (ResultSet rs = db.query("sql", q + VN(), v)) { while (rs.hasNext()) { Result x = rs.next(); int id = ((Number) x.getProperty("id")).intValue();
          check(id, x.getProperty("title"), ((Number) x.getProperty("score")).doubleValue()); n++; if (ids != null) ids.add(id); } }
        break; }
      case "sql-rev": {
        List<RID> embs = sqlRids(v); Map<RID, int[]> got = new HashMap<>();
        try (ResultSet rs = db.query("sql", "SELECT id, title, score, emb FROM Entity WHERE emb IN ?", (Object) embs)) { while (rs.hasNext()) { Result x = rs.next(); int id = ((Number) x.getProperty("id")).intValue();
          check(id, x.getProperty("title"), ((Number) x.getProperty("score")).doubleValue()); got.put(rid(x.getProperty("emb")), new int[] { id }); } }
        for (RID e : embs) { int[] g = got.get(e); if (g == null) bad("no entity for " + e); n++; if (ids != null) ids.add(g[0]); }
        break; }
      default: throw new IllegalArgumentException(mode);
    }
    return n;
  }

  static void query(String dir, String nqS, String dimS, String idsFile) throws Exception {
    final int nq = Integer.parseInt(nqS), dim = Integer.parseInt(dimS);
    try (DatabaseFactory f = new DatabaseFactory(dir); Database d = f.open()) {
      db = d;
      final IndexInternal[] parts = ((TypeIndex) db.getSchema().getIndexByName(vt() + "[embedding]")).getIndexesOnBuckets();
      idx = (LSMVectorIndex) parts[0];
      if (!schema.equals("inline")) entityByEmb = db.getSchema().getIndexByName("Entity[emb]");
      final Random q = new Random(99);
      // warm-up as in Mem73: the first search loads the graph; measured after it
      idx.findNeighborsFromVector(unit(q, dim), K, EF);
      if (mode.equals("sql-rev")) { try (ResultSet rs = db.query("sql", "EXPLAIN SELECT id, title, score, emb FROM Entity WHERE emb IN [#1:0]")) { System.out.println("PLAN " + (rs.hasNext() ? rs.next().getProperty("executionPlanAsString") : "?")); } catch (Exception ex) { System.out.println("PLAN unavailable: " + ex); } }
      mem("before " + schema + " " + mode);
      long rows = 0; final long t0 = System.nanoTime();
      for (int i = 0; i < nq; i++) { final int n = exec(unit(q, dim), null); if (n != K) bad("query " + i + " returned " + n + " rows"); rows += n; }
      final long t1 = System.nanoTime();
      mem("after " + schema + " " + mode);
      System.out.printf(Locale.ROOT, "RESULT rows %d parts %d java %s us_per_query %.0f (information only)%n", rows, parts.length, System.getProperty("java.version"), (t1 - t0) / 1e3 / nq);
      // digest pass, after the measurement: the first NDIGEST queries again, sorted top-10 entity ids per query
      final Random q2 = new Random(99); unit(q2, dim); // skip the warm-up vector so the sequence matches the loop above
      final StringBuilder sb = new StringBuilder();
      for (int i = 0; i < Math.min(NDIGEST, nq); i++) { final List<Integer> ids = new ArrayList<>(); exec(unit(q2, dim), ids); Collections.sort(ids); sb.append(ids.toString().replaceAll("[\\[\\] ]", "").replace(',', ' ')).append('\n'); }
      Files.writeString(Path.of(idsFile), sb.toString());
      System.out.println("RESULT digest queries " + Math.min(NDIGEST, nq) + " file " + idsFile);
    }
  }

  public static void main(String[] a) throws Exception {
    if (a[0].equals("build")) { build(a[1], Integer.parseInt(a[2]), Integer.parseInt(a[3]), a[4], a[5]); return; }
    schema = a[2]; mode = a[3];
    query(a[1], a[4], a[5], a[6]);
  }
}
