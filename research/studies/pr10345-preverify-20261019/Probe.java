// REMOVE WHEN: the HTTP begin isolationLevel observation is reported upstream and closed (or found to be fine).
import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.server.ArcadeDBServer;
import java.net.URI;
import java.net.http.*;
import java.util.*;

public class Probe {
  static final int PORT = 2490;
  static final String BASE = "http://localhost:" + PORT + "/api/v1/";
  static final HttpClient C = HttpClient.newHttpClient();
  static final String AUTH = "Basic " + Base64.getEncoder().encodeToString("root:isoprobe123".getBytes());
  static int expectedRows = 0;

  static HttpResponse<String> http(String path, String body, String session) throws Exception {
    HttpRequest.Builder b = HttpRequest.newBuilder(URI.create(BASE + path)).header("Authorization", AUTH)
        .header("Content-Type", "application/json");
    if (session != null) b.header("arcadedb-session-id", session);
    b.POST(body == null ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofString(body));
    return C.send(b.build(), HttpResponse.BodyHandlers.ofString());
  }
  static String q(String sql, String session) throws Exception {
    var r = http("command/iso", "{\"language\":\"sql\",\"command\":\"" + sql + "\"}", session);
    if (r.statusCode() != 200) throw new RuntimeException("HTTP " + r.statusCode() + " " + r.body() + " for " + sql);
    return r.body();
  }
  static void reset() throws Exception {
    q("DELETE FROM T", null);
    for (int i = 1; i <= 5; i++) q("INSERT INTO T SET id=" + i + ", v=1", null);
  }
  static String val(String s) { // v of id=1 or count
    var m = java.util.regex.Pattern.compile("\"(v|c)\":(\\d+)").matcher(s);
    if (!m.find()) throw new RuntimeException("no value in " + s);
    return m.group(2);
  }

  record Obs(String v1, String v2, String c1, String c2) {
    String verdict() { return (v1.equals(v2) ? "stable-record" : "record-changed") + "/" + (c1.equals(c2) ? "stable-count" : "count-changed"); }
  }

  static Obs httpObserve(String sessionId) throws Exception {
    String v1 = val(q("SELECT v FROM T WHERE id=1", sessionId));
    String c1 = val(q("SELECT count(*) as c FROM T", sessionId));
    q("UPDATE T SET v=99 WHERE id=1", null);
    q("INSERT INTO T SET id=100, v=0", null);
    String v2 = val(q("SELECT v FROM T WHERE id=1", sessionId));
    String c2 = val(q("SELECT count(*) as c FROM T", sessionId));
    return new Obs(v1, v2, c1, c2);
  }

  public static void main(String[] a) throws Exception {
    String root = a[0];
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, root);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, root + "/databases");
    cfg.setValue(GlobalConfiguration.HA_ENABLED, false);
    cfg.setValue(GlobalConfiguration.SERVER_HTTP_INCOMING_PORT, PORT);
    cfg.setValue(GlobalConfiguration.SERVER_HTTP_INCOMING_HOST, "0.0.0.0");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "isoprobe123");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    List<String> lines = new ArrayList<>();
    try {
      Database db = server.getOrCreateDatabase("iso");
      db.transaction(() -> { db.getSchema().createDocumentType("T"); });
      lines.add("db default isolation = " + db.getTransactionIsolationLevel());

      // HTTP matrix
      String[][] cases = {
        {"absent-no-body", null}, {"empty-obj", "{}"}, {"null", "{\"isolationLevel\":null}"},
        {"READ_COMMITTED", "{\"isolationLevel\":\"READ_COMMITTED\"}"},
        {"REPEATABLE_READ", "{\"isolationLevel\":\"REPEATABLE_READ\"}"},
        {"SERIALIZABLE", "{\"isolationLevel\":\"SERIALIZABLE\"}"},
        {"READ_UNCOMMITTED", "{\"isolationLevel\":\"READ_UNCOMMITTED\"}"},
        {"lowercase", "{\"isolationLevel\":\"repeatable_read\"}"},
        {"number-2", "{\"isolationLevel\":2}"},
        {"empty-string", "{\"isolationLevel\":\"\"}"},
        {"array", "{\"isolationLevel\":[\"REPEATABLE_READ\"]}"},
        {"wrong-key-isolation", "{\"isolation\":\"REPEATABLE_READ\"}"},
        {"wrong-key-case", "{\"IsolationLevel\":\"REPEATABLE_READ\"}"},
        {"trailing-space", "{\"isolationLevel\":\"REPEATABLE_READ \"}"},
        {"invalid-json", "{\"isolationLevel\":"},
      };
      int n = 0;
      for (String[] c : cases) {
        reset();
        var r = http("begin/iso", c[1], null);
        String sid = r.headers().firstValue("arcadedb-session-id").orElse(null);
        String res = "HTTP " + r.statusCode() + " body=" + r.body().replace("\n", " ") + " sid=" + (sid != null);
        if (sid != null) {
          Obs o = httpObserve(sid);
          res += " | v " + o.v1 + "->" + o.v2 + ", count " + o.c1 + "->" + o.c2 + " => " + o.verdict();
          var cr = http("commit/iso", null, sid);
          res += " | commit " + cr.statusCode();
        }
        lines.add(String.format("HTTP %-22s %s", c[0], res));
        n++;
      }

      // Embedded reference
      for (Database.TRANSACTION_ISOLATION_LEVEL lv : new Database.TRANSACTION_ISOLATION_LEVEL[] {null,
          Database.TRANSACTION_ISOLATION_LEVEL.READ_COMMITTED, Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ}) {
        reset();
        if (lv == null) db.begin(); else db.begin(lv);
        String v1 = String.valueOf((Object) db.query("sql", "SELECT v FROM T WHERE id=1").next().getProperty("v"));
        String c1 = String.valueOf((Object) db.query("sql", "SELECT count(*) as c FROM T").next().getProperty("c"));
        Thread t = new Thread(() -> {
          db.transaction(() -> { db.command("sql", "UPDATE T SET v=99 WHERE id=1"); db.command("sql", "INSERT INTO T SET id=100, v=0"); });
        });
        t.start(); t.join();
        String v2 = String.valueOf((Object) db.query("sql", "SELECT v FROM T WHERE id=1").next().getProperty("v"));
        String c2 = String.valueOf((Object) db.query("sql", "SELECT count(*) as c FROM T").next().getProperty("c"));
        String eff = ((com.arcadedb.database.DatabaseInternal) db).getTransaction().getIsolationLevel().toString();
        db.commit();
        lines.add(String.format("EMBEDDED %-18s effective=%s | v %s->%s, count %s->%s => %s", lv, eff, v1, v2, c1, c2,
            new Obs(v1, v2, c1, c2).verdict()));
      }
      if (lines.size() != 1 + cases.length + 3) throw new RuntimeException("incomplete output " + lines.size());
    } finally {
      server.stop();
    }
    lines.forEach(System.out::println);
  }
}
