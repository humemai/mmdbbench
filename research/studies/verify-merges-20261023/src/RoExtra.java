// verify-10572: extra #10507 cases that are not in the issue's RoStale.java. Modes: create DIR | roopen DIR | rwopen DIR | cases BASE.
// "cases" runs, in one JVM, the whole-directory READ_ONLY open/close checks of the PR's own test (plain database, vector index with deferred graph, vector index with an emptied graph, vector index as the writer left it)
// and the READ_WRITE controls (open+close without a write, open+add+close), listing files ADDED / REMOVED / CHANGED (size, mtime, content hash) with every mtime moved one hour back first.
import com.arcadedb.database.*;
import com.arcadedb.engine.ComponentFile;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import java.io.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.stream.*;

public class RoExtra {
  static void res(String s) { System.out.println("RESULT " + s); }
  static String md5(Path f) throws Exception { return String.format("%032x", new java.math.BigInteger(1, MessageDigest.getInstance("MD5").digest(Files.readAllBytes(f)))).substring(0, 8); }
  static Map<String, String> snap(Path d) throws Exception {
    Map<String, String> m = new TreeMap<>();
    try (Stream<Path> s = Files.walk(d)) { for (Path f : s.filter(Files::isRegularFile).toList()) m.put(d.relativize(f).toString(), Files.size(f) + "/" + Files.getLastModifiedTime(f).toMillis() + "/" + md5(f)); }
    return m;
  }
  static void past(Path d) throws Exception { try (Stream<Path> s = Files.walk(d)) { for (Path f : s.filter(Files::isRegularFile).toList()) Files.setLastModifiedTime(f, java.nio.file.attribute.FileTime.fromMillis(System.currentTimeMillis() - 3_600_000L)); } }
  static String diff(Map<String, String> b, Map<String, String> a) {
    Set<String> all = new TreeSet<>(b.keySet()); all.addAll(a.keySet());
    List<String> out = new ArrayList<>();
    for (String k : all) {
      if (!b.containsKey(k)) out.add(k + " ADDED");
      else if (!a.containsKey(k)) out.add(k + " REMOVED");
      else if (!b.get(k).equals(a.get(k))) { String[] x = b.get(k).split("/"), y = a.get(k).split("/"); out.add(k + " CHANGED(size " + x[0] + "->" + y[0] + ", mtime " + (x[1].equals(y[1]) ? "same" : "moved") + ", content " + (x[2].equals(y[2]) ? "same" : "changed") + ")"); }
    }
    return out.isEmpty() ? "none" : String.join("; ", out);
  }
  static String lastTx(Path d) { try (DataInputStream i = new DataInputStream(Files.newInputStream(d.resolve("last-tx-id.bin")))) { return "" + i.readLong(); } catch (Exception e) { return "-"; } }
  static String stats(Path d) { try { return Files.readString(d.resolve("statistics.json")).replaceAll("\\s+", ""); } catch (Exception e) { return "-"; } }
  static long count(Database db, String t) { return db.countType(t, true); }
  static void createPlain(String dir) {
    try (DatabaseFactory f = new DatabaseFactory(dir)) { Database db = f.create(); try { db.transaction(() -> {
      db.getSchema().createDocumentType("Doc").createProperty("id", Type.INTEGER); db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "Doc", "id");
      for (int i = 0; i < 100; i++) db.newDocument("Doc").set("id", i).save(); }); } finally { db.close(); } }
  }
  static void createVec(String dir, int n) {
    try (DatabaseFactory f = new DatabaseFactory(dir)) { Database db = f.create(); try {
      db.transaction(() -> { db.getSchema().createDocumentType("Doc").createProperty("vector", Type.ARRAY_OF_FLOATS); db.command("sql", "CREATE INDEX ON Doc (vector) LSM_VECTOR METADATA { \"dimensions\": 8, \"similarity\": \"COSINE\" }"); });
      db.transaction(() -> { Random r = new Random(10507); for (int i = 0; i < n; i++) { float[] v = new float[8]; for (int d = 0; d < 8; d++) v[d] = r.nextFloat(); db.newDocument("Doc").set("vector", v).save(); } });
    } finally { db.close(); } }
  }
  static void roLife(String name, String dir, long expected) throws Exception {
    Path p = Path.of(dir); past(p); Map<String, String> b = snap(p); String lt = lastTx(p);
    String err = "-"; long c = -1;
    try (DatabaseFactory f = new DatabaseFactory(dir)) { Database db = f.open(ComponentFile.MODE.READ_ONLY); try { c = count(db, "Doc"); } finally { db.close(); } } catch (Throwable e) { err = e.getClass().getSimpleName() + ": " + e.getMessage(); }
    res("case " + name + " | READ_ONLY open+count+close | count " + c + " (expected " + expected + ") | exception " + err + " | files changed by the life of the handle: " + diff(b, snap(p)) + " | last-tx-id.bin " + lt + " -> " + lastTx(p));
  }
  static void rwLife(String name, String dir, int add) throws Exception {
    Path p = Path.of(dir); past(p); Map<String, String> b = snap(p); String lt = lastTx(p), st = stats(p); long c0, c1;
    try (DatabaseFactory f = new DatabaseFactory(dir)) { Database db = f.open(); try { c0 = count(db, "Doc"); if (add > 0) db.transaction(() -> { for (int i = 0; i < add; i++) db.newDocument("Doc").set("id", 1000 + i).save(); }); } finally { db.close(); } }
    Map<String, String> a = snap(p); String lt2 = lastTx(p), st2 = stats(p);
    try (DatabaseFactory f = new DatabaseFactory(dir)) { Database db = f.open(); try { c1 = count(db, "Doc"); } finally { db.close(); } }
    res("case " + name + " | READ_WRITE open" + (add > 0 ? "+add " + add : "") + "+close | files changed: " + diff(b, a) + " | last-tx-id.bin " + lt + " -> " + lt2 + " | statistics.json content changed " + !st.equals(st2) + " | count before " + c0 + ", after reopen " + c1);
  }
  public static void main(String[] a) throws Exception {
    String mode = a[0], dir = a[1];
    res("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    if (mode.equals("create")) { createPlain(dir); res("created " + dir); return; }
    if (mode.equals("roopen") || mode.equals("rwopen")) {
      String err = "-"; long c = -1;
      try (DatabaseFactory f = new DatabaseFactory(dir)) { Database db = mode.equals("roopen") ? f.open(ComponentFile.MODE.READ_ONLY) : f.open(); try { c = count(db, "Doc"); } finally { db.close(); } } catch (Throwable e) { err = e.getClass().getSimpleName() + ": " + e.getMessage(); }
      res(mode + " on a read-only mount | count " + c + " | exception " + err); return;
    }
    String base = dir;
    createPlain(base + "-plain"); roLife("plain", base + "-plain", 100);
    createVec(base + "-vec1000", 1000); roLife("vector index, 1000 vectors (graph build deferred by the writer's close)", base + "-vec1000", 1000);
    createVec(base + "-vec50e", 50);
    try (Stream<Path> s = Files.list(Path.of(base + "-vec50e"))) { for (Path f : s.toList()) { String n = f.getFileName().toString(); if (n.endsWith(".vecgraph")) try (FileChannel ch = FileChannel.open(f, StandardOpenOption.WRITE)) { ch.truncate(0); } else if (n.endsWith(".vecgraphfp")) Files.delete(f); } }
    roLife("vector index, 50 vectors, graph file emptied and manifest removed", base + "-vec50e", 50);
    createVec(base + "-vec50", 50); roLife("vector index, 50 vectors, as the writer left it", base + "-vec50", 50);
    createPlain(base + "-rw"); rwLife("control READ_WRITE, no write", base + "-rw", 0); rwLife("control READ_WRITE, 10 inserts", base + "-rw", 10);
  }
}
