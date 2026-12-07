import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Type;
import com.arcadedb.schema.VertexType;
import com.arcadedb.server.ArcadeDBServer;
import com.google.gson.*;
import org.neo4j.driver.*;

import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;

/** Write path: the same value sent as a parameter embedded and through each protocol, read back embedded. */
public class ParamDiff {
  static String PW = UUID.randomUUID().toString();
  static HttpClient http = HttpClient.newHttpClient();
  static String auth = "Basic " + Base64.getEncoder().encodeToString(("root:" + PW).getBytes(StandardCharsets.UTF_8));
  static Gson gson = new Gson();

  record Case(String label, String prop, Type type, Object java, JsonElement json) {}

  static int nextId = 1;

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
    List<Case> cases = cases();
    db.transaction(() -> {
      VertexType v = db.getSchema().createVertexType("W");
      v.createProperty("id", Type.INTEGER);
      Set<String> done = new HashSet<>();
      for (Case c : cases)
        if (done.add(c.prop))
          v.createProperty(c.prop, c.type);
    });
    String only = args.length > 1 ? args[1] : null;
    try (Driver bolt = GraphDatabase.driver("bolt://127.0.0.1:7687", AuthTokens.basic("root", PW));
        Connection pg = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:5432/hunt?sslmode=disable", "root", PW)) {
      for (Case c : cases) {
        if (only != null && !c.label.startsWith(only))
          continue;
        System.out.println("=== " + c.label + " (declared " + c.prop + " " + c.type + ")");
        String setSql = "INSERT INTO W SET id = :id, " + c.prop + " = :v, u_" + c.prop + " = :v";
        String setSqlPos = "INSERT INTO W SET id = ?, " + c.prop + " = ?, u_" + c.prop + " = ?";
        String cyCreate = "CREATE (n:W {id: $id, " + c.prop + ": $v, u_" + c.prop + ": $v})";
        // embedded
        int id = nextId++;
        Map<String, Object> pm = new HashMap<>();
        pm.put("id", id);
        pm.put("v", c.java);
        run(() -> db.transaction(() -> db.command("sql", setSql, pm).close()));
        report(db, "emb  sql named", id, c);
        id = nextId++;
        int fid = id;
        run(() -> db.transaction(() -> db.command("sql", setSqlPos, fid, c.java, c.java).close()));
        report(db, "emb  sql posit", id, c);
        id = nextId++;
        Map<String, Object> pm2 = new HashMap<>(pm);
        pm2.put("id", id);
        run(() -> db.transaction(() -> db.command("opencypher", cyCreate, pm2).close()));
        report(db, "emb  cypher   ", id, c);
        // http
        if (c.json != null) {
          id = nextId++;
          JsonObject p = new JsonObject();
          p.addProperty("id", id);
          p.add("v", c.json);
          String err = httpCmd("sql", setSql, p);
          report(db, "http sql named", id, c, err);
          id = nextId++;
          JsonArray pa = new JsonArray();
          pa.add(id);
          pa.add(c.json);
          pa.add(c.json);
          err = httpCmd("sql", setSqlPos, pa);
          report(db, "http sql posarr", id, c, err);
          id = nextId++;
          JsonObject pmap = new JsonObject();
          pmap.addProperty("0", id);
          pmap.add("1", c.json);
          pmap.add("2", c.json);
          err = httpCmd("sql", setSqlPos, pmap);
          report(db, "http sql posmap", id, c, err);
          id = nextId++;
          p.addProperty("id", id);
          err = httpCmd("opencypher", cyCreate, p);
          report(db, "http cypher   ", id, c, err);
        }
        // postgres
        id = nextId++;
        String err = null;
        try (PreparedStatement ps = pg.prepareStatement(setSqlPos)) {
          ps.setInt(1, id);
          setPg(ps, 2, c.java);
          setPg(ps, 3, c.java);
          ps.execute();
        } catch (Exception e) {
          err = e.toString();
        }
        report(db, "pg   sql posit", id, c, err);
        id = nextId++;
        err = null;
        try (PreparedStatement ps = pg.prepareStatement("{cypher} CREATE (n:W {id: $1, " + c.prop + ": $2, u_" + c.prop + ": $2})")) {
          ps.setInt(1, id);
          setPg(ps, 2, c.java);
          ps.execute();
        } catch (Exception e) {
          err = e.toString();
        }
        report(db, "pg   cypher   ", id, c, err);
        // bolt
        id = nextId++;
        err = null;
        try (Session s = bolt.session(SessionConfig.forDatabase("hunt"))) {
          Map<String, Object> bp = new HashMap<>();
          bp.put("id", id);
          bp.put("v", boltValue(c.java));
          s.run(cyCreate, bp).consume();
        } catch (Exception e) {
          err = e.toString();
        }
        report(db, "bolt cypher   ", id, c, err);
      }
    } finally {
      server.stop();
    }
  }

  static Object boltValue(Object v) {
    if (v instanceof Integer i)
      return i.longValue();
    if (v instanceof BigDecimal)
      return v; // the driver refuses BigDecimal; reported as an error
    return v;
  }

  static void setPg(PreparedStatement ps, int i, Object v) throws Exception {
    if (v instanceof List<?> l) {
      String t = l.isEmpty() ? "text" : l.get(0) instanceof Long ? "int8" : l.get(0) instanceof Double ? "float8" : l.get(0) instanceof Integer ? "int4" : "text";
      Object[] arr = l.toArray();
      if (t.equals("text"))
        arr = l.stream().map(String::valueOf).toArray();
      ps.setArray(i, ps.getConnection().createArrayOf(t, arr));
    } else if (v instanceof Map<?, ?> m) {
      org.postgresql.util.PGobject o = new org.postgresql.util.PGobject();
      o.setType("json");
      o.setValue(gson.toJson(m));
      ps.setObject(i, o);
    } else
      ps.setObject(i, v);
  }

  interface R {
    void run() throws Exception;
  }

  static void run(R r) {
    try {
      r.run();
    } catch (Exception e) {
      System.out.println("  ERR " + e);
    }
  }

  static String httpCmd(String lang, String cmd, JsonElement params) throws Exception {
    JsonObject body = new JsonObject();
    body.addProperty("language", lang);
    body.addProperty("command", cmd);
    body.add("params", params);
    HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/command/hunt")).header("Authorization", auth)
        .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body.toString())).build();
    HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString());
    return resp.statusCode() == 200 ? null : "HTTP " + resp.statusCode() + " " + resp.body().substring(0, Math.min(250, resp.body().length()));
  }

  static void report(Database db, String k, int id, Case c) {
    report(db, k, id, c, null);
  }

  static void report(Database db, String k, int id, Case c, String err) {
    if (err != null) {
      System.out.println("  " + k + " : ERR " + err);
      return;
    }
    try (ResultSet rs = db.query("sql", "SELECT FROM W WHERE id = ?", id)) {
      if (!rs.hasNext()) {
        System.out.println("  " + k + " : (no record)");
        return;
      }
      var d = rs.next().getElement().get();
      System.out.println("  " + k + " : " + c.prop + "=" + show(d.get(c.prop)) + "  u_" + c.prop + "=" + show(d.get("u_" + c.prop))
          + (d.has("u_" + c.prop) ? "" : "(absent)"));
    }
  }

  static JsonElement j(String s) {
    return JsonParser.parseString(s);
  }

  static List<Case> cases() {
    List<Case> l = new ArrayList<>();
    l.add(new Case("BOOL", "b", Type.BOOLEAN, true, j("true")));
    l.add(new Case("INT max", "i", Type.INTEGER, Integer.MAX_VALUE, j("2147483647")));
    l.add(new Case("LONG max", "l", Type.LONG, Long.MAX_VALUE, j("9223372036854775807")));
    l.add(new Case("LONG 2^53+1", "l", Type.LONG, 9007199254740993L, j("9007199254740993")));
    l.add(new Case("LONG 123456789", "l", Type.LONG, 123456789L, j("123456789")));
    l.add(new Case("DOUBLE 0.1", "d", Type.DOUBLE, 0.1d, j("0.1")));
    l.add(new Case("DOUBLE pi", "d", Type.DOUBLE, 3.141592653589793d, j("3.141592653589793")));
    l.add(new Case("DOUBLE -0.0", "d", Type.DOUBLE, -0.0d, j("-0.0")));
    l.add(new Case("DOUBLE 2.0", "d", Type.DOUBLE, 2.0d, j("2.0")));
    l.add(new Case("DOUBLE 1e300", "d", Type.DOUBLE, 1e300d, j("1e300")));
    l.add(new Case("DOUBLE NaN", "d", Type.DOUBLE, Double.NaN, j("\"NaN\"")));
    l.add(new Case("DOUBLE +Inf", "d", Type.DOUBLE, Double.POSITIVE_INFINITY, j("\"PosInfinity\"")));
    l.add(new Case("FLOAT 1.1", "f", Type.FLOAT, 1.1f, j("1.1")));
    l.add(new Case("DEC 30", "dec", Type.DECIMAL, new BigDecimal("123456789012345678901234567890"), j("123456789012345678901234567890")));
    l.add(new Case("DEC 1.10", "dec", Type.DECIMAL, new BigDecimal("1.10"), j("1.10")));
    l.add(new Case("DEC scale 29", "dec", Type.DECIMAL, new BigDecimal("1.23456789012345678901234567890"), j("1.23456789012345678901234567890")));
    l.add(new Case("STR empty", "s", Type.STRING, "", j("\"\"")));
    l.add(new Case("STR nul", "s", Type.STRING, "a\u0000b", j("\"a\\u0000b\"")));
    l.add(new Case("STR emoji", "s", Type.STRING, "😀x", j("\"😀x\"")));
    String mb = "y".repeat(1 << 20);
    l.add(new Case("STR 1MB", "s", Type.STRING, mb, new JsonPrimitive(mb)));
    l.add(new Case("BIN", "bin", Type.BINARY, new byte[] { 0, 1, (byte) 255 }, j("{\"$bytes\":\"AAH/\"}")));
    l.add(new Case("DATE", "dt", Type.DATE, LocalDate.of(1969, 7, 20), j("\"1969-07-20\"")));
    l.add(new Case("DTMS", "dtm", Type.DATETIME, LocalDateTime.of(1960, 1, 1, 0, 0, 0, 1_000_000), j("\"1960-01-01 00:00:00.001\"")));
    l.add(new Case("DTNS", "dtn", Type.DATETIME_NANOS, LocalDateTime.of(2026, 10, 3, 12, 34, 56, 123_456_789), j("\"2026-10-03 12:34:56.123456789\"")));
    l.add(new Case("LIST doubles", "lst", Type.LIST, new ArrayList<>(List.of(0.1d, 3.141592653589793d)), j("[0.1,3.141592653589793]")));
    l.add(new Case("LIST longs", "lst", Type.LIST, new ArrayList<>(List.of(9007199254740993L, 1L)), j("[9007199254740993,1]")));
    l.add(new Case("LIST int+double", "lst", Type.LIST, new ArrayList<>(List.of(1, 2.5d)), j("[1,2.5]")));
    l.add(new Case("LIST mixed", "lst", Type.LIST, new ArrayList<>(Arrays.asList(1, "a", 2.5d, true, null)), j("[1,\"a\",2.5,true,null]")));
    l.add(new Case("LIST empty", "lst", Type.LIST, new ArrayList<>(), j("[]")));
    Map<String, Object> m = new LinkedHashMap<>();
    m.put("a", 1);
    m.put("big", 9007199254740993L);
    m.put("v", new ArrayList<>(List.of(0.1d, 0.2d)));
    l.add(new Case("MAP", "mp", Type.MAP, m, j("{\"a\":1,\"big\":9007199254740993,\"v\":[0.1,0.2]}")));
    l.add(new Case("NULL", "s", Type.STRING, null, JsonNull.INSTANCE));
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

}
