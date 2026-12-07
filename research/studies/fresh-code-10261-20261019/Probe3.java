// REMOVE WHEN: the TIMESERIES column-constraint inconsistencies found after #10261 are filed upstream and closed (laptop probe 2026-10-19, report only).
import com.arcadedb.database.*;
import com.arcadedb.integration.exporter.Exporter;
import com.arcadedb.integration.importer.Importer;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.serializer.json.JSONArray;
import com.arcadedb.serializer.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.function.Consumer;
import java.util.zip.*;

/** java Probe3 <dir>: JSONL export/import round trip of every constraint kind, plus samples edited to violate each. */
public class Probe3 {
  static String sh(Throwable t) { String m = String.valueOf(t.getMessage()).replace('\n', ' '); return t.getClass().getSimpleName() + ": " + (m.length() > 170 ? m.substring(0, 170) : m); }

  public static void main(String[] a) throws Exception {
    final String dir = a[0];
    new File(dir).mkdirs();
    final String src = dir + "/src", tgt = dir + "/tgt", exp = dir + "/exp.jsonl.tgz", edt = dir + "/edt.jsonl.tgz";
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    try (Database s = new DatabaseFactory(src).create()) {
      s.command("sql", "CREATE TIMESERIES TYPE J TIMESTAMP ts TAGS (t STRING) FIELDS (i INTEGER, l LONG, d DOUBLE, f FLOAT, s STRING, b BOOLEAN, dt DATETIME, dtn DATETIME_NANOS) SHARDS 1");
      for (String c : new String[] { "i MAX 10", "i MIN 0", "l MAX 9007199254740993", "d MAX 1.5", "f MAX 0.1", "s REGEXP '[a-z]+'", "s MIN 2", "s MAX 5", "d MANDATORY true", "t MAX 3",
          "t REGEXP '[a-z]+'", "dt MAX '2030-01-01 00:00:00'", "dt MIN '2020-01-01 00:00:00'", "dtn MAX '2030-01-01 00:00:00.000000001'", "l NOTNULL true", "i READONLY true", "ts MAX 4000000000000", "ts MIN 1000" })
        s.command("sql", "ALTER PROPERTY J." + c);
      s.command("sql", "INSERT INTO J SET ts = 1000, t = 'h', i = 5, l = 1, d = 1.0, f = 0.1, s = 'abc', dt = '2026-01-01 00:00:00', dtn = '2026-01-01 00:00:00.000000001', b = true");
    }
    new Exporter(("-f " + exp + " -d " + src + " -o -format jsonl").split(" ")).exportDatabase();
    try (BufferedReader r = new BufferedReader(new InputStreamReader(new GZIPInputStream(new FileInputStream(exp)), StandardCharsets.UTF_8))) {
      String line; while ((line = r.readLine()) != null) { JSONObject j = new JSONObject(line); if (j.getString("t").equals("schema") || j.getString("t").equals("ts")) System.out.println("EXPORT " + (line.length() > 1600 ? line.substring(0, 1600) : line)); }
    }
    // edit: add one sample per violation after the valid one. layout [ts, t, i, l, d, f, s, b, dt, dtn]
    edit(exp, edt, j -> {
      if ("ts".equals(j.getString("t"))) {
        JSONArray s = j.getJSONObject("c").getJSONArray("s");
        JSONArray base = s.getJSONArray(0);
        System.out.println("BASE-SAMPLE " + base);
        String[] names = { "i=11", "i=-1", "l=9007199254740994", "d=1.6", "f=0.2", "s=ABC", "s=a", "s=abcdef", "d=null", "t=abcd", "t=AB", "dt=far", "dt=old", "dtn=far", "l=null", "ts=5000000000000", "ts=999", "ok2" };
        long ts = 2000;
        for (String n : names) {
          JSONArray c = new JSONArray(base.toString());
          c.put(0, ts++);
          switch (n) {
          case "i=11" -> c.put(2, 11);
          case "i=-1" -> c.put(2, -1);
          case "l=9007199254740994" -> c.put(3, 9007199254740994L);
          case "d=1.6" -> c.put(4, 1.6);
          case "f=0.2" -> c.put(5, 0.2);
          case "s=ABC" -> c.put(6, "ABC");
          case "s=a" -> c.put(6, "a");
          case "s=abcdef" -> c.put(6, "abcdef");
          case "d=null" -> c.put(4, JSONObject.NULL);
          case "t=abcd" -> c.put(1, "abcd");
          case "t=AB" -> c.put(1, "AB");
          case "dt=far" -> c.put(8, 1893456000001L);
          case "dt=old" -> c.put(8, 1577836799999L);
          case "dtn=far" -> c.put(9, 1893456000001L);
          case "l=null" -> c.put(3, JSONObject.NULL);
          case "ts=5000000000000" -> c.put(0, 5000000000000L);
          case "ts=999" -> c.put(0, 999L);
          default -> { }
          }
          System.out.println("EDITED " + n + " -> ts=" + c.get(0));
          s.put(c);
        }
      }
    });
    Map<String, Object> rep = new Importer(("-url " + new File(edt).getAbsolutePath() + " -database " + tgt + " -forceDatabaseCreate true -onRowError skip").split(" ")).load();
    System.out.println("IMPORT report " + rep);
    try (Database t = new DatabaseFactory(tgt).open()) {
      System.out.println("TARGET props " + t.getSchema().getType("J").getProperties().stream().map(p -> p.getName() + "[" + p.getMin() + ".." + p.getMax() + " re=" + p.getRegexp() + " m=" + p.isMandatory() + " nn=" + p.isNotNull() + " ro=" + p.isReadonly() + "]").sorted().toList());
      try (ResultSet rs = t.query("sql", "SELECT FROM J ORDER BY ts")) { while (rs.hasNext()) System.out.println("TARGET row " + rs.next().toJSON()); }
    }
    System.out.println("DONE");
    System.exit(0);
  }

  static void edit(String in, String out, Consumer<JSONObject> e) throws Exception {
    List<String> lines = new ArrayList<>();
    try (BufferedReader r = new BufferedReader(new InputStreamReader(new GZIPInputStream(new FileInputStream(in)), StandardCharsets.UTF_8))) {
      String l; while ((l = r.readLine()) != null) { JSONObject j = new JSONObject(l); e.accept(j); lines.add(j.toString()); }
    }
    try (Writer w = new OutputStreamWriter(new GZIPOutputStream(new FileOutputStream(out)), StandardCharsets.UTF_8)) { for (String l : lines) w.write(l + "\n"); }
  }
}
