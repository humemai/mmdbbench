// REMOVE WHEN: the candidates in out/summary.txt are filed or dropped.
// Ts DBDIR DATA.TSV QUERIES.JSONL OUT.JSONL [REL,REL,...]   loads M (TIMESERIES 3 shards), M1 (1 shard), D (document + indexes) with the same rows,
// with the #reopen / #compact events of DATA.TSV, then runs every query on every relation at P1 (as loaded), P2 (after close+reopen),
// P3 (after COMPACT TIMESERIES TYPE), P4 (after a second reopen).
import com.arcadedb.database.*;
import com.arcadedb.engine.timeseries.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import java.io.*;
import java.nio.file.*;
import java.time.*;
import java.util.*;

public class Ts {
  static DatabaseFactory f; static Database db; static String dir; static PrintWriter out; static String[] rels;
  static void reopen() { db.close(); f = new DatabaseFactory(dir); db = f.open(); }
  static void compact() {
    for (String t : new String[] { "M", "M1" })
      try (ResultSet rs = db.command("sql", "COMPACT TIMESERIES TYPE " + t)) { while (rs.hasNext()) rs.next(); }
      catch (Exception e) { System.out.println("COMPACT " + t + " failed: " + e); }
  }
  static String esc(String s) { StringBuilder b = new StringBuilder("\""); for (char c : s.toCharArray()) { if (c == '"' || c == '\\') b.append('\\').append(c); else if (c < 32) b.append(String.format("\\u%04x", (int) c)); else b.append(c); } return b.append('"').toString(); }
  static String js(Object o) {
    if (o == null) return "null";
    if (o instanceof Double d) return d.isNaN() ? "\"NaN\"" : d.isInfinite() ? (d > 0 ? "\"Inf\"" : "\"-Inf\"") : d.toString();
    if (o instanceof Float d) return js((double) d);
    if (o instanceof Number n) return n.toString();
    if (o instanceof Boolean b) return b.toString();
    if (o instanceof Date d) return Long.toString(d.getTime());
    if (o instanceof LocalDateTime d) return Long.toString(d.toInstant(ZoneOffset.UTC).toEpochMilli());
    if (o instanceof Instant d) return Long.toString(d.toEpochMilli());
    if (o instanceof ZonedDateTime d) return Long.toString(d.toInstant().toEpochMilli());
    if (o instanceof OffsetDateTime d) return Long.toString(d.toInstant().toEpochMilli());
    if (o instanceof Collection<?> c) { StringBuilder b = new StringBuilder("["); boolean first = true; for (Object x : c) { if (!first) b.append(','); first = false; b.append(js(x)); } return b.append(']').toString(); }
    if (o instanceof String s) return esc(s);
    return esc(o.getClass().getSimpleName() + ":" + o);
  }
  static void load(List<String[]> rows) throws Exception {
    int n = rows.size();
    long[] ts = new long[n]; Object[] host = new Object[n], reg = new Object[n], v = new Object[n], w = new Object[n], nn = new Object[n];
    for (int i = 0; i < n; i++) { String[] r = rows.get(i); ts[i] = Long.parseLong(r[1]); host[i] = r[2]; reg[i] = r[3].isEmpty() ? null : r[3];
      v[i] = r[4].isEmpty() ? null : Double.valueOf(r[4]); w[i] = r[5].isEmpty() ? null : Double.valueOf(r[5]); nn[i] = r[6].isEmpty() ? null : Long.valueOf(r[6]); }
    for (String t : new String[] { "M", "M1" }) {
      TimeSeriesEngine e = ((LocalTimeSeriesType) db.getSchema().getType(t)).getEngine();
      e.appendSamples(ts, host, reg, v, w, nn);
    }
    db.transaction(() -> {
      for (int i = 0; i < n; i++) {
        MutableDocument d = db.newDocument("D"); d.set("ts", new Date(ts[i])); d.set("host", host[i]); d.set("region", reg[i]);
        d.set("v", v[i] instanceof Double x && x.isNaN() ? null : v[i]); d.set("w", w[i] instanceof Double x && x.isNaN() ? null : w[i]); d.set("n", nn[i]); d.save();
      }
    });
  }
  static void phase(String ph, List<String> queries) {
    long t0 = System.currentTimeMillis();
    for (String line : queries) {
      String id = field(line, "id"); String sql0 = unq(line, "sql"); int ncol = Integer.parseInt(num(line, "ncol")); List<Object> ps = params(line);
      for (String rel : rels) {
        String sql = sql0.replace("{T}", rel); StringBuilder sb = new StringBuilder();
        sb.append("{\"id\":").append(esc(id)).append(",\"rel\":\"").append(rel).append("\",\"ph\":\"").append(ph).append("\",");
        try (ResultSet rs = db.query("sql", sql, ps.toArray())) {
          sb.append("\"st\":\"ok\",\"rows\":[");
          boolean fr = true; int cnt = 0;
          while (rs.hasNext()) { Result r = rs.next(); if (!fr) sb.append(','); fr = false; cnt++;
            sb.append('['); for (int c = 0; c < ncol; c++) { if (c > 0) sb.append(','); sb.append(js(r.getProperty("c" + c))); } sb.append(']'); }
          sb.append("]}");
        } catch (Throwable e) { String m = String.valueOf(e.getMessage()); sb.setLength(0); sb.append("{\"id\":").append(esc(id)).append(",\"rel\":\"").append(rel).append("\",\"ph\":\"").append(ph).append("\",\"st\":\"err\",\"err\":").append(esc(e.getClass().getSimpleName() + ": " + m.substring(0, Math.min(300, m.length())).replace('\n', ' '))).append("}"); }
        out.println(sb);
      }
    }
    out.flush(); System.out.println(ph + " done in " + (System.currentTimeMillis() - t0) + " ms");
  }
  // tiny JSONL field readers (the generator writes one flat object per line; strings/params parsed with the engine's JSON class)
  static com.arcadedb.serializer.json.JSONObject J(String line) { return new com.arcadedb.serializer.json.JSONObject(line); }
  static String field(String l, String k) { return J(l).getString(k); }
  static String unq(String l, String k) { return J(l).getString(k); }
  static String num(String l, String k) { return String.valueOf(J(l).get(k)); }
  static List<Object> params(String l) { List<Object> r = new ArrayList<>(); var a = J(l).getJSONArray("p"); for (int i = 0; i < a.length(); i++) { var e = a.getJSONArray(i); r.add(new Date(Long.parseLong(String.valueOf(e.get(1))))); } return r; }
  static void count(String ph) {
    for (String t : new String[] { "M", "M1", "D" }) try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM " + t)) { System.out.println(ph + " count " + t + " = " + rs.next().getProperty("c")); }
  }
  public static void main(String[] a) throws Exception {
    dir = a[0]; rels = a.length > 4 ? a[4].split(",") : new String[] { "M", "M1", "D" };
    List<String> queries = Files.readAllLines(Path.of(a[2]));
    new DatabaseFactory(dir).exists(); if (Files.exists(Path.of(dir))) try (var s = Files.walk(Path.of(dir))) { s.sorted(Comparator.reverseOrder()).forEach(p -> p.toFile().delete()); }
    f = new DatabaseFactory(dir); db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE M TIMESTAMP ts TAGS (host STRING, region STRING) FIELDS (v DOUBLE, w DOUBLE, n LONG) SHARDS 3").close();
    db.command("sql", "CREATE TIMESERIES TYPE M1 TIMESTAMP ts TAGS (host STRING, region STRING) FIELDS (v DOUBLE, w DOUBLE, n LONG) SHARDS 1").close();
    db.command("sql", "CREATE DOCUMENT TYPE D").close();
    for (String p : new String[] { "ts DATETIME", "host STRING", "region STRING", "v DOUBLE", "w DOUBLE", "n LONG" }) db.command("sql", "CREATE PROPERTY D." + p).close();
    db.command("sql", "CREATE INDEX ON D (ts) NOTUNIQUE").close(); db.command("sql", "CREATE INDEX ON D (host, ts) NOTUNIQUE").close();
    List<String[]> batch = new ArrayList<>();
    for (String line : Files.readAllLines(Path.of(a[1]))) {
      if (line.startsWith("#")) { if (!batch.isEmpty()) { load(batch); batch.clear(); } if (line.equals("#reopen")) reopen(); else compact(); continue; }
      String[] r = line.split("\t", -1); if (!batch.isEmpty() && !batch.get(0)[0].equals(r[0])) { load(batch); batch.clear(); } batch.add(r);
    }
    if (!batch.isEmpty()) load(batch);
    out = new PrintWriter(new BufferedWriter(new FileWriter(a[3])));
    count("P1"); phase("P1", queries);
    reopen(); count("P2"); phase("P2", queries);
    compact(); count("P3"); phase("P3", queries);
    reopen(); count("P4"); phase("P4", queries);
    out.close(); db.close(); System.out.println("finished");
  }
}
