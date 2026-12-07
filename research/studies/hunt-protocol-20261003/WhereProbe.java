import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Schema;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;
import com.google.gson.*;
import org.neo4j.driver.*;

import java.net.URI;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.util.*;

/** Parameters in WHERE / IN / LIMIT / SKIP, embedded and through each protocol. Prints the ids each one returns. */
public class WhereProbe {
  static String PW = UUID.randomUUID().toString();
  static HttpClient http = HttpClient.newHttpClient();
  static String auth = "Basic " + Base64.getEncoder().encodeToString(("root:" + PW).getBytes(StandardCharsets.UTF_8));
  static Gson gson = new Gson();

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
      var t = db.getSchema().createVertexType("P");
      t.createProperty("id", Type.INTEGER);
      t.createProperty("big", Type.LONG);
      t.createProperty("bigx", Type.LONG);
      t.createProperty("d", Type.DOUBLE);
      t.createProperty("dx", Type.DOUBLE);
      t.createProperty("s", Type.STRING);
      t.createProperty("sx", Type.STRING);
      t.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "id");
      t.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "bigx");
      t.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "dx");
      t.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "sx");
    });
    db.transaction(() -> {
      for (int i = 0; i < 20; i++) {
        long big = 9007199254740993L + i;
        double d = i / 10.0;
        db.newVertex("P").set("id", i).set("big", big).set("bigx", big).set("d", d).set("dx", d).set("s", "s" + i).set("sx", "s" + i)
            .set("ud", d).set("ubig", big).save();
      }
    });
    // each case: label, sql (named :x), cypher ($x), param as Java, JSON
    Object[][] cases = {
        { "eq long>2^53 (no index)", "big = :x", "n.big = $x", 9007199254740995L, "9007199254740995" },
        { "eq long>2^53 (index)", "bigx = :x", "n.bigx = $x", 9007199254740995L, "9007199254740995" },
        { "eq long>2^53 undeclared", "ubig = :x", "n.ubig = $x", 9007199254740995L, "9007199254740995" },
        { "eq double 0.3 (no index)", "d = :x", "n.d = $x", 0.3d, "0.3" },
        { "eq double 0.3 (index)", "dx = :x", "n.dx = $x", 0.3d, "0.3" },
        { "eq double 0.3 undeclared", "ud = :x", "n.ud = $x", 0.3d, "0.3" },
        { "range double (index)", "dx > :x", "n.dx > $x", 1.65d, "1.65" },
        { "range long (index)", "bigx >= :x", "n.bigx >= $x", 9007199254741010L, "9007199254741010" },
        { "eq string (index)", "sx = :x", "n.sx = $x", "s7", "\"s7\"" },
        { "IN int list (index)", "id IN :x", "n.id IN $x", List.of(3, 5, 7), "[3,5,7]" },
        { "IN double list (no index)", "d IN :x", "n.d IN $x", List.of(0.3d, 0.5d), "[0.3,0.5]" },
        { "IN double list (index)", "dx IN :x", "n.dx IN $x", List.of(0.3d, 0.5d), "[0.3,0.5]" },
        { "IN double list undeclared", "ud IN :x", "n.ud IN $x", List.of(0.3d, 0.5d), "[0.3,0.5]" },
        { "IN long list (index)", "bigx IN :x", "n.bigx IN $x", List.of(9007199254740995L, 9007199254740997L), "[9007199254740995,9007199254740997]" },
        { "IN string list (index)", "sx IN :x", "n.sx IN $x", List.of("s1", "s2"), "[\"s1\",\"s2\"]" },
    };
    try (Driver bolt = GraphDatabase.driver("bolt://127.0.0.1:7687", AuthTokens.basic("root", PW));
        Connection pg = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:5432/hunt?sslmode=disable", "root", PW)) {
      for (Object[] c : cases) {
        String sql = "SELECT id FROM P WHERE " + c[1] + " ORDER BY id";
        String sqlPos = sql.replace(":x", "?");
        String cy = "MATCH (n:P) WHERE " + c[2] + " RETURN n.id AS id ORDER BY id";
        Map<String, Object> pm = Map.of("x", c[3]);
        System.out.println("=== " + c[0] + "   param=" + c[4]);
        line("emb  sql named", ids(db, "sql", sql, pm));
        line("emb  sql posit", idsPos(db, sqlPos, c[3]));
        line("emb  cypher", ids(db, "opencypher", cy, pm));
        JsonObject p = new JsonObject();
        p.add("x", JsonParser.parseString((String) c[4]));
        line("http sql named", http("sql", sql, p));
        JsonArray pa = new JsonArray();
        pa.add(JsonParser.parseString((String) c[4]));
        line("http sql posarr", http("sql", sqlPos, pa));
        line("http cypher", http("opencypher", cy, p));
        line("pg   sql posit", pgIds(pg, sqlPos, c[3]));
        line("bolt cypher", boltIds(bolt, cy, c[3]));
      }
      System.out.println("=== LIMIT/SKIP as parameters");
      String sql = "SELECT id FROM P ORDER BY id SKIP :s LIMIT :l";
      String cy = "MATCH (n:P) RETURN n.id AS id ORDER BY id SKIP $s LIMIT $l";
      Map<String, Object> pm = Map.of("s", 3, "l", 4);
      line("emb  sql named", ids(db, "sql", sql, pm));
      line("emb  cypher", ids(db, "opencypher", cy, pm));
      line("http sql named", http("sql", sql, JsonParser.parseString("{\"s\":3,\"l\":4}")));
      line("http sql posmap", http("sql", "SELECT id FROM P ORDER BY id SKIP ? LIMIT ?", JsonParser.parseString("{\"0\":3,\"1\":4}")));
      line("http cypher", http("opencypher", cy, JsonParser.parseString("{\"s\":3,\"l\":4}")));
      try (PreparedStatement ps = pg.prepareStatement("SELECT id FROM P ORDER BY id SKIP ? LIMIT ?")) {
        ps.setInt(1, 3);
        ps.setInt(2, 4);
        List<Object> out = new ArrayList<>();
        try (var rs = ps.executeQuery()) {
          while (rs.next())
            out.add(rs.getObject(1));
        }
        line("pg   sql posit", out.toString());
      } catch (Exception e) {
        line("pg   sql posit", "ERR " + e.getMessage());
      }
      try (Session s = bolt.session(SessionConfig.forDatabase("hunt"))) {
        line("bolt cypher", s.run(cy, Map.of("s", 3L, "l", 4L)).list(r -> r.get("id").asObject()).toString());
      }
    } finally {
      server.stop();
    }
  }

  static void line(String k, String v) {
    System.out.println("  " + k + " : " + v);
  }

  static String ids(Database db, String lang, String q, Map<String, Object> p) {
    try (ResultSet rs = db.query(lang, q, p)) {
      List<Object> out = new ArrayList<>();
      rs.stream().forEach(r -> out.add(r.getProperty("id")));
      return out.toString();
    } catch (Exception e) {
      return "ERR " + e.getMessage();
    }
  }

  static String idsPos(Database db, String q, Object x) {
    try (ResultSet rs = db.query("sql", q, x)) {
      List<Object> out = new ArrayList<>();
      rs.stream().forEach(r -> out.add(r.getProperty("id")));
      return out.toString();
    } catch (Exception e) {
      return "ERR " + e.getMessage();
    }
  }

  static String http(String lang, String q, JsonElement params) {
    try {
      JsonObject body = new JsonObject();
      body.addProperty("language", lang);
      body.addProperty("command", q);
      body.add("params", params);
      HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/query/hunt")).header("Authorization", auth)
          .POST(HttpRequest.BodyPublishers.ofString(body.toString())).build();
      HttpResponse<String> r = http.send(req, HttpResponse.BodyHandlers.ofString());
      if (r.statusCode() != 200)
        return "ERR " + r.statusCode() + " " + r.body().substring(0, Math.min(200, r.body().length()));
      List<Object> out = new ArrayList<>();
      for (JsonElement e : JsonParser.parseString(r.body()).getAsJsonObject().getAsJsonArray("result"))
        out.add(e.getAsJsonObject().get("id"));
      return out.toString();
    } catch (Exception e) {
      return "ERR " + e;
    }
  }

  static String pgIds(Connection c, String q, Object x) {
    try (PreparedStatement ps = c.prepareStatement(q)) {
      if (x instanceof List<?> l) {
        Object first = l.get(0);
        String t = first instanceof Integer ? "int4" : first instanceof Long ? "int8" : first instanceof Double ? "float8" : "text";
        ps.setArray(1, c.createArrayOf(t, l.toArray()));
      } else
        ps.setObject(1, x);
      List<Object> out = new ArrayList<>();
      try (var rs = ps.executeQuery()) {
        while (rs.next())
          out.add(rs.getObject(1));
      }
      return out.toString();
    } catch (Exception e) {
      return "ERR " + e.getMessage();
    }
  }

  static String boltIds(Driver d, String q, Object x) {
    try (Session s = d.session(SessionConfig.forDatabase("hunt"))) {
      Object v = x;
      if (x instanceof List<?> l && !l.isEmpty() && l.get(0) instanceof Integer)
        v = l.stream().map(o -> ((Integer) o).longValue()).toList();
      return s.run(q, Map.of("x", v)).list(r -> r.get("id").asObject()).toString();
    } catch (Exception e) {
      return "ERR " + e.getMessage();
    }
  }
}
