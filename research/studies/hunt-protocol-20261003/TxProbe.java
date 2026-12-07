import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Schema;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;
import com.google.gson.JsonObject;
import org.neo4j.driver.*;

import java.net.URI;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.DriverManager;
import java.util.*;

/** Transactions and errors embedded and through HTTP sessions, Postgres, and Bolt. */
public class TxProbe {
  static String PW = UUID.randomUUID().toString();
  static HttpClient http = HttpClient.newBuilder().connectTimeout(java.time.Duration.ofSeconds(10)).build();
  static String auth = "Basic " + Base64.getEncoder().encodeToString(("root:" + PW).getBytes(StandardCharsets.UTF_8));
  static Database db;

  public static void main(String[] args) throws Exception {
    Thread.setDefaultUncaughtExceptionHandler((t, e) -> {
      e.printStackTrace();
      System.exit(1);
    });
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
    db = server.getOrCreateDatabase("hunt");
    db.transaction(() -> {
      var t = db.getSchema().createVertexType("U");
      t.createProperty("k", Type.STRING);
      t.createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "k");
    });
    db.transaction(() -> db.newVertex("U").set("k", "dup").set("tag", "seed").save());

    // ---------- embedded
    System.out.println("=== embedded");
    tryRun("begin; insert a1; insert dup (unique); commit", () -> {
      db.begin();
      db.command("sql", "INSERT INTO U SET k = 'a1', tag = 'emb1'").close();
      try {
        db.command("sql", "INSERT INTO U SET k = 'dup', tag = 'emb1'").close();
        System.out.println("    dup insert: no error yet");
      } catch (Exception e) {
        System.out.println("    dup insert: " + e.getClass().getSimpleName());
      }
      try {
        db.commit();
        System.out.println("    commit: ok");
      } catch (Exception e) {
        System.out.println("    commit: " + e.getClass().getSimpleName());
      }
    });
    System.out.println("    persisted tag=emb1: " + tags("emb1"));
    tryRun("begin; insert a2; syntax error; commit", () -> {
      db.begin();
      db.command("sql", "INSERT INTO U SET k = 'a2', tag = 'emb2'").close();
      try {
        db.command("sql", "INSERTT INTO U").close();
      } catch (Exception e) {
        System.out.println("    syntax error: " + e.getClass().getSimpleName() + " tx active=" + db.isTransactionActive());
      }
      try {
        db.commit();
        System.out.println("    commit: ok");
      } catch (Exception e) {
        System.out.println("    commit: " + e.getClass().getSimpleName());
      }
    });
    System.out.println("    persisted tag=emb2: " + tags("emb2"));
    tryRun("begin; insert a3; cypher error (division by zero); commit", () -> {
      db.begin();
      db.command("sql", "INSERT INTO U SET k = 'a3', tag = 'emb3'").close();
      try {
        db.command("opencypher", "RETURN 1/0 AS x").close();
        System.out.println("    1/0: no error");
      } catch (Exception e) {
        System.out.println("    1/0: " + e.getClass().getSimpleName() + " tx active=" + db.isTransactionActive());
      }
      try {
        db.commit();
        System.out.println("    commit: ok");
      } catch (Exception e) {
        System.out.println("    commit: " + e.getClass().getSimpleName());
      }
    });
    System.out.println("    persisted tag=emb3: " + tags("emb3"));

    // ---------- HTTP sessions
    System.out.println("=== http");
    {
      String sid = begin();
      System.out.println("  session=" + (sid != null));
      System.out.println("  insert h1 in session: " + post("command", "INSERT INTO U SET k = 'h1', tag = 'http1'", sid));
      System.out.println("  visible outside before commit: " + tags("http1"));
      System.out.println("  insert dup in session: " + post("command", "INSERT INTO U SET k = 'dup', tag = 'http1'", sid));
      System.out.println("  commit: " + postRaw("commit", sid));
      System.out.println("  persisted tag=http1: " + tags("http1"));
      sid = begin();
      System.out.println("  insert h2 in session: " + post("command", "INSERT INTO U SET k = 'h2', tag = 'http2'", sid));
      System.out.println("  syntax error in session: " + post("command", "INSERTT INTO U", sid));
      System.out.println("  query in same session after error: " + post("query", "SELECT count(*) AS c FROM U WHERE tag = 'http2'", sid));
      System.out.println("  commit: " + postRaw("commit", sid));
      System.out.println("  persisted tag=http2: " + tags("http2"));
      sid = begin();
      System.out.println("  insert h3 in session: " + post("command", "INSERT INTO U SET k = 'h3', tag = 'http3'", sid));
      System.out.println("  rollback: " + postRaw("rollback", sid));
      System.out.println("  persisted tag=http3: " + tags("http3"));
      System.out.println("  autocommit dup: " + post("command", "INSERT INTO U SET k = 'dup', tag = 'http4'", null));
      System.out.println("  persisted tag=http4: " + tags("http4"));
      System.out.println("  sqlscript insert h5 then dup: " + post2("sqlscript", "INSERT INTO U SET k = 'h5', tag = 'http5'; INSERT INTO U SET k = 'dup', tag = 'http5';"));
      System.out.println("  persisted tag=http5: " + tags("http5"));
      sid = begin();
      System.out.println("  cypher create h6 in session: " + post2c("CREATE (:U {k: 'h6', tag: 'http6'})", sid));
      System.out.println("  cypher 1/0 in session: " + post2c("RETURN 1/0 AS x", sid));
      System.out.println("  commit: " + postRaw("commit", sid));
      System.out.println("  persisted tag=http6: " + tags("http6"));
    }

    // ---------- Postgres
    System.out.println("=== postgres");
    try (Connection c = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:5432/hunt?sslmode=disable", "root", PW)) {
      c.setAutoCommit(false);
      exec(c, "INSERT INTO U SET k = 'p1', tag = 'pg1'");
      System.out.println("  visible outside before commit: " + tags("pg1"));
      exec(c, "INSERT INTO U SET k = 'dup', tag = 'pg1'");
      try {
        c.commit();
        System.out.println("  commit: ok");
      } catch (Exception e) {
        System.out.println("  commit: " + e.getMessage());
      }
      System.out.println("  persisted tag=pg1: " + tags("pg1"));
      exec(c, "INSERT INTO U SET k = 'p2', tag = 'pg2'");
      exec(c, "INSERTT INTO U");
      exec(c, "SELECT count(*) AS c FROM U WHERE tag = 'pg2'");
      try {
        c.commit();
        System.out.println("  commit: ok");
      } catch (Exception e) {
        System.out.println("  commit: " + e.getMessage());
      }
      System.out.println("  persisted tag=pg2: " + tags("pg2"));
      exec(c, "INSERT INTO U SET k = 'p3', tag = 'pg3'");
      c.rollback();
      System.out.println("  rollback; persisted tag=pg3: " + tags("pg3"));
      c.setAutoCommit(true);
      exec(c, "INSERT INTO U SET k = 'dup', tag = 'pg4'");
      System.out.println("  persisted tag=pg4: " + tags("pg4"));
      exec(c, "INSERTT INTO U");
      exec(c, "SELECT 1 AS one");
      c.setAutoCommit(false);
      exec(c, "{cypher} CREATE (:U {k: 'p5', tag: 'pg5'})");
      exec(c, "{cypher} RETURN 1/0 AS x");
      try {
        c.commit();
        System.out.println("  commit: ok");
      } catch (Exception e) {
        System.out.println("  commit: " + e.getMessage());
      }
      System.out.println("  persisted tag=pg5: " + tags("pg5"));
    }

    // ---------- Bolt
    System.out.println("=== bolt");
    try (Driver d = GraphDatabase.driver("bolt://127.0.0.1:7687", AuthTokens.basic("root", PW));
        Session s = d.session(SessionConfig.forDatabase("hunt"))) {
      try (Transaction tx = s.beginTransaction()) {
        tx.run("CREATE (:U {k: 'b1', tag: 'bolt1'})").consume();
        System.out.println("  visible outside before commit: " + tags("bolt1"));
        try {
          tx.run("CREATE (:U {k: 'dup', tag: 'bolt1'})").consume();
          System.out.println("  dup create: no error");
        } catch (Exception e) {
          System.out.println("  dup create: " + e.getMessage());
        }
        try {
          tx.commit();
          System.out.println("  commit: ok");
        } catch (Exception e) {
          System.out.println("  commit: " + e.getMessage());
        }
      } catch (Exception e) {
        System.out.println("  tx: " + e.getMessage());
      }
      System.out.println("  persisted tag=bolt1: " + tags("bolt1"));
      try (Transaction tx = s.beginTransaction()) {
        tx.run("CREATE (:U {k: 'b2', tag: 'bolt2'})").consume();
        try {
          tx.run("CREAT (:U)").consume();
        } catch (Exception e) {
          System.out.println("  syntax error: " + e.getMessage().substring(0, Math.min(100, e.getMessage().length())));
        }
        try {
          tx.commit();
          System.out.println("  commit: ok");
        } catch (Exception e) {
          System.out.println("  commit: " + e.getMessage());
        }
      } catch (Exception e) {
        System.out.println("  tx: " + e.getMessage());
      }
      System.out.println("  persisted tag=bolt2: " + tags("bolt2"));
      try (Transaction tx = s.beginTransaction()) {
        tx.run("CREATE (:U {k: 'b3', tag: 'bolt3'})").consume();
        tx.rollback();
      }
      System.out.println("  rollback; persisted tag=bolt3: " + tags("bolt3"));
      try {
        s.run("CREATE (:U {k: 'dup', tag: 'bolt4'})").consume();
        System.out.println("  autocommit dup: no error");
      } catch (Exception e) {
        System.out.println("  autocommit dup: " + e.getMessage().substring(0, Math.min(120, e.getMessage().length())));
      }
      System.out.println("  persisted tag=bolt4: " + tags("bolt4"));
      try {
        s.run("CREAT (x)").consume();
      } catch (Exception e) {
        System.out.println("  autocommit syntax error: " + e.getClass().getSimpleName());
      }
      System.out.println("  session usable after: " + s.run("RETURN 1 AS one").single().get("one"));
      try (Transaction tx = s.beginTransaction()) {
        tx.run("CREATE (:U {k: 'b5', tag: 'bolt5'})").consume();
        try {
          tx.run("RETURN 1/0 AS x").consume();
          System.out.println("  1/0: no error");
        } catch (Exception e) {
          System.out.println("  1/0: " + e.getMessage());
        }
        try {
          tx.commit();
          System.out.println("  commit: ok");
        } catch (Exception e) {
          System.out.println("  commit: " + e.getMessage());
        }
      } catch (Exception e) {
        System.out.println("  tx: " + e.getMessage());
      }
      System.out.println("  persisted tag=bolt5: " + tags("bolt5"));
    }
    server.stop();
    System.exit(0);
  }

  interface R {
    void run() throws Exception;
  }

  static void tryRun(String label, R r) {
    System.out.println("  " + label);
    try {
      r.run();
    } catch (Exception e) {
      System.out.println("    ERR " + e);
    }
    if (db.isTransactionActive())
      db.rollback();
  }

  static List<String> tags(String tag) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "SELECT k FROM U WHERE tag = ? ORDER BY k", tag)) {
      rs.stream().forEach(r -> out.add(r.getProperty("k")));
    }
    return out;
  }

  static void exec(Connection c, String sql) {
    try (var st = c.createStatement()) {
      st.execute(sql);
      System.out.println("  " + sql + " -> ok");
    } catch (Exception e) {
      System.out.println("  " + sql + " -> " + e.getMessage().substring(0, Math.min(140, e.getMessage().length())));
    }
  }

  static String begin() throws Exception {
    HttpResponse<String> r = http.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/begin/hunt")).header("Authorization", auth)
        .POST(HttpRequest.BodyPublishers.noBody()).build(), HttpResponse.BodyHandlers.ofString());
    return r.headers().firstValue("arcadedb-session-id").orElse(null);
  }

  static String postRaw(String op, String sid) throws Exception {
    var b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/" + op + "/hunt")).header("Authorization", auth)
        .POST(HttpRequest.BodyPublishers.noBody());
    if (sid != null)
      b.header("arcadedb-session-id", sid);
    HttpResponse<String> r = http.send(b.build(), HttpResponse.BodyHandlers.ofString());
    return r.statusCode() + " " + r.body().substring(0, Math.min(160, r.body().length()));
  }

  static String post(String op, String cmd, String sid) throws Exception {
    return postL(op, "sql", cmd, sid);
  }

  static String post2(String lang, String cmd) throws Exception {
    return postL("command", lang, cmd, null);
  }

  static String post2c(String cmd, String sid) throws Exception {
    return postL("command", "opencypher", cmd, sid);
  }

  static String postL(String op, String lang, String cmd, String sid) throws Exception {
    JsonObject o = new JsonObject();
    o.addProperty("language", lang);
    o.addProperty("command", cmd);
    var b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:2480/api/v1/" + op + "/hunt")).header("Authorization", auth)
        .POST(HttpRequest.BodyPublishers.ofString(o.toString()));
    if (sid != null)
      b.header("arcadedb-session-id", sid);
    HttpResponse<String> r = http.send(b.build(), HttpResponse.BodyHandlers.ofString());
    String b2 = r.body().replaceAll("\"requestId\":\"[^\"]*\",?", "");
    return r.statusCode() + " " + b2.substring(0, Math.min(170, b2.length()));
  }
}
