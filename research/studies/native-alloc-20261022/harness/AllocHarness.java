package org.humemai.nativelib;

import com.arcadedb.database.*;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.schema.*;
import com.sun.management.ThreadMXBean;

import java.lang.management.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/** Allocation per row of the glue paths on a JVM: old (String + whole tree) vs new (bytes + streamed rows). args: old|new docs|graph rows */
public class AllocHarness {
  static final ThreadMXBean TM = (ThreadMXBean) ManagementFactory.getThreadMXBean();
  static long mark() { return TM.getCurrentThreadAllocatedBytes(); }

  static byte[] docsChunk(int lo, int hi) {
    StringBuilder sb = new StringBuilder("[");
    for (int k = lo; k < hi; k++) {
      if (k > lo) sb.append(", ");
      sb.append("{\"id\": ").append(k).append(", \"grp\": ").append(k % 1000).append(", \"cat\": \"c").append(k % 20).append("\", \"val\": ")
          .append((k * 37L % 10007) / 7.0).append(", \"txt\": \"row-").append(k).append('-').append("x".repeat(k % 24)).append("\"}");
    }
    return sb.append(']').toString().getBytes(StandardCharsets.UTF_8);
  }

  @SuppressWarnings("unchecked")
  public static void main(String[] a) throws Exception {
    final boolean neu = a[0].equals("new");
    final String what = a[1];
    final int rows = Integer.parseInt(a[2]);
    final int chunk = 10_000;
    Path dir = Files.createTempDirectory("allochar");
    Database db = new DatabaseFactory(dir.resolve("db").toString()).create();
    long parseBytes = 0, total0 = 0, rowsDone = 0;
    List<GarbageCollectorMXBean> gcs = ManagementFactory.getGarbageCollectorMXBeans();
    long t0 = System.nanoTime();
    long m0;
    if (what.equals("docs")) {
      db.command("sql", "CREATE DOCUMENT TYPE D");
      for (String[] p : new String[][] { { "id", "INTEGER" }, { "grp", "INTEGER" }, { "cat", "STRING" }, { "val", "DOUBLE" }, { "txt", "STRING" } })
        db.command("sql", "CREATE PROPERTY D." + p[0] + " " + p[1]);
      db.command("sql", "CREATE INDEX ON D (id) UNIQUE");
      List<byte[]> chunks = new ArrayList<>();
      for (int lo = 0; lo < rows; lo += chunk) chunks.add(docsChunk(lo, Math.min(rows, lo + chunk)));
      // parse only
      m0 = mark();
      for (byte[] c : chunks) {
        if (neu) Json.rows(c, c.length, r -> { });
        else JsonOld.parse(new String(c, StandardCharsets.UTF_8));
      }
      parseBytes = mark() - m0;
      for (GarbageCollectorMXBean g : gcs) { }
      long gc0 = gcs.stream().mapToLong(GarbageCollectorMXBean::getCollectionCount).sum(), gct0 = gcs.stream().mapToLong(GarbageCollectorMXBean::getCollectionTime).sum();
      m0 = mark();
      t0 = System.nanoTime();
      for (byte[] c : chunks) {
        db.begin();
        if (neu) BulkOps.insertRows(db, "D", c, c.length);
        else {
          List<Object> rs = (List<Object>) JsonOld.parse(new String(c, StandardCharsets.UTF_8));
          for (Object r : rs) {
            MutableDocument doc = db.newDocument("D");
            for (Map.Entry<String, Object> e : ((Map<String, Object>) r).entrySet()) doc.set(e.getKey(), e.getValue());
            doc.save();
          }
        }
        db.commit();
      }
      total0 = mark() - m0;
      report(what, neu, rows, parseBytes, total0, gc0, gct0, t0);
    } else {
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.id INTEGER");
      db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
      db.command("sql", "CREATE EDGE TYPE E");
      // vertex chunk texts
      List<byte[]> vch = new ArrayList<>();
      for (int lo = 0; lo < rows; lo += chunk) {
        StringBuilder sb = new StringBuilder("{\"type\": \"V\", \"rows\": [");
        for (int k = lo; k < Math.min(rows, lo + chunk); k++) sb.append(k > lo ? ", " : "").append("{\"id\": ").append(k).append('}');
        vch.add(sb.append("]}").toString().getBytes(StandardCharsets.UTF_8));
      }
      GraphBatch gb = GraphBatch.builder(db).withExpectedEdgeCount(rows * 3).withParallelFlush(true).build();
      long gc0 = gcs.stream().mapToLong(GarbageCollectorMXBean::getCollectionCount).sum(), gct0 = gcs.stream().mapToLong(GarbageCollectorMXBean::getCollectionTime).sum();
      m0 = mark();
      t0 = System.nanoTime();
      List<RID> all = new ArrayList<>();
      for (byte[] c : vch) {
        RID[] rids;
        if (neu) {
          List<Object[]> flats = new ArrayList<>();
          Map<String, Object> m = Json.object(c, c.length, "rows", row -> flats.add(NativeExtras.varargs(row)));
          rids = gb.createVertices((String) m.get("type"), flats.toArray(new Object[0][]));
        } else {
          Map<String, Object> m = (Map<String, Object>) JsonOld.parse(new String(c, StandardCharsets.UTF_8));
          List<Object> rs = (List<Object>) m.get("rows");
          Object[][] matrix = new Object[rs.size()][];
          for (int i = 0; i < matrix.length; i++) matrix[i] = NativeExtras.varargs(rs.get(i));
          rids = gb.createVertices((String) m.get("type"), matrix);
        }
        String reply = NativeExtras.ridList(rids); // reply text, as the entry point builds it
        if (reply.length() < 0) throw new Error();
        all.addAll(Arrays.asList(rids));
      }
      long vb = mark() - m0;
      // edges: 3 per vertex, python-style chunks of 10k
      Random rnd = new Random(1);
      int ne = rows * 3;
      List<byte[]> ech = new ArrayList<>();
      for (int lo = 0; lo < ne; lo += chunk) {
        int hi = Math.min(ne, lo + chunk);
        StringBuilder s1 = new StringBuilder(), d1 = new StringBuilder();
        for (int k = lo; k < hi; k++) {
          if (k > lo) { s1.append(';'); d1.append(';'); }
          s1.append(all.get(rnd.nextInt(all.size()))); d1.append(all.get(rnd.nextInt(all.size())));
        }
        if (neu) ech.add(("{\"src\": \"" + s1 + "\", \"type\": \"E\", \"dst\": \"" + d1 + "\", \"props\": null}").getBytes(StandardCharsets.UTF_8));
        else {
          String sl = "[\"" + s1.toString().replace(";", "\", \"") + "\"]", dl = "[\"" + d1.toString().replace(";", "\", \"") + "\"]";
          ech.add(("{\"src\": " + sl + ", \"type\": \"E\", \"dst\": " + dl + ", \"props\": null}").getBytes(StandardCharsets.UTF_8));
        }
      }
      long m1 = mark();
      for (byte[] c : ech) {
        if (neu) {
          Map<String, Object> m = (Map<String, Object>) Json.parse(c, c.length, 0L, 0);
          NativeExtras.newEdgesJoined(gb, (String) m.get("src"), (String) m.get("type"), (String) m.get("dst"));
        } else {
          Map<String, Object> m = (Map<String, Object>) JsonOld.parse(new String(c, StandardCharsets.UTF_8));
          List<Object> src = (List<Object>) m.get("src"), dst = (List<Object>) m.get("dst");
          for (int i = 0; i < src.size(); i++)
            gb.newEdge(new RID((String) src.get(i)), (String) m.get("type"), new RID((String) dst.get(i)), new Object[0]);
        }
      }
      long eb = mark() - m1;
      gb.close();
      System.out.printf("%s graph: vertices %d, glue+engine alloc %.0f B/vertex; edges %d, alloc (parse+newEdge, text building excluded) %.0f B/edge%n", neu ? "NEW" : "OLD", rows, vb / (double) rows, ne, eb / (double) ne);
      report("graph", neu, rows, 0, vb + eb, gc0, gct0, t0);
    }
    db.close();
  }

  static void report(String what, boolean neu, int rows, long parse, long total, long gc0, long gct0, long t0) {
    long gc = ManagementFactory.getGarbageCollectorMXBeans().stream().mapToLong(GarbageCollectorMXBean::getCollectionCount).sum() - gc0;
    long gct = ManagementFactory.getGarbageCollectorMXBeans().stream().mapToLong(GarbageCollectorMXBean::getCollectionTime).sum() - gct0;
    System.out.printf("%s %s rows=%d parse-only %.0f B/row, whole path %.0f B/row, GCs during path %d (%d ms), %.1f s%n", neu ? "NEW" : "OLD", what, rows,
        parse / (double) rows, total / (double) rows, gc, gct, (System.nanoTime() - t0) / 1e9);
  }
}
