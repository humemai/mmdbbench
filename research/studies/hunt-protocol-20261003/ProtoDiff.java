import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.database.MutableEmbeddedDocument;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Schema;
import com.arcadedb.schema.Type;
import com.arcadedb.schema.VertexType;
import com.arcadedb.server.ArcadeDBServer;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Value;
import org.neo4j.driver.types.Node;

import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSetMetaData;
import java.sql.Statement;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;

/** Exploration: the same values read embedded and through HTTP, Postgres (JDBC), and Bolt. */
public class ProtoDiff {
  static String PW = UUID.randomUUID().toString();
  static HttpClient http = HttpClient.newHttpClient();
  static String auth = "Basic " + Base64.getEncoder().encodeToString(("root:" + PW).getBytes(StandardCharsets.UTF_8));

  record Case(int id, String prop, Type type, Object value, String label) {}

  public static void main(String[] args) throws Exception {
    String root = args[0];
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, PW);
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, root);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, root + "/databases");
    cfg.setValue(GlobalConfiguration.SERVER_PLUGINS,
        "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin,Bolt:com.arcadedb.bolt.BoltProtocolPlugin");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    Database db = server.getOrCreateDatabase("hunt");

    List<Case> cases = buildCases();
    Map<String, Type> props = new LinkedHashMap<>();
    for (Case c : cases)
      if (c.type != null)
        props.put(c.prop, c.type);

    db.transaction(() -> {
      Schema s = db.getSchema();
      s.createDocumentType("E");
      s.createVertexType("Target");
      VertexType v = s.createVertexType("V");
      v.createProperty("id", Type.INTEGER);
      for (var e : props.entrySet())
        v.createProperty(e.getKey(), e.getValue());
      v.createProperty("nul", Type.STRING);
    });
    final String[] targetRid = new String[1];
    db.transaction(() -> {
      MutableVertex t = db.newVertex("Target").set("name", "t");
      t.save();
      targetRid[0] = t.getIdentity().toString();
      for (Case c : cases) {
        MutableVertex vx = db.newVertex("V").set("id", c.id).set("label", c.label);
        Object val = c.value;
        if ("LINK".equals(c.label))
          val = t.getIdentity();
        if (c.label.startsWith("EMB")) {
          vx.save();
          MutableEmbeddedDocument ed = vx.newEmbeddedDocument("E", c.prop);
          ed.set("x", 1).set("y", "s").set("z", 9007199254740993L).set("w", 0.1d);
          MutableEmbeddedDocument ed2 = vx.newEmbeddedDocument("E", "u_" + c.prop);
          ed2.set("x", 1).set("y", "s").set("z", 9007199254740993L).set("w", 0.1d);
        } else if (c.label.equals("NULL")) {
          vx.set(c.prop, (Object) null);
          vx.set("u_" + c.prop, (Object) null);
        } else if (c.label.equals("MISSING")) {
          // nothing
        } else {
          vx.set(c.prop, val);
          vx.set("u_" + c.prop, val);
        }
        vx.save();
      }
    });

    String only = args.length > 1 ? args[1] : null;
    try (Driver bolt = GraphDatabase.driver("bolt://127.0.0.1:7687", AuthTokens.basic("root", PW));
        Connection pgExt = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:5432/hunt?sslmode=disable", "root", PW);
        Connection pgBin = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:5432/hunt?sslmode=disable&prepareThreshold=-1", "root", PW);
        Connection pgSimple = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:5432/hunt?sslmode=disable&preferQueryMode=simple", "root", PW)) {
      for (Case c : cases) {
        if (only != null && !c.label.startsWith(only) && !c.prop.equals(only))
          continue;
        for (String p : new String[] { c.prop, "u_" + c.prop }) {
          System.out.println("=== #" + c.id + " " + c.label + " prop=" + p);
          String sqlProj = "SELECT " + p + " AS v FROM V WHERE id = " + c.id;
          String sqlRec = "SELECT FROM V WHERE id = " + c.id;
          String cyProj = "MATCH (n:V) WHERE n.id = " + c.id + " RETURN n." + p + " AS v";
          String cyNode = "MATCH (n:V) WHERE n.id = " + c.id + " RETURN n";
          line("emb  sql-proj", embProj(db, "sql", sqlProj));
          line("emb  sql-rec ", embRec(db, "sql", sqlRec, p));
          line("emb  cy-proj ", embProj(db, "opencypher", cyProj));
          line("emb  cy-node ", embRec(db, "opencypher", cyNode, p));
          line("http sql-proj", httpProj("query", "sql", sqlProj, "v"));
          line("http sql-rec ", httpProj("query", "sql", sqlRec, p));
          line("http cmd-proj", httpProj("command", "sql", sqlProj, "v"));
          line("http cy-proj ", httpProj("query", "opencypher", cyProj, "v"));
          line("http cy-node ", httpNode("query", "opencypher", cyNode, p));
          line("pg   sql-proj", pg(pgExt, sqlProj, "v"));
          line("pgbn sql-proj", pg(pgBin, sqlProj, "v"));
          line("pgsm sql-proj", pg(pgSimple, sqlProj, "v"));
          line("pg   sql-rec ", pg(pgExt, sqlRec, p));
          line("pgbn sql-rec ", pg(pgBin, sqlRec, p));
          line("pg   cy-proj ", pg(pgExt, "{cypher} " + cyProj, "v"));
          line("bolt cy-proj ", boltProj(bolt, cyProj));
          line("bolt cy-node ", boltNode(bolt, cyNode, p));
        }
      }
    } finally {
      server.stop();
    }
  }

  static void line(String k, String v) {
    System.out.println("  " + k + " : " + v);
  }

  static List<Case> buildCases() {
    List<Case> l = new ArrayList<>();
    int[] id = { 1 };
    java.util.function.BiConsumer<Object[], String> add = (a, lab) -> l.add(new Case(id[0]++, (String) a[0], (Type) a[1], a[2], lab));
    add.accept(new Object[] { "b", Type.BOOLEAN, true }, "BOOL true");
    add.accept(new Object[] { "b", Type.BOOLEAN, false }, "BOOL false");
    add.accept(new Object[] { "byt", Type.BYTE, (byte) -128 }, "BYTE -128");
    add.accept(new Object[] { "byt", Type.BYTE, (byte) 127 }, "BYTE 127");
    add.accept(new Object[] { "sh", Type.SHORT, (short) -32768 }, "SHORT min");
    add.accept(new Object[] { "sh", Type.SHORT, (short) 32767 }, "SHORT max");
    add.accept(new Object[] { "i", Type.INTEGER, Integer.MIN_VALUE }, "INT min");
    add.accept(new Object[] { "i", Type.INTEGER, Integer.MAX_VALUE }, "INT max");
    add.accept(new Object[] { "l", Type.LONG, Long.MIN_VALUE }, "LONG min");
    add.accept(new Object[] { "l", Type.LONG, Long.MAX_VALUE }, "LONG max");
    add.accept(new Object[] { "l", Type.LONG, 9007199254740993L }, "LONG 2^53+1");
    add.accept(new Object[] { "l", Type.LONG, -9007199254740993L }, "LONG -(2^53+1)");
    add.accept(new Object[] { "l", Type.LONG, 5L }, "LONG small");
    add.accept(new Object[] { "f", Type.FLOAT, 1.1f }, "FLOAT 1.1");
    add.accept(new Object[] { "f", Type.FLOAT, Float.NaN }, "FLOAT NaN");
    add.accept(new Object[] { "f", Type.FLOAT, Float.POSITIVE_INFINITY }, "FLOAT +Inf");
    add.accept(new Object[] { "f", Type.FLOAT, Float.NEGATIVE_INFINITY }, "FLOAT -Inf");
    add.accept(new Object[] { "f", Type.FLOAT, -0.0f }, "FLOAT -0");
    add.accept(new Object[] { "f", Type.FLOAT, Float.MAX_VALUE }, "FLOAT max");
    add.accept(new Object[] { "f", Type.FLOAT, Float.MIN_VALUE }, "FLOAT minpos");
    add.accept(new Object[] { "f", Type.FLOAT, 2.0f }, "FLOAT 2.0");
    add.accept(new Object[] { "d", Type.DOUBLE, 0.1d }, "DOUBLE 0.1");
    add.accept(new Object[] { "d", Type.DOUBLE, Double.NaN }, "DOUBLE NaN");
    add.accept(new Object[] { "d", Type.DOUBLE, Double.POSITIVE_INFINITY }, "DOUBLE +Inf");
    add.accept(new Object[] { "d", Type.DOUBLE, Double.NEGATIVE_INFINITY }, "DOUBLE -Inf");
    add.accept(new Object[] { "d", Type.DOUBLE, -0.0d }, "DOUBLE -0");
    add.accept(new Object[] { "d", Type.DOUBLE, Double.MAX_VALUE }, "DOUBLE max");
    add.accept(new Object[] { "d", Type.DOUBLE, Double.MIN_VALUE }, "DOUBLE minpos");
    add.accept(new Object[] { "d", Type.DOUBLE, 3.141592653589793d }, "DOUBLE pi");
    add.accept(new Object[] { "d", Type.DOUBLE, 2.0d }, "DOUBLE 2.0");
    add.accept(new Object[] { "d", Type.DOUBLE, 1e21d }, "DOUBLE 1e21");
    add.accept(new Object[] { "dec", Type.DECIMAL, new BigDecimal("123.45") }, "DEC 123.45");
    add.accept(new Object[] { "dec", Type.DECIMAL, new BigDecimal("1.10") }, "DEC 1.10");
    add.accept(new Object[] { "dec", Type.DECIMAL, new BigDecimal("0.000001") }, "DEC 0.000001");
    add.accept(new Object[] { "dec", Type.DECIMAL, new BigDecimal("1E+10") }, "DEC 1E+10");
    add.accept(new Object[] { "dec", Type.DECIMAL, new BigDecimal("123456789012345678901234567890") }, "DEC 30 digits");
    add.accept(new Object[] { "dec", Type.DECIMAL, new BigDecimal("1.23456789012345678901234567890") }, "DEC 30 digits scale 29");
    add.accept(new Object[] { "dec", Type.DECIMAL, new BigDecimal("-0.5") }, "DEC -0.5");
    add.accept(new Object[] { "dec", Type.DECIMAL, new BigDecimal("0") }, "DEC 0");
    add.accept(new Object[] { "dec", Type.DECIMAL, new BigDecimal("9007199254740993") }, "DEC 2^53+1");
    add.accept(new Object[] { "s", Type.STRING, "" }, "STR empty");
    add.accept(new Object[] { "s", Type.STRING, "a\u0000b" }, "STR nul");
    add.accept(new Object[] { "s", Type.STRING, "😀x" }, "STR emoji");
    add.accept(new Object[] { "s", Type.STRING, "q\"b\\n\nl\tt" }, "STR escapes");
    add.accept(new Object[] { "s", Type.STRING, "x".repeat(1 << 20) }, "STR 1MB");
    add.accept(new Object[] { "s", Type.STRING, "123" }, "STR numeric");
    add.accept(new Object[] { "bin", Type.BINARY, new byte[] { 0, 1, (byte) 255, 'a' } }, "BIN bytes");
    add.accept(new Object[] { "bin", Type.BINARY, new byte[0] }, "BIN empty");
    add.accept(new Object[] { "dt", Type.DATE, LocalDate.of(2026, 10, 3) }, "DATE 2026");
    add.accept(new Object[] { "dt", Type.DATE, LocalDate.of(1969, 7, 20) }, "DATE 1969");
    add.accept(new Object[] { "dt", Type.DATE, LocalDate.of(1900, 1, 1) }, "DATE 1900");
    add.accept(new Object[] { "dt", Type.DATE, LocalDate.of(2150, 1, 1) }, "DATE 2150");
    add.accept(new Object[] { "dtm", Type.DATETIME, LocalDateTime.of(2026, 10, 3, 12, 34, 56, 789_000_000) }, "DTMS 2026");
    add.accept(new Object[] { "dtm", Type.DATETIME, LocalDateTime.of(1960, 1, 1, 0, 0, 0, 1_000_000) }, "DTMS 1960");
    add.accept(new Object[] { "dtm", Type.DATETIME, LocalDateTime.of(1969, 12, 31, 23, 59, 59, 999_000_000) }, "DTMS 1969");
    add.accept(new Object[] { "dtm", Type.DATETIME, LocalDateTime.of(2150, 12, 31, 23, 59, 59, 999_000_000) }, "DTMS 2150");
    add.accept(new Object[] { "dtu", Type.DATETIME_MICROS, LocalDateTime.of(2026, 10, 3, 12, 34, 56, 123_456_000) }, "DTUS 2026");
    add.accept(new Object[] { "dtu", Type.DATETIME_MICROS, LocalDateTime.of(1960, 6, 15, 1, 2, 3, 1_000) }, "DTUS 1960");
    add.accept(new Object[] { "dtn", Type.DATETIME_NANOS, LocalDateTime.of(2026, 10, 3, 12, 34, 56, 123_456_789) }, "DTNS 2026");
    add.accept(new Object[] { "dtn", Type.DATETIME_NANOS, LocalDateTime.of(1960, 6, 15, 1, 2, 3, 1) }, "DTNS 1960");
    add.accept(new Object[] { "dtn", Type.DATETIME_NANOS, LocalDateTime.of(2150, 6, 15, 1, 2, 3, 999_999_999) }, "DTNS 2150");
    add.accept(new Object[] { "lst", Type.LIST, new ArrayList<>() }, "LIST empty");
    List<Object> mixed = new ArrayList<>(Arrays.asList(1, "a", 2.5d, true, null, new ArrayList<>(List.of(1, 2)), new LinkedHashMap<>(Map.of("k", "v"))));
    add.accept(new Object[] { "lst", Type.LIST, mixed }, "LIST mixed");
    add.accept(new Object[] { "lst", Type.LIST, new ArrayList<>(List.of(Long.MAX_VALUE, 9007199254740993L)) }, "LIST longs");
    add.accept(new Object[] { "lst", Type.LIST, new ArrayList<>(List.of(0.1d, 0.2d)) }, "LIST doubles");
    add.accept(new Object[] { "lst", Type.LIST, new ArrayList<>(List.of(1, 2, 3)) }, "LIST ints");
    add.accept(new Object[] { "lst", Type.LIST, new ArrayList<>(List.of(new BigDecimal("1.10"), new BigDecimal("123456789012345678901234567890"))) }, "LIST decimals");
    add.accept(new Object[] { "lst", Type.LIST, new ArrayList<>(List.of("a", "")) }, "LIST strings");
    add.accept(new Object[] { "mp", Type.MAP, new LinkedHashMap<>() }, "MAP empty");
    Map<String, Object> m = new LinkedHashMap<>();
    m.put("a", 1);
    m.put("b", new ArrayList<>(List.of(1, 2)));
    m.put("c", new LinkedHashMap<>(Collections.singletonMap("d", null)));
    m.put("big", 9007199254740993L);
    m.put("dec", new BigDecimal("123456789012345678901234567890"));
    m.put("dbl", 0.1d);
    add.accept(new Object[] { "mp", Type.MAP, m }, "MAP nested");
    add.accept(new Object[] { "emb", Type.EMBEDDED, null }, "EMB doc");
    add.accept(new Object[] { "lnk", Type.LINK, null }, "LINK");
    add.accept(new Object[] { "nul", null, null }, "NULL");
    add.accept(new Object[] { "nul", null, null }, "MISSING");
    return l;
  }

  // ---------- rendering
  static String show(Object o) {
    if (o == null)
      return "null";
    String cn = o.getClass().getSimpleName();
    if (o instanceof String s) {
      if (s.length() > 80)
        return cn + ":len=" + s.length() + ",hash=" + s.hashCode() + ",head=" + esc(s.substring(0, 10));
      return cn + ":\"" + esc(s) + "\"";
    }
    if (o instanceof byte[] b)
      return cn + ":" + HexFormat.of().formatHex(b);
    if (o instanceof BigDecimal bd)
      return cn + ":" + bd.toString() + "(scale " + bd.scale() + ")";
    if (o instanceof java.sql.Date || o instanceof java.sql.Timestamp || o instanceof java.sql.Time)
      return cn + ":" + o + (o instanceof java.sql.Timestamp ts ? "(nanos " + ts.getNanos() + ")" : "");
    if (o instanceof java.util.Date d)
      return cn + ":" + d.getTime() + "ms=" + d.toInstant();
    if (o instanceof java.sql.Array a) {
      try {
        return "sqlArray(" + a.getBaseTypeName() + ")" + show(a.getArray());
      } catch (Exception e) {
        return "sqlArray getArray ERR " + e;
      }
    }
    if (o instanceof Collection<?> c) {
      StringBuilder sb = new StringBuilder(cn + "[");
      for (Object e : c)
        sb.append(show(e)).append(", ");
      return sb.append("]").toString();
    }
    if (o instanceof Map<?, ?> mm) {
      StringBuilder sb = new StringBuilder(cn + "{");
      for (var e : mm.entrySet())
        sb.append(e.getKey()).append("=").append(show(e.getValue())).append(", ");
      return sb.append("}").toString();
    }
    if (o.getClass().isArray()) {
      int n = java.lang.reflect.Array.getLength(o);
      List<Object> li = new ArrayList<>();
      for (int i = 0; i < n; i++)
        li.add(java.lang.reflect.Array.get(o, i));
      return cn + show(li);
    }
    return cn + ":" + o;
  }

  static String esc(String s) {
    StringBuilder sb = new StringBuilder();
    s.codePoints().forEach(cp -> {
      if (cp < 0x20 || cp > 0x7e)
        sb.append(String.format("\\u{%x}", cp));
      else
        sb.append((char) cp);
    });
    return sb.toString();
  }

  // ---------- embedded
  static String embProj(Database db, String lang, String q) {
    try (ResultSet rs = db.query(lang, q)) {
      List<String> out = new ArrayList<>();
      while (rs.hasNext()) {
        Result r = rs.next();
        out.add((r.hasProperty("v") ? "" : "(absent)") + show(r.getProperty("v")));
      }
      return String.join(" | ", out);
    } catch (Exception e) {
      return "ERR " + e;
    }
  }

  static String embRec(Database db, String lang, String q, String p) {
    try (ResultSet rs = db.query(lang, q)) {
      List<String> out = new ArrayList<>();
      while (rs.hasNext()) {
        Result r = rs.next();
        if (r.isElement()) {
          var d = r.getElement().get();
          out.add((d.has(p) ? "" : "(absent)") + show(d.get(p)));
        } else {
          Object n = r.getProperty("n");
          if (n instanceof com.arcadedb.database.Document d)
            out.add((d.has(p) ? "" : "(absent)") + show(d.get(p)));
          else if (n instanceof Result rr)
            out.add((rr.hasProperty(p) ? "" : "(absent)") + show(rr.getProperty(p)));
          else
            out.add("?" + show(n) + " props=" + r.getPropertyNames());
        }
      }
      return String.join(" | ", out);
    } catch (Exception e) {
      return "ERR " + e;
    }
  }

  // ---------- http
  static String post(String op, String lang, String cmd) throws Exception {
    JsonObject body = new JsonObject();
    body.addProperty("language", lang);
    body.addProperty("command", cmd);
    HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/" + op + "/hunt")).header("Authorization", auth)
        .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body.toString())).build();
    HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString());
    if (resp.statusCode() != 200)
      throw new RuntimeException("HTTP " + resp.statusCode() + " " + resp.body().substring(0, Math.min(300, resp.body().length())));
    return resp.body();
  }

  static String jshow(JsonElement e) {
    if (e == null)
      return "(absent)";
    String s = e.toString();
    if (s.length() > 120)
      return "json:len=" + s.length() + ",hash=" + (e.isJsonPrimitive() ? e.getAsString().hashCode() : s.hashCode());
    return "json:" + s;
  }

  static String httpProj(String op, String lang, String q, String key) {
    try {
      var res = JsonParser.parseString(post(op, lang, q)).getAsJsonObject().getAsJsonArray("result");
      List<String> out = new ArrayList<>();
      for (JsonElement r : res)
        out.add(jshow(r.getAsJsonObject().get(key)));
      return String.join(" | ", out);
    } catch (Exception e) {
      return "ERR " + e.getMessage();
    }
  }

  static String httpNode(String op, String lang, String q, String key) {
    try {
      var res = JsonParser.parseString(post(op, lang, q)).getAsJsonObject().getAsJsonArray("result");
      List<String> out = new ArrayList<>();
      for (JsonElement r : res) {
        JsonObject o = r.getAsJsonObject();
        if (o.has("n") && o.get("n").isJsonObject())
          o = o.getAsJsonObject("n");
        out.add(jshow(o.get(key)));
      }
      return String.join(" | ", out);
    } catch (Exception e) {
      return "ERR " + e.getMessage();
    }
  }

  // ---------- postgres
  static String pg(Connection c, String q, String col) {
    try (Statement st = c.createStatement(); java.sql.ResultSet rs = st.executeQuery(q)) {
      ResultSetMetaData md = rs.getMetaData();
      int idx = -1;
      for (int i = 1; i <= md.getColumnCount(); i++)
        if (md.getColumnLabel(i).equals(col))
          idx = i;
      List<String> out = new ArrayList<>();
      while (rs.next()) {
        if (idx < 0) {
          out.add("(no column)");
          continue;
        }
        String typ = md.getColumnTypeName(idx);
        String obj;
        try {
          obj = show(rs.getObject(idx));
        } catch (Exception e) {
          obj = "getObject ERR " + e;
        }
        String str;
        try {
          str = rs.getString(idx);
          str = str == null ? "null" : (str.length() > 80 ? "len=" + str.length() + ",hash=" + str.hashCode() : "\"" + esc(str) + "\"");
        } catch (Exception e) {
          str = "getString ERR " + e;
        }
        out.add(typ + " obj=" + obj + " str=" + str);
      }
      return String.join(" | ", out);
    } catch (Exception e) {
      return "ERR " + e.getMessage();
    }
  }

  // ---------- bolt
  static String bshow(Value v) {
    if (v == null)
      return "(absent)";
    String t = v.type().name();
    Object o;
    try {
      o = v.asObject();
    } catch (Exception e) {
      return t + " asObject ERR " + e.getMessage();
    }
    return t + " " + show(o);
  }

  static String boltProj(Driver d, String q) {
    try (Session s = d.session(SessionConfig.forDatabase("hunt"))) {
      List<String> out = new ArrayList<>();
      for (var r : s.run(q).list())
        out.add(bshow(r.get("v")));
      return String.join(" | ", out);
    } catch (Exception e) {
      return "ERR " + e.getMessage();
    }
  }

  static String boltNode(Driver d, String q, String p) {
    try (Session s = d.session(SessionConfig.forDatabase("hunt"))) {
      List<String> out = new ArrayList<>();
      for (var r : s.run(q).list()) {
        Node n = r.get("n").asNode();
        out.add(n.containsKey(p) ? bshow(n.get(p)) : "(absent)");
      }
      return String.join(" | ", out);
    } catch (Exception e) {
      return "ERR " + e.getMessage();
    }
  }
}
