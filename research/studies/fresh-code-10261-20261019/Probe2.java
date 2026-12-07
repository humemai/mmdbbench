// REMOVE WHEN: the TIMESERIES column-constraint inconsistencies found after #10261 are filed upstream and closed (laptop probe 2026-10-19, report only).
import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.server.ArcadeDBServer;
import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.*;

/** java Probe2 <dir>. Prometheus remote write, order of ALTER vs write, ALTER boundaries, UPDATE/DELETE, HTTP status, export/import, reopen. */
public class Probe2 {
  static Database db;
  static HttpClient http = HttpClient.newHttpClient();
  static String auth = "Basic " + Base64.getEncoder().encodeToString("root:playwithdata1".getBytes());
  static final int PORT = 2498;
  static final String COLS = "i INTEGER, l LONG, d DOUBLE, f FLOAT, s STRING, b BOOLEAN, dt DATETIME, dtn DATETIME_NANOS";

  static String sh(Throwable t) {
    String m = String.valueOf(t.getMessage()).replace('\n', ' ');
    return t.getClass().getSimpleName() + ": " + (m.length() > 170 ? m.substring(0, 170) : m);
  }

  static String cmd(String sql, Object... kv) {
    try {
      Map<String, Object> p = new HashMap<>();
      for (int i = 0; i < kv.length; i += 2) p.put((String) kv[i], kv[i + 1]);
      try (ResultSet rs = db.command("sql", sql, p)) {
        StringBuilder sb = new StringBuilder();
        while (rs.hasNext()) sb.append(rs.next().toJSON()).append(' ');
        return "OK " + (sb.length() > 120 ? sb.substring(0, 120) : sb);
      }
    } catch (Throwable t) { return "REFUSED " + sh(t); }
  }

  static String dump(Database d, String type) {
    StringBuilder sb = new StringBuilder();
    try (ResultSet rs = d.query("sql", "SELECT FROM " + type + " ORDER BY ts")) {
      while (rs.hasNext()) {
        Result r = rs.next();
        sb.append((Object) r.getProperty("ts")).append('{');
        for (String p : new TreeSet<>(r.getPropertyNames())) if (!p.equals("ts")) {
          Object v = r.getProperty(p);
          if (v != null && !(v instanceof String s && s.isEmpty())) sb.append(p).append('=').append(v).append(',');
        }
        sb.append("};");
      }
    } catch (Throwable t) { sb.append("ERR ").append(sh(t)); }
    return sb.toString();
  }

  static String http(String m, String p, byte[] body, String ct, String enc) throws Exception {
    var b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + p)).header("Authorization", auth).header("Content-Type", ct);
    if (enc != null) b.header("Content-Encoding", enc);
    var rs = http.send(b.method(m, HttpRequest.BodyPublishers.ofByteArray(body)).build(), HttpResponse.BodyHandlers.ofString());
    String s = rs.body().replace('\n', ' ');
    return rs.statusCode() + " " + (s.length() > 260 ? s.substring(0, 260) : s);
  }

  // ---- protobuf WriteRequest { repeated TimeSeries timeseries = 1 }, TimeSeries { repeated Label labels = 1; repeated Sample samples = 2 }
  static void varint(ByteArrayOutputStream o, long v) { while ((v & ~0x7FL) != 0) { o.write((int) ((v & 0x7F) | 0x80)); v >>>= 7; } o.write((int) v); }
  static void field(ByteArrayOutputStream o, int num, byte[] data) { varint(o, (num << 3) | 2); varint(o, data.length); o.write(data, 0, data.length); }
  static byte[] label(String n, String v) {
    ByteArrayOutputStream o = new ByteArrayOutputStream(); field(o, 1, n.getBytes(StandardCharsets.UTF_8)); field(o, 2, v.getBytes(StandardCharsets.UTF_8)); return o.toByteArray();
  }
  static byte[] sample(double v, long ts) {
    ByteArrayOutputStream o = new ByteArrayOutputStream(); varint(o, (1 << 3) | 1);
    byte[] d = ByteBuffer.allocate(8).order(ByteOrder.LITTLE_ENDIAN).putDouble(v).array(); o.write(d, 0, 8); varint(o, (2 << 3) | 0); varint(o, ts); return o.toByteArray();
  }
  static String prom(String metric, Map<String, String> labels, double[] vals, long ts0) throws Exception {
    ByteArrayOutputStream series = new ByteArrayOutputStream();
    field(series, 1, label("__name__", metric));
    for (var e : labels.entrySet()) field(series, 1, label(e.getKey(), e.getValue()));
    for (int i = 0; i < vals.length; i++) field(series, 2, sample(vals[i], ts0 + i * 1000L));
    ByteArrayOutputStream req = new ByteArrayOutputStream(); field(req, 1, series.toByteArray());
    byte[] comp = org.xerial.snappy.Snappy.compress(req.toByteArray());
    return http("POST", "/api/v1/ts/probe/prom/write", comp, "application/x-protobuf", "snappy");
  }

  public static void main(String[] a) throws Exception {
    final String dir = a[0];
    java.nio.file.Files.createDirectories(java.nio.file.Path.of(dir));
    final ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, dir);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, dir + "/databases");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "playwithdata1");
    cfg.setValue(GlobalConfiguration.SERVER_HTTP_INCOMING_PORT, PORT);
    cfg.setValue(GlobalConfiguration.HA_ENABLED, false);
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    db = server.getOrCreateDatabase("probe");
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));

    // A. Prometheus remote write
    String[][] pt = { { "pm_max", "ALTER PROPERTY pm_max.value MAX 10" }, { "pm_tre", "ALTER PROPERTY pm_tre.host REGEXP '[a-z]+'" },
        { "pm_tmand", "ALTER PROPERTY pm_tmand.host MANDATORY true" }, { "pm_vmand", "ALTER PROPERTY pm_vmand.value MANDATORY true" },
        { "pm_tlen", "ALTER PROPERTY pm_tlen.host MAX 3" } };
    for (String[] t : pt) {
      db.command("sql", "CREATE TIMESERIES TYPE " + t[0] + " TIMESTAMP ts TAGS (host STRING) FIELDS (value DOUBLE) SHARDS 1");
      db.command("sql", t[1]);
    }
    Map<String, String> h = new LinkedHashMap<>(); h.put("host", "abc");
    Map<String, String> hbad = new LinkedHashMap<>(); hbad.put("host", "ABC");
    Map<String, String> hlong = new LinkedHashMap<>(); hlong.put("host", "abcd");
    Map<String, String> none = new LinkedHashMap<>();
    System.out.println("PROM max values [5,10,11,6]: " + prom("pm_max", h, new double[] { 5, 10, 11, 6 }, 1000) + " | rows=" + dump(db, "pm_max"));
    System.out.println("PROM tag regexp ABC: " + prom("pm_tre", hbad, new double[] { 5, 6 }, 1000) + " | rows=" + dump(db, "pm_tre"));
    System.out.println("PROM tag regexp abc: " + prom("pm_tre", h, new double[] { 5, 6 }, 1000) + " | rows=" + dump(db, "pm_tre"));
    System.out.println("PROM tag mandatory missing label: " + prom("pm_tmand", none, new double[] { 5 }, 1000) + " | rows=" + dump(db, "pm_tmand"));
    System.out.println("PROM tag maxlen abcd: " + prom("pm_tlen", hlong, new double[] { 5 }, 1000) + " | rows=" + dump(db, "pm_tlen"));
    System.out.println("PROM value mandatory NaN,1: " + prom("pm_vmand", h, new double[] { Double.NaN, 1 }, 1000) + " | rows=" + dump(db, "pm_vmand"));

    // B. order of ALTER and write on an absent STRING / tag
    db.command("sql", "CREATE TIMESERIES TYPE o_str TIMESTAMP ts TAGS (t STRING) FIELDS (" + COLS + ") SHARDS 1");
    System.out.println("B insert absent s: " + cmd("INSERT INTO o_str SET ts = 1000, t = 'h', i = 1"));
    for (String al : new String[] { "ALTER PROPERTY o_str.s MIN 2", "ALTER PROPERTY o_str.s REGEXP '[a-z]+'", "ALTER PROPERTY o_str.s MAX 5" })
      System.out.println("B alter-after-write " + al + ": " + cmd(al));
    db.command("sql", "CREATE TIMESERIES TYPE o_str2 TIMESTAMP ts TAGS (t STRING) FIELDS (" + COLS + ") SHARDS 1");
    db.command("sql", "ALTER PROPERTY o_str2.s MIN 2");
    db.command("sql", "ALTER PROPERTY o_str2.s REGEXP '[a-z]+'");
    System.out.println("B insert absent s after MIN 2 + REGEXP: " + cmd("INSERT INTO o_str2 SET ts = 1000, t = 'h', i = 1") + " rows=" + dump(db, "o_str2"));
    System.out.println("B insert s=null after MIN 2 + REGEXP: " + cmd("INSERT INTO o_str2 SET ts = 2000, t = 'h', s = null") + " rows=" + dump(db, "o_str2"));
    db.command("sql", "CREATE TIMESERIES TYPE o_tag TIMESTAMP ts TAGS (t STRING) FIELDS (" + COLS + ") SHARDS 1");
    System.out.println("B insert absent tag: " + cmd("INSERT INTO o_tag SET ts = 1000, i = 1") + " rows=" + dump(db, "o_tag"));
    System.out.println("B alter tag regexp over absent tag: " + cmd("ALTER PROPERTY o_tag.t REGEXP '[a-z]+'"));
    db.command("sql", "CREATE TIMESERIES TYPE o_tag2 TIMESTAMP ts TAGS (t STRING) FIELDS (" + COLS + ") SHARDS 1");
    db.command("sql", "ALTER PROPERTY o_tag2.t REGEXP '[a-z]+'");
    System.out.println("B insert absent tag after tag REGEXP: " + cmd("INSERT INTO o_tag2 SET ts = 1000, i = 1") + " rows=" + dump(db, "o_tag2"));

    // C. ALTER boundary over stored data
    db.command("sql", "CREATE TIMESERIES TYPE c_b TIMESTAMP ts TAGS (t STRING) FIELDS (" + COLS + ") SHARDS 1");
    System.out.println("C insert: " + cmd("INSERT INTO c_b SET ts = 1000, t = 'abc', i = 10, l = 9007199254740993, d = 1.5, f = 0.1, s = 'abc', dt = '2026-01-01 00:00:00', dtn = '2026-01-01 00:00:00.000000001'"));
    System.out.println("C stored: " + dump(db, "c_b"));
    String[] eq = { "i MAX 10", "i MIN 10", "l MAX 9007199254740993", "l MIN 9007199254740993", "d MAX 1.5", "d MIN 1.5", "f MAX 0.1", "f MIN 0.1", "s MAX 3", "s MIN 3",
        "t MAX 3", "t MIN 3", "dt MAX '2026-01-01 00:00:00'", "dt MIN '2026-01-01 00:00:00'", "dtn MAX '2026-01-01 00:00:00.000000001'", "dtn MIN '2026-01-01 00:00:00.000000001'",
        "ts MAX 1000", "ts MIN 1000", "s REGEXP 'abc'", "dt REGEXP '2026-01-01T00:00.*'", "dt REGEXP '2026-01-01 00:00:00'", "dtn REGEXP '.*000000001'", "d REGEXP '1.5'", "f REGEXP '0.1'", "i REGEXP '10'", "l REGEXP '9007199254740993'" };
    for (String c : eq) System.out.println("C alter-equal c_b." + c + ": " + cmd("ALTER PROPERTY c_b." + c));
    String[] off = { "i MAX 9", "l MAX 9007199254740992", "d MAX 1.4999999", "f MAX 0.09999999", "s MAX 2", "t MAX 2", "dt MAX '2025-12-31 23:59:59'", "dtn MAX '2026-01-01 00:00:00'", "ts MAX 999",
        "ts MIN 1001", "dtn MIN '2026-01-01 00:00:00.000000002'" };
    for (String c : off) System.out.println("C alter-offby c_b." + c + ": " + cmd("ALTER PROPERTY c_b." + c));
    System.out.println("C schema c_b: " + db.getSchema().getType("c_b").getProperties().stream().map(p -> p.getName() + "[" + p.getMin() + ".." + p.getMax() + " re=" + p.getRegexp() + "]").toList());

    // D. UPDATE / DELETE
    db.command("sql", "CREATE TIMESERIES TYPE d_u TIMESTAMP ts TAGS (t STRING) FIELDS (i INTEGER) SHARDS 1");
    db.command("sql", "ALTER PROPERTY d_u.i MAX 10");
    db.command("sql", "ALTER PROPERTY d_u.i READONLY true");
    cmd("INSERT INTO d_u SET ts = 1000, t = 'h', i = 5");
    System.out.println("D update ok-value: " + cmd("UPDATE d_u SET i = 6 WHERE ts = 1000") + " rows=" + dump(db, "d_u"));
    System.out.println("D update over MAX: " + cmd("UPDATE d_u SET i = 50 WHERE ts = 1000") + " rows=" + dump(db, "d_u"));
    System.out.println("D upsert: " + cmd("UPDATE d_u SET i = 50 UPSERT WHERE ts = 2000") + " rows=" + dump(db, "d_u"));
    System.out.println("D delete: " + cmd("DELETE FROM d_u WHERE ts = 1000") + " rows=" + dump(db, "d_u"));

    // E. HTTP status of a constraint violation on a document type vs a time series type
    db.command("sql", "CREATE DOCUMENT TYPE doc_e");
    db.command("sql", "CREATE PROPERTY doc_e.i INTEGER");
    db.command("sql", "ALTER PROPERTY doc_e.i MAX 10");
    System.out.println("E doc type violation over HTTP: " + http("POST", "/api/v1/command/probe",
        "{\"language\":\"sql\",\"command\":\"INSERT INTO doc_e SET i = 50\"}".getBytes(), "application/json", null));
    System.out.println("E ts type violation over HTTP: " + http("POST", "/api/v1/command/probe",
        "{\"language\":\"sql\",\"command\":\"INSERT INTO d_u SET ts = 5000, t = 'h', i = 50\"}".getBytes(), "application/json", null));

    // F. export / import round trip of a type with constraints, and a sample edited to violate them
    db.command("sql", "CREATE TIMESERIES TYPE j_v TIMESTAMP ts TAGS (t STRING) FIELDS (" + COLS + ") SHARDS 1");
    for (String c : new String[] { "i MAX 10", "i MIN 0", "s REGEXP '[a-z]+'", "s MIN 2", "d MANDATORY true", "t MAX 3", "dt MAX '2030-01-01 00:00:00'", "l NOTNULL true", "f READONLY true" })
      System.out.println("F declare j_v." + c + ": " + cmd("ALTER PROPERTY j_v." + c));
    System.out.println("F insert: " + cmd("INSERT INTO j_v SET ts = 1000, t = 'h', i = 5, l = 1, d = 1.0, s = 'abc', dt = '2026-01-01 00:00:00'"));
    System.out.println("F insert2: " + cmd("INSERT INTO j_v SET ts = 2000, t = 'h', i = 6, l = 1, d = 1.0, s = 'abd', dt = '2026-01-01 00:00:00'"));
    System.out.println("F export: " + cmd("EXPORT DATABASE file:///data/exp-" + dir.hashCode() + ".jsonl.tgz FORMAT jsonl OVERWRITE true"));

    server.stop();
    // G. reopen: constraints persisted and enforced
    final Database d2 = new DatabaseFactory(dir + "/databases/probe").open();
    db = d2;
    System.out.println("G reopen j_v props: " + d2.getSchema().getType("j_v").getProperties().stream().map(p -> p.getName() + "[" + p.getMin() + ".." + p.getMax() + " re=" + p.getRegexp()
        + " m=" + p.isMandatory() + " nn=" + p.isNotNull() + " ro=" + p.isReadonly() + "]").toList());
    System.out.println("G reopen insert i=50: " + cmd("INSERT INTO j_v SET ts = 3000, t = 'h', i = 50, l = 1, d = 1.0, s = 'abc'"));
    System.out.println("G reopen insert ok: " + cmd("INSERT INTO j_v SET ts = 4000, t = 'h', i = 5, l = 1, d = 1.0, s = 'abc'"));
    System.out.println("G reopen rows: " + dump(d2, "j_v"));
    d2.close();
    System.out.println("DONE");
    System.exit(0);
  }
}
