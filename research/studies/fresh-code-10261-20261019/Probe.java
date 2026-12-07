// REMOVE WHEN: the TIMESERIES column-constraint write-path inconsistencies found after #10261 are filed upstream and closed (laptop probe 2026-10-19, report only).
import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.engine.timeseries.LineProtocolParser;
import com.arcadedb.engine.timeseries.TimeSeriesGateway;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.server.ArcadeDBServer;
import java.net.URI;
import java.net.http.*;
import java.util.*;

/** java Probe <dir> [scenarioFilter]. Prints CELL lines: scen|path|case|outcome|readback, and REOPEN diffs. */
public class Probe {
  static final Object ABSENT = new Object() { public String toString() { return "ABSENT"; } };
  static final long BASE = 1_700_000_000_000L;
  static Database db;
  static HttpClient http = HttpClient.newHttpClient();
  static String auth = "Basic " + Base64.getEncoder().encodeToString("root:playwithdata1".getBytes());
  static final int PORT = 2499;
  static final String COLS = "dd DATE, dsec DATETIME_SECOND, dmic DATETIME_MICROS, bt BYTE, sht SHORT, i INTEGER, l LONG, d DOUBLE, f FLOAT, s STRING, b BOOLEAN, dt DATETIME, dtn DATETIME_NANOS";
  static final List<String> allTypes = new ArrayList<>();
  static final Map<String, String> dumpBefore = new LinkedHashMap<>();

  record Scen(String name, String col, String[] alters, String precision, Object... cases) {}

  static Object[] c(Object... a) { return a; }
  static boolean isTag(String c) { return c.equals("t") || c.equals("ti"); }

  static String short_(Throwable t) {
    String m = String.valueOf(t.getMessage()).replace('\n', ' ');
    if (m.length() > 150) m = m.substring(0, 150);
    return t.getClass().getSimpleName() + ": " + m;
  }

  public static void main(String[] a) throws Exception {
    final String dir = a[0];
    final String filter = a.length > 1 ? a[1] : "";
    java.nio.file.Files.createDirectories(java.nio.file.Path.of(dir));
    final ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, dir);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, dir + "/databases");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "playwithdata1");
    cfg.setValue(GlobalConfiguration.SERVER_HTTP_INCOMING_PORT, PORT);
    cfg.setValue(GlobalConfiguration.HA_ENABLED, false);
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    final DatabaseFactory f0 = new DatabaseFactory(dir + "/databases/probe");
    if (f0.exists()) f0.open().drop();
    db = server.getOrCreateDatabase("probe");
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));

    final Object[] intCases = c(10, 11, 9, -5, null, ABSENT, "10", "11", " 10", 10.0, 10.5, 11.0, "abc", true, 1L << 40);
    final List<Scen> scens = new ArrayList<>();
    scens.add(new Scen("imax", "i", new String[] { "ALTER PROPERTY T.i MAX 10" }, null, intCases));
    scens.add(new Scen("imin", "i", new String[] { "ALTER PROPERTY T.i MIN 0" }, null, 0, -1, 1, null, "0", "-1", -0.5, 0.5));
    scens.add(new Scen("lmax", "l", new String[] { "ALTER PROPERTY T.l MAX 9007199254740993" }, null, 9007199254740993L, 9007199254740994L,
        9.007199254740994E15, "9007199254740994", 1, null));
    scens.add(new Scen("dmax", "d", new String[] { "ALTER PROPERTY T.d MAX 1.5" }, null, 1.5, 1.5000001, 1, 2, Double.NaN, Double.POSITIVE_INFINITY,
        "1.5", "2", null, ABSENT, -1e300));
    scens.add(new Scen("fmax", "f", new String[] { "ALTER PROPERTY T.f MAX 0.1" }, null, 0.1, 0.10000001, 0.1f, 0.2, null, "0.1"));
    scens.add(new Scen("slen", "s", new String[] { "ALTER PROPERTY T.s MIN 2", "ALTER PROPERTY T.s MAX 3" }, null, "", "a", "ab", "abc", "abcd",
        null, ABSENT, 5, 123456, true));
    scens.add(new Scen("sre", "s", new String[] { "ALTER PROPERTY T.s REGEXP '[a-z]+'" }, null, "abc", "ABC", "", "abc1", null, ABSENT, 5, true));
    scens.add(new Scen("ire", "i", new String[] { "ALTER PROPERTY T.i REGEXP '[0-9]{1,2}'" }, null, 5, 123, -5, "7", 7.0, null, true));
    scens.add(new Scen("dre", "d", new String[] { "ALTER PROPERTY T.d REGEXP '[0-9]+\\.[0-9]+'" }, null, 1.5, 2.0, 2, 1e10, 1.0E-5, null, "1.5", "2"));
    scens.add(new Scen("fre", "f", new String[] { "ALTER PROPERTY T.f REGEXP '[0-9]+\\.[0-9]+'" }, null, 0.1, 0.1f, 1.0, 2, null));
    scens.add(new Scen("bre", "b", new String[] { "ALTER PROPERTY T.b REGEXP 'true'" }, null, true, false, null, "true", "false", 1));
    scens.add(new Scen("mandi", "i", new String[] { "ALTER PROPERTY T.i MANDATORY true" }, null, 5, null, ABSENT, 0, "5", Double.NaN));
    scens.add(new Scen("mandd", "d", new String[] { "ALTER PROPERTY T.d MANDATORY true" }, null, 5.0, Double.NaN, null, ABSENT, 0));
    scens.add(new Scen("mands", "s", new String[] { "ALTER PROPERTY T.s MANDATORY true" }, null, "x", "", null, ABSENT));
    scens.add(new Scen("mandb", "b", new String[] { "ALTER PROPERTY T.b MANDATORY true" }, null, true, false, null, ABSENT, "true"));
    scens.add(new Scen("nni", "i", new String[] { "ALTER PROPERTY T.i NOTNULL true" }, null, 5, null, ABSENT));
    scens.add(new Scen("mandt", "t", new String[] { "ALTER PROPERTY T.t MANDATORY true" }, null, "x", "", null, ABSENT));
    scens.add(new Scen("tre", "t", new String[] { "ALTER PROPERTY T.t REGEXP '[a-z]+'" }, null, "abc", "ABC", "", "a1", null, ABSENT, 5));
    scens.add(new Scen("tlen", "t", new String[] { "ALTER PROPERTY T.t MAX 3" }, null, "abc", "abcd", "", null));
    scens.add(new Scen("dtmax", "dt", new String[] { "ALTER PROPERTY T.dt MAX '2026-01-01 00:00:00'" }, null, "2025-12-31 23:59:59", "2026-01-01 00:00:00",
        "2026-01-01 00:00:01", "2026-01-01", 1767225600000L, 1767225600001L, 1767225599999L, "1767225600000", "1767225600001", null, ABSENT,
        "garbage", true));
    scens.add(new Scen("dtmin", "dt", new String[] { "ALTER PROPERTY T.dt MIN '2026-01-01 00:00:00'" }, null, "2025-12-31 23:59:59",
        "2026-01-01 00:00:00", 1767225600000L, 1767225599999L, null));
    scens.add(new Scen("dtre", "dt", new String[] { "ALTER PROPERTY T.dt REGEXP '2025.*'" }, null, "2025-06-01 10:00:00", "2026-06-01 10:00:00",
        1748772000000L, 1780308000000L, null));
    scens.add(new Scen("dtnmax", "dtn", new String[] { "ALTER PROPERTY T.dtn MAX '2026-01-01 00:00:00.000000001'" }, null, 1767225600000L,
        1767225600001L, 1000L, "2026-01-01 00:00:00.000000001", "2026-01-01 00:00:00.000000002", null));
    scens.add(new Scen("tsmax", "ts", new String[] { "ALTER PROPERTY T.ts MAX 1767225600000" }, null, 1767225600000L, 1767225600001L,
        1767225599999L));
    scens.add(new Scen("tsmin", "ts", new String[] { "ALTER PROPERTY T.ts MIN 1767225600000" }, null, 1767225600000L, 1767225599999L));
    scens.add(new Scen("tsnmax", "ts", new String[] { "ALTER PROPERTY T.ts MAX 1767225600000" }, "NANOSECOND", 1767225600000L,
        1767225600001L, 1767225599999L));
    scens.add(new Scen("tsmand", "ts", new String[] { "ALTER PROPERTY T.ts MANDATORY true" }, null, 1767225600000L));
    scens.add(new Scen("ro", "i", new String[] { "ALTER PROPERTY T.i READONLY true" }, null, 5, null));
    scens.add(new Scen("bmax", "b", new String[] { "ALTER PROPERTY T.b MAX 1" }, null, true, false));
    scens.add(new Scen("smaxbad", "s", new String[] { "ALTER PROPERTY T.s MAX abc" }, null, "x"));
    scens.add(new Scen("imaxbad", "i", new String[] { "ALTER PROPERTY T.i MAX 1.5" }, null, 1, 2));
    scens.add(new Scen("default", "i", new String[] { "ALTER PROPERTY T.i DEFAULT 7" }, null, 1, null));
    scens.add(new Scen("hidden", "i", new String[] { "ALTER PROPERTY T.i HIDDEN true" }, null, 1));

    scens.add(new Scen("zdatemax", "dd", new String[] { "ALTER PROPERTY T.dd MAX '2026-01-01'" }, null, "2025-12-31", "2026-01-01", "2026-01-02", "2026-01-01 12:00:00", 20454, 20455, 20453L, "20454", null, "garbage"));
    scens.add(new Scen("zdatere", "dd", new String[] { "ALTER PROPERTY T.dd REGEXP '2026-.*'" }, null, "2026-03-04", "2025-03-04", 20454, 19000, null));
    scens.add(new Scen("zsecmax", "dsec", new String[] { "ALTER PROPERTY T.dsec MAX '2026-01-01 00:00:00'" }, null, "2026-01-01 00:00:00", "2026-01-01 00:00:01", 1767225600000L, 1767225601000L, 1767225600500L, 1767225599999L, "2026-01-01 00:00:00.500"));
    scens.add(new Scen("zmicmax", "dmic", new String[] { "ALTER PROPERTY T.dmic MAX '2026-01-01 00:00:00.000001'" }, null, "2026-01-01 00:00:00.000001", "2026-01-01 00:00:00.000002", 1767225600000L, 1767225600001L, 1L));
    scens.add(new Scen("zbytemax", "bt", new String[] { "ALTER PROPERTY T.bt MAX 100" }, null, 100, 101, 127, 128, 200, -128, "100", 100.5));
    scens.add(new Scen("zshortmin", "sht", new String[] { "ALTER PROPERTY T.sht MIN -5" }, null, -5, -6, 32767, 40000, "-6"));
    scens.add(new Scen("ztagint", "ti", new String[] { "ALTER PROPERTY T.ti MAX 10" }, null, 10, 11, "10", "11", "abc", null, ABSENT, 10.5));
    scens.add(new Scen("ztagintre", "ti", new String[] { "ALTER PROPERTY T.ti REGEXP '[0-9]'" }, null, 5, 55, "5", "55", -5));
    scens.add(new Scen("zbooltag", "t", new String[] { "ALTER PROPERTY T.t MIN 1" }, null, "", "a", null));
    final String[] paths = { "sqlset", "sqlvalues", "sqlcontent", "sqlparam", "gateway", "lineproto", "httpsql" };
    for (Scen sc : scens) {
      if (!sc.name().contains(filter)) continue;
      for (String path : paths) try { runScen(sc, path); } catch (Throwable t) { System.out.println("SCENERR " + sc.name() + " " + path + " " + short_(t)); }
      try { runBatch(sc); } catch (Throwable t) { System.out.println("SCENERR batch " + sc.name() + " " + short_(t)); }
    }
    extra();

    // reopen
    server.stop();
    final DatabaseFactory f = new DatabaseFactory(dir + "/databases/probe");
    final Database d2 = f.open();
    int diffs = 0;
    for (String t : allTypes) {
      final String now = dump(d2, t);
      if (!now.equals(dumpBefore.get(t))) { System.out.println("REOPEN-DIFF " + t + "\n  before=" + dumpBefore.get(t) + "\n  after =" + now); diffs++; }
    }
    System.out.println("REOPEN types=" + allTypes.size() + " diffs=" + diffs);
    d2.close();
    System.out.println("DONE");
    System.exit(0);
  }

  static String dump(Database d, String type) {
    final StringBuilder sb = new StringBuilder();
    try (ResultSet rs = d.query("sql", "SELECT FROM " + type + " ORDER BY ts")) {
      while (rs.hasNext()) {
        Result r = rs.next();
        sb.append((Object) r.getProperty("ts")).append('{');
        for (String p : new TreeSet<>(r.getPropertyNames())) if (!p.equals("ts")) {
          Object v = r.getProperty(p);
          sb.append(p).append('=').append(v == null ? "null" : v + ":" + v.getClass().getSimpleName()).append(',');
        }
        sb.append("};");
      }
    } catch (Throwable t) { sb.append("ERR ").append(short_(t)); }
    return sb.toString();
  }

  static String readback(String type, long ts, String col) {
    try (ResultSet rs = db.query("sql", "SELECT FROM " + type)) {
      int n = 0; String v = "";
      while (rs.hasNext()) {
        Result r = rs.next();
        Object tsv = r.getProperty("ts");
        long t = tsv instanceof Number nn ? nn.longValue() : tsv instanceof java.util.Date dd ? dd.getTime() : tsv instanceof java.time.LocalDateTime ldt ? ldt.toInstant(java.time.ZoneOffset.UTC).toEpochMilli() : tsv instanceof java.time.Instant ii ? ii.toEpochMilli() : -2;
        if (t == ts || (tsv != null && String.valueOf(tsv).equals(String.valueOf(ts)))) {
          n++;
          Object x = col.equals("ts") ? tsv : r.getProperty(col);
          v = x == null ? "null" : x + ":" + x.getClass().getSimpleName();
        }
      }
      return n == 0 ? "NOROW" : n > 1 ? "ROWS" + n : v;
    } catch (Throwable t) { return "READERR " + short_(t); }
  }

  static String createType(String name, Scen sc) {
    db.command("sql", "CREATE TIMESERIES TYPE " + name + " TIMESTAMP ts " + (sc.precision() != null ? "PRECISION " + sc.precision() + " " : "")
        + "TAGS (t STRING, ti INTEGER) FIELDS (" + COLS + ") SHARDS 1");
    allTypes.add(name);
    String alterOutcome = "ok";
    for (String al : sc.alters()) {
      try { db.command("sql", al.replace("T.", name + ".")); }
      catch (Throwable t) { alterOutcome = "ALTER-REFUSED " + short_(t); }
    }
    return alterOutcome;
  }

  static void runScen(Scen sc, String path) {
    final String type = sc.name() + "_" + path;
    final String alt = createType(type, sc);
    System.out.println("CELL " + sc.name() + "|" + path + "|<alter>|" + alt + "|");
    if (!alt.equals("ok")) { dumpBefore.put(type, dump(db, type)); }
    long n = 0;
    final boolean tsCol = sc.col().equals("ts");
    for (Object v : sc.cases()) {
      n++;
      final long ts = tsCol ? (Long) v : BASE + n * 1000;
      final Object val = tsCol ? 1 : v;
      String out;
      try { out = write(type, path, sc.col(), ts, val, tsCol); } catch (Throwable t) { out = "REFUSED " + short_(t); }
      final String rb = out.startsWith("NA") ? "" : readback(type, ts, sc.col());
      System.out.println("CELL " + sc.name() + "|" + path + "|" + show(v) + "|" + out + "|" + rb);
    }
    dumpBefore.put(type, dump(db, type));
  }

  static String show(Object v) {
    if (v == null) return "null";
    String s = v instanceof String ? "'" + v + "'" : String.valueOf(v);
    return s + ":" + (v instanceof Number || v instanceof Boolean ? v.getClass().getSimpleName() : "");
  }

  static String write(String type, String path, String col, long ts, Object v, boolean tsCol) throws Exception {
    final boolean has = v != ABSENT;
    switch (path) {
    case "sqlset": {
      final Map<String, Object> p = new HashMap<>(); p.put("ts", ts); p.put("v", v);
      final String stmt = "INSERT INTO " + type + " SET ts = :ts" + (isTag(col) ? "" : ", t = 'h'") + (has && !tsCol ? ", " + col + " = :v" : "");
      db.command("sql", stmt, p);
      return "OK";
    }
    case "sqlparam": { // same as sqlset but inside an explicit transaction
      final Map<String, Object> p = new HashMap<>(); p.put("ts", ts); p.put("v", v);
      String stmt = "INSERT INTO " + type + " SET ts = :ts" + (isTag(col) ? "" : ", t = 'h'") + (has && !tsCol ? ", " + col + " = :v" : "");
      db.begin();
      try { db.command("sql", stmt, p); db.commit(); } catch (Throwable t) { if (db.isTransactionActive()) db.rollback(); throw t; }
      return "OK(tx)";
    }
    case "sqlvalues": {
      if (!has) return "NA(absent in VALUES)";
      final Map<String, Object> p = new HashMap<>(); p.put("ts", ts); p.put("v", v);
      String stmt = tsCol ? "INSERT INTO " + type + " (ts, t) VALUES (:ts, 'h')" : isTag(col) ? "INSERT INTO " + type + " (ts, " + col + ") VALUES (:ts, :v)"
          : "INSERT INTO " + type + " (ts, t, " + col + ") VALUES (:ts, 'h', :v)";
      db.command("sql", stmt, p);
      return "OK";
    }
    case "sqlcontent": {
      final Map<String, Object> m = new LinkedHashMap<>(); m.put("ts", ts); if (!isTag(col)) m.put("t", "h");
      if (has && !tsCol) m.put(col, v);
      final Map<String, Object> p = new HashMap<>(); p.put("c", m);
      db.command("sql", "INSERT INTO " + type + " CONTENT :c", p);
      return "OK";
    }
    case "gateway": {
      final Map<String, String> tags = new HashMap<>(); final Map<String, Object> fields = new HashMap<>();
      if (isTag(col)) { if (has) tags.put(col, (String) (v instanceof String ? v : v == null ? null : String.valueOf(v))); } else tags.put("t", "h");
      if (!isTag(col) && !tsCol && has) fields.put(col, v);
      var rep = TimeSeriesGateway.write((DatabaseInternal) db, List.of(new LineProtocolParser.Sample(type, tags, fields, ts)));
      return rep.written() == 1 && rep.unreadableValues().isEmpty() ? "OK" : "DROPPED written=" + rep.written() + " " + rep.unreadableValues();
    }
    case "lineproto": {
      if (v == null || (v instanceof Double dd && (dd.isNaN() || dd.isInfinite())) || (isTag(col) && (!has || v.toString().isEmpty()))) return "NA(not expressible)";
      final StringBuilder sb = new StringBuilder(type);
      if (isTag(col)) sb.append(",").append(col).append("=").append(v); else sb.append(",t=h");
      sb.append(' ');
      if (!has && !isTag(col) && !tsCol) sb.append("l=1i"); // a line needs one field; use another column
      else if (isTag(col) || tsCol) sb.append("l=1i");
      else sb.append(col).append('=').append(lp(v));
      sb.append(' ').append(ts);
      return http("POST", "/api/v1/ts/probe/write?precision=ms", sb.toString(), "text/plain");
    }
    case "httpsql": {
      if (v instanceof Double dd && (dd.isNaN() || dd.isInfinite())) return "NA(json)";
      final StringBuilder j = new StringBuilder("{\"language\":\"sql\",\"command\":");
      String stmt = "INSERT INTO " + type + " SET ts = :ts" + (isTag(col) ? "" : ", t = 'h'") + (has && !tsCol ? ", " + col + " = :v" : "");
      j.append(js(stmt)).append(",\"params\":{\"ts\":").append(ts);
      if (has && !tsCol) j.append(",\"v\":").append(js(v));
      j.append("}}");
      return http("POST", "/api/v1/command/probe", j.toString(), "application/json");
    }
    }
    return "?";
  }

  static String lp(Object v) {
    if (v instanceof Integer || v instanceof Long) return v + "i";
    if (v instanceof Float || v instanceof Double) return String.valueOf(v);
    if (v instanceof Boolean) return String.valueOf(v);
    return "\"" + String.valueOf(v).replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
  }

  static String js(Object v) {
    if (v == null) return "null";
    if (v instanceof Number || v instanceof Boolean) return String.valueOf(v);
    return "\"" + String.valueOf(v).replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
  }

  static String http(String m, String p, String body, String ct) throws Exception {
    var rq = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + p)).header("Authorization", auth).header("Content-Type", ct)
        .method(m, HttpRequest.BodyPublishers.ofString(body)).build();
    var rs = http.send(rq, HttpResponse.BodyHandlers.ofString());
    String b = rs.body().replace('\n', ' ');
    if (b.length() > 200) b = b.substring(0, 200);
    return (rs.statusCode() / 100 == 2 ? "OK " : "HTTP-REFUSED ") + rs.statusCode() + " " + b;
  }

  /** Batch behaviour: [good, bad, good] in one statement/call; what survives. */
  static void runBatch(Scen sc) {
    if (sc.col().equals("ts") || sc.alters().length == 0) return;
    // pick good/bad: first case is good by construction, bad = first case refused on sqlset (found by probing a scratch type)
    Object good = sc.cases()[0], bad = null;
    final String probeType = sc.name() + "_sqlset";
    long n = 0;
    for (Object v : sc.cases()) {
      n++;
      if (v == ABSENT || v == null && false) continue;
      // find a refused case from the already-written type: absent row in readback while path was refused
      final String rb = readback(probeType, BASE + n * 1000, sc.col());
      if (rb.equals("NOROW")) { bad = v; break; }
    }
    if (bad == null && !(sc.cases()[0] == null)) { System.out.println("BATCH " + sc.name() + " no refused case, skip"); return; }
    final Object g = good == null || good == ABSENT ? sc.cases()[1] : good;
    for (String kind : new String[] { "values", "content", "fromselect", "gateway", "lineproto", "txcatch" }) {
      final String type = sc.name() + "_batch_" + kind;
      createType(type, sc);
      String out;
      try { out = batch(type, kind, sc.col(), g, bad); } catch (Throwable t) { out = "REFUSED " + short_(t); }
      String left = dump(db, type);
      System.out.println("BATCH " + sc.name() + "|" + kind + "|good=" + show(g) + " bad=" + show(bad) + "|" + out + "|left=" + left);
      dumpBefore.put(type, left);
    }
  }

  static String lit(Object v) {
    if (v == null) return "null";
    if (v instanceof String s) return "'" + s.replace("'", "\\'") + "'";
    return String.valueOf(v);
  }

  static String batch(String type, String kind, String col, Object g, Object bad) throws Exception {
    final Object[] vals = { g, bad, g };
    final long[] ts = { BASE + 1000, BASE + 2000, BASE + 3000 };
    final String h = isTag(col) ? "" : "'h', ";
    final String cols = isTag(col) ? "(ts, " + col + ")" : "(ts, t, " + col + ")";
    switch (kind) {
    case "values": {
      StringBuilder sb = new StringBuilder("INSERT INTO " + type + " " + cols + " VALUES ");
      for (int i = 0; i < 3; i++) sb.append(i > 0 ? "," : "").append("(").append(ts[i]).append(", ").append(h).append(lit(vals[i])).append(")");
      db.command("sql", sb.toString());
      return "OK";
    }
    case "content": {
      List<Map<String, Object>> rows = new ArrayList<>();
      for (int i = 0; i < 3; i++) { Map<String, Object> m = new LinkedHashMap<>(); m.put("ts", ts[i]); if (!isTag(col)) m.put("t", "h"); m.put(col, vals[i]); rows.add(m); }
      Map<String, Object> p = new HashMap<>(); p.put("c", rows);
      db.command("sql", "INSERT INTO " + type + " CONTENT :c", p);
      return "OK";
    }
    case "fromselect": {
      StringBuilder sb = new StringBuilder("INSERT INTO " + type + " FROM SELECT FROM (SELECT FROM [");
      // projection rows via LET-free UNIONALL
      sb = new StringBuilder("INSERT INTO " + type + " FROM SELECT expand($c) LET $a = (SELECT " + ts[0] + " AS ts, 'h' AS t, " + lit(vals[0]) + " AS " + col
          + "), $b = (SELECT " + ts[1] + " AS ts, 'h' AS t, " + lit(vals[1]) + " AS " + col + "), $d = (SELECT " + ts[2] + " AS ts, 'h' AS t, " + lit(vals[2])
          + " AS " + col + "), $c = unionall($a, $b, $d)");
      if (isTag(col)) sb = new StringBuilder(sb.toString().replace("'h' AS t, ", "").replace(" AS t", " AS t"));
      db.command("sql", sb.toString());
      return "OK";
    }
    case "gateway": {
      List<LineProtocolParser.Sample> ss = new ArrayList<>();
      for (int i = 0; i < 3; i++) {
        Map<String, String> tags = new HashMap<>(); Map<String, Object> f = new HashMap<>();
        if (isTag(col)) tags.put(col, vals[i] == null ? null : String.valueOf(vals[i])); else { tags.put("t", "h"); f.put(col, vals[i]); }
        ss.add(new LineProtocolParser.Sample(type, tags, f, ts[i]));
      }
      var rep = TimeSeriesGateway.write((DatabaseInternal) db, ss);
      return "written=" + rep.written() + " dropped=" + rep.dropped() + " " + rep.unreadableValues();
    }
    case "lineproto": {
      StringBuilder sb = new StringBuilder();
      for (int i = 0; i < 3; i++) {
        if (vals[i] == null) { sb.append(type).append(",t=h l=1i ").append(ts[i]).append('\n'); continue; }
        sb.append(type).append(isTag(col) ? ",t=" + vals[i] + " l=1i " : ",t=h " + col + "=" + lp(vals[i]) + " ").append(ts[i]).append('\n');
      }
      return http("POST", "/api/v1/ts/probe/write?precision=ms", sb.toString(), "text/plain");
    }
    case "txcatch": {
      db.begin();
      String err = "none";
      for (int i = 0; i < 3; i++) {
        try { db.command("sql", "INSERT INTO " + type + " " + cols + " VALUES (" + ts[i] + ", " + h + lit(vals[i]) + ")"); }
        catch (Throwable t) { err = short_(t); }
      }
      db.commit();
      return "tx committed; caught=" + err;
    }
    }
    return "?";
  }

  static void extra() throws Exception {
    // UPDATE on a TIMESERIES type; ALTER over stored violating data; ALTER constraint then drop it; schema round trip of constraints
    createType0("x_upd", "");
    db.command("sql", "INSERT INTO x_upd SET ts = 1000, t = 'h', i = 5");
    String r;
    try { db.command("sql", "UPDATE x_upd SET i = 50 WHERE ts = 1000"); r = "OK"; } catch (Throwable t) { r = "REFUSED " + short_(t); }
    System.out.println("EXTRA update|" + r + "|" + dump(db, "x_upd"));
    for (String al : new String[] { "ALTER PROPERTY x_upd.i MAX 3", "ALTER PROPERTY x_upd.i MIN 6", "ALTER PROPERTY x_upd.i REGEXP '[0-4]'", "ALTER PROPERTY x_upd.i MANDATORY true",
        "ALTER PROPERTY x_upd.s MANDATORY true", "ALTER PROPERTY x_upd.i MAX 100", "ALTER PROPERTY x_upd.d NOTNULL true", "ALTER PROPERTY x_upd.i MAX null",
        "ALTER PROPERTY x_upd.ts MAX 500", "ALTER PROPERTY x_upd.t REGEXP '[0-9]+'", "ALTER PROPERTY x_upd.dt MAX '2000-01-01'" }) {
      try { db.command("sql", al); r = "OK"; } catch (Throwable t) { r = "REFUSED " + short_(t); }
      System.out.println("EXTRA alter-over-data|" + al + "|" + r);
    }
    // line-protocol-only: field omitted (absent) vs mandatory; unknown column
  }

  static void createType0(String name, String precision) {
    db.command("sql", "CREATE TIMESERIES TYPE " + name + " TIMESTAMP ts TAGS (t STRING) FIELDS (" + COLS + ") SHARDS 1");
    allTypes.add(name);
  }
}
