import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;
import com.google.gson.*;
import org.neo4j.driver.*;

import java.math.BigDecimal;
import java.net.URI;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.DriverManager;
import java.util.*;

/** Row counts and values of the same queries embedded and through HTTP, Postgres, and Bolt. */
public class ResultsProbe {
  static String PW = UUID.randomUUID().toString();
  static HttpClient http = HttpClient.newHttpClient();
  static String auth = "Basic " + Base64.getEncoder().encodeToString(("root:" + PW).getBytes(StandardCharsets.UTF_8));
  static final int N = 5000;

  public static void main(String[] args) throws Exception {
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, PW);
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    cfg.setValue(GlobalConfiguration.SERVER_PLUGINS,
        "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin,Bolt:com.arcadedb.bolt.BoltProtocolPlugin");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    Database db = server.getOrCreateDatabase("hunt");
    db.transaction(() -> {
      var t = db.getSchema().createVertexType("R");
      t.createProperty("id", Type.INTEGER);
      t.createProperty("big", Type.LONG);
      t.createTypeIndex(com.arcadedb.schema.Schema.INDEX_TYPE.LSM_TREE, true, "id");
      db.getSchema().createEdgeType("NEXT");
    });
    db.transaction(() -> {
      com.arcadedb.graph.MutableVertex prev = null;
      for (int i = 0; i < N; i++) {
        var v = db.newVertex("R").set("id", i).set("g", i % 7).set("s", "s" + (i % 13)).set("f", i * 0.5d)
            .set("big", 9007199254740993L + i);
        if (i % 11 == 0)
          v.set("opt", i);
        v.save();
        if (prev != null && i % 3 == 0)
          prev.newEdge("NEXT", v).set("w", i).save();
        prev = v;
      }
    });
    String[][] queries = {
        { "sql", "SELECT id FROM R", "bag" },
        { "sql", "SELECT FROM R", "bag" },
        { "sql", "SELECT id FROM R ORDER BY id DESC", "seq" },
        { "sql", "SELECT id FROM R ORDER BY id DESC SKIP 10 LIMIT 25", "seq" },
        { "sql", "SELECT DISTINCT g FROM R", "bag" },
        { "sql", "SELECT DISTINCT s, g FROM R", "bag" },
        { "sql", "SELECT g, count(*) AS c, sum(f) AS sf, avg(id) AS a, min(s) AS mn, max(big) AS mb, sum(big) AS sb FROM R GROUP BY g ORDER BY g", "seq" },
        { "sql", "SELECT count(*) AS c FROM R", "seq" },
        { "sql", "SELECT count(*) AS c FROM R WHERE id < 0", "seq" },
        { "sql", "SELECT FROM R WHERE id < 0", "bag" },
        { "sql", "SELECT id, opt FROM R WHERE id < 30 ORDER BY id", "seq" },
        { "sql", "SELECT sum(big) AS sb, avg(big) AS ab FROM R", "seq" },
        { "sql", "SELECT id, out('NEXT').id AS nxt FROM R WHERE id < 10 ORDER BY id", "seq" },
        { "sql", "SELECT FROM NEXT", "bag" },
        { "opencypher", "MATCH (n:R) RETURN n.id AS id", "bag" },
        { "opencypher", "MATCH (n:R) RETURN n", "bag" },
        { "opencypher", "MATCH (n:R) RETURN n.id AS id ORDER BY id DESC", "seq" },
        { "opencypher", "MATCH (n:R) RETURN n.id AS id ORDER BY id DESC SKIP 10 LIMIT 25", "seq" },
        { "opencypher", "MATCH (n:R) RETURN DISTINCT n.g AS g", "bag" },
        { "opencypher", "MATCH (n:R) RETURN n.g AS g, count(*) AS c, sum(n.f) AS sf, avg(n.id) AS a, min(n.s) AS mn, max(n.big) AS mb, sum(n.big) AS sb ORDER BY g", "seq" },
        { "opencypher", "MATCH (n:R) RETURN count(n) AS c", "seq" },
        { "opencypher", "MATCH (n:R) WHERE n.id < 0 RETURN n", "bag" },
        { "opencypher", "MATCH (n:R) WHERE n.id < 0 RETURN count(n) AS c", "seq" },
        { "opencypher", "MATCH (n:R) WHERE n.id < 30 RETURN n.id AS id, n.opt AS opt ORDER BY id", "seq" },
        { "opencypher", "MATCH (a:R)-[r:NEXT]->(b:R) RETURN a.id AS a, r.w AS w, b.id AS b", "bag" },
        { "opencypher", "MATCH (a:R)-[r:NEXT]->(b:R) RETURN r", "bag" },
        { "opencypher", "MATCH (n:R) WHERE n.id < 20 RETURN collect(n.id) AS ids", "seq" },
        { "opencypher", "UNWIND range(1, 3000) AS x RETURN x", "seq" },
        { "opencypher", "MATCH (n:R) RETURN n.id AS id, n.big AS big, n.f AS f ORDER BY id LIMIT 3000", "seq" },
    };
    try (Driver bolt = GraphDatabase.driver("bolt://127.0.0.1:7687", AuthTokens.basic("root", PW));
        Connection pg = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:5432/hunt?sslmode=disable", "root", PW)) {
      for (String[] q : queries) {
        List<String> emb = emb(db, q[0], q[1]);
        Map<String, List<String>> other = new LinkedHashMap<>();
        other.put("http/query", httpRows("query", q[0], q[1]));
        other.put("http/command", httpRows("command", q[0], q[1]));
        other.put("pg", pgRows(pg, q[0], q[1]));
        if (!q[0].equals("sql"))
          other.put("bolt", boltRows(bolt, q[1]));
        System.out.println("=== [" + q[0] + "] " + q[1] + "   embedded rows=" + emb.size() + " distinct=" + new HashSet<>(emb).size()
            + (emb.isEmpty() ? "" : " first=" + emb.get(0)));
        for (var e : other.entrySet()) {
          List<String> o = e.getValue();
          if (o.size() == 1 && o.get(0).startsWith("ERR")) {
            System.out.println("  " + e.getKey() + ": " + o.get(0));
            continue;
          }
          boolean same = q[2].equals("seq") ? o.equals(emb) : sorted(o).equals(sorted(emb));
          if (same)
            System.out.println("  " + e.getKey() + ": SAME (" + o.size() + " rows)");
          else {
            List<String> a = q[2].equals("seq") ? emb : sorted(emb), b = q[2].equals("seq") ? o : sorted(o);
            int i = 0;
            while (i < Math.min(a.size(), b.size()) && a.get(i).equals(b.get(i)))
              i++;
            System.out.println("  " + e.getKey() + ": DIFF rows=" + o.size() + " distinct=" + new HashSet<>(o).size() + " first diff at " + i + ": emb="
                + (i < a.size() ? a.get(i) : "-") + " vs " + (i < b.size() ? b.get(i) : "-"));
          }
        }
      }
    } finally {
      server.stop();
    }
  }

  static List<String> sorted(List<String> l) {
    List<String> c = new ArrayList<>(l);
    Collections.sort(c);
    return c;
  }

  static final Set<String> META = Set.of("@rid", "@type", "@cat", "@in", "@out", "@props", "elementId");

  // canonical rendering: numbers by value, keys sorted, metadata dropped
  static String canon(Object o) {
    if (o == null)
      return "null";
    if (o instanceof Number n) {
      if (o instanceof Double d && (d.isNaN() || d.isInfinite()))
        return d.toString();
      if (o instanceof Float f && (f.isNaN() || f.isInfinite()))
        return f.toString();
      return new BigDecimal(n.toString()).stripTrailingZeros().toPlainString();
    }
    if (o instanceof Map<?, ?> m) {
      TreeMap<String, String> t = new TreeMap<>();
      m.forEach((k, v) -> {
        if (!META.contains(k.toString()))
          t.put(k.toString(), canon(v));
      });
      return t.toString();
    }
    if (o instanceof Collection<?> c) {
      List<String> l = new ArrayList<>();
      for (Object e : c)
        l.add(canon(e));
      return l.toString();
    }
    if (o instanceof com.arcadedb.database.Document d)
      return canon(d.toMap(false));
    if (o instanceof Result r)
      return canon(r.toMap());
    if (o instanceof com.arcadedb.database.Identifiable i)
      return canon(i.getRecord().asDocument().toMap(false));
    return o.toString();
  }

  static String rowCanon(Map<String, Object> m) {
    // a single-element row (RETURN n / SELECT FROM) collapses to the element
    return canon(m);
  }

  static List<String> emb(Database db, String lang, String q) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query(lang, q)) {
      while (rs.hasNext()) {
        Result r = rs.next();
        if (r.isElement() && (lang.equals("sql") || r.getPropertyNames().size() <= 1))
          out.add(canon(r.getElement().get().toMap(false)));
        else {
          Map<String, Object> m = new LinkedHashMap<>();
          for (String p : r.getPropertyNames())
            m.put(p, r.getProperty(p));
          out.add(canon(m));
        }
      }
    } catch (Exception e) {
      return List.of("ERR " + e);
    }
    return out;
  }

  static List<String> httpRows(String op, String lang, String q) {
    try {
      JsonObject body = new JsonObject();
      body.addProperty("language", lang);
      body.addProperty("command", q);
      HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/" + op + "/hunt")).header("Authorization", auth)
          .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body.toString())).build();
      HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString());
      if (resp.statusCode() != 200)
        return List.of("ERR HTTP " + resp.statusCode() + " " + resp.body().substring(0, Math.min(200, resp.body().length())));
      JsonObject o = JsonParser.parseString(resp.body()).getAsJsonObject();
      List<String> out = new ArrayList<>();
      for (JsonElement e : o.getAsJsonArray("result"))
        out.add(canon(json(e)));
      if (o.has("truncated") && o.get("truncated").getAsBoolean())
        out.add("TRUNCATED");
      return out;
    } catch (Exception e) {
      return List.of("ERR " + e);
    }
  }

  static Object json(JsonElement e) {
    if (e == null || e.isJsonNull())
      return null;
    if (e.isJsonPrimitive()) {
      JsonPrimitive p = e.getAsJsonPrimitive();
      if (p.isNumber())
        return new BigDecimal(p.getAsString());
      if (p.isBoolean())
        return p.getAsBoolean();
      return p.getAsString();
    }
    if (e.isJsonArray()) {
      List<Object> l = new ArrayList<>();
      for (JsonElement x : e.getAsJsonArray())
        l.add(json(x));
      return l;
    }
    Map<String, Object> m = new LinkedHashMap<>();
    for (var en : e.getAsJsonObject().entrySet())
      m.put(en.getKey(), json(en.getValue()));
    return m;
  }

  static List<String> pgRows(Connection c, String lang, String q) {
    List<String> out = new ArrayList<>();
    try (var st = c.createStatement(); var rs = st.executeQuery((lang.equals("sql") ? "" : "{cypher} ") + q)) {
      var md = rs.getMetaData();
      while (rs.next()) {
        Map<String, Object> m = new LinkedHashMap<>();
        for (int i = 1; i <= md.getColumnCount(); i++) {
          Object v = rs.getObject(i);
          if (v instanceof java.sql.Array a)
            v = Arrays.asList((Object[]) a.getArray());
          if (v instanceof org.postgresql.util.PGobject pgo && pgo.getValue() != null)
            v = json(JsonParser.parseString(pgo.getValue()));
          m.put(md.getColumnLabel(i), v);
        }
        if (m.containsKey("n") && m.size() == 1 && m.get("n") instanceof Map<?, ?> nm)
          out.add(canon(nm));
        else
          out.add(canon(m));
      }
    } catch (Exception e) {
      return List.of("ERR " + e);
    }
    return out;
  }

  static List<String> boltRows(Driver d, String q) {
    List<String> out = new ArrayList<>();
    try (Session s = d.session(SessionConfig.forDatabase("hunt"))) {
      for (var r : s.run(q).list()) {
        if (r.size() == 1 && (r.get(0).type().name().equals("NODE") || r.get(0).type().name().equals("RELATIONSHIP"))) {
          out.add(canon(r.get(0).asMap()));
          continue;
        }
        Map<String, Object> m = new LinkedHashMap<>();
        for (String k : r.keys())
          m.put(k, r.get(k).asObject());
        out.add(canon(m));
      }
    } catch (Exception e) {
      return List.of("ERR " + e);
    }
    return out;
  }
}
