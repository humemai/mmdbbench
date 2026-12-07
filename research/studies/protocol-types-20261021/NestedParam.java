// REMOVE WHEN: the protocol type differential of 2026-10-21 is read (issue-http-nested-array-params.md). java NestedParam.java DIR: the HTTP command handler parses a request with
// JSONObject.toMap(true) (PostCommandHandler); this program does the same for params holding nested lists and runs the statements the handler would, next to the same list as a literal and from Java.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.serializer.json.JSONObject;
import java.util.*;

public class NestedParam {
  public static void main(String[] a) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    DatabaseFactory f = new DatabaseFactory(a[0] + "/np"); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE D");
    db.command("sql", "CREATE PROPERTY D.m MAP");
    db.command("sql", "CREATE PROPERTY D.ll LIST");
    db.command("sql", "CREATE PROPERTY D.md MAP");
    Map<String, Object> req = new JSONObject("{\"params\":{\"m\":{\"a\":[1,2]},\"ll\":[[1,2],[3]],\"md\":{\"a\":[1.5,2.5]}}}").toMap(true);   // as PostCommandHandler line 214
    @SuppressWarnings("unchecked") Map<String, Object> params = (Map<String, Object>) req.get("params");
    db.transaction(() -> {
      db.command("sql", "INSERT INTO D SET k = 'param', m = :m, ll = :ll, md = :md", params);
      db.command("sql", "INSERT INTO D SET k = 'literal', m = {\"a\": [1, 2]}, ll = [[1, 2], [3]], md = {\"a\": [1.5, 2.5]}");
      db.newDocument("D").set("k", "java").set("m", Map.of("a", List.of(1, 2))).set("ll", List.of(List.of(1, 2), List.of(3))).set("md", Map.of("a", List.of(1.5, 2.5))).save();
    });
    db.close(); Database rd = new DatabaseFactory(a[0] + "/np").open();
    try (ResultSet rs = rd.query("sql", "SELECT FROM D ORDER BY k")) {
      while (rs.hasNext()) { Result r = rs.next(); Object in = ((Map<?, ?>) r.getProperty("m")).get("a"); Object inner = ((List<?>) r.getProperty("ll")).get(0);
        System.out.println("RESULT stored " + r.getProperty("k") + " | m.a is " + in.getClass().getSimpleName() + " | ll[0] is " + inner.getClass().getSimpleName() + " | md.a is " + ((Map<?, ?>) r.getProperty("md")).get("a").getClass().getSimpleName() + " | json " + r.toJSON().toString().replaceAll("\"@[^,}]*,?", "")); }
    }
    String[][] qs = {
      {"sql", "SELECT k FROM D WHERE m.a = [1, 2] ORDER BY k"},
      {"sql", "SELECT k FROM D WHERE ll[0] = [1, 2] ORDER BY k"},
      {"sql", "SELECT k FROM D WHERE m.a CONTAINS 2 ORDER BY k"},
      {"sql", "SELECT k FROM D WHERE m.a.size() = 2 ORDER BY k"},
      {"sql", "SELECT k FROM D WHERE m.a[1] = 2 ORDER BY k"},
      {"sql", "SELECT k FROM D WHERE ll[0].size() = 2 ORDER BY k"},
      {"sql", "SELECT k, m.a AS x FROM D WHERE m.a.type() = 'LIST' ORDER BY k"},
      {"sql", "SELECT count(*) AS c FROM D GROUP BY m"}};
    for (String[] q : qs) {
      List<String> out = new ArrayList<>();
      try (ResultSet rs = rd.query(q[0], q[1])) {
        while (rs.hasNext()) { Result r = rs.next(); out.add(String.valueOf(r.hasProperty("k") ? r.<Object>getProperty("k") : r.<Object>getProperty("c"))); }
      } catch (Exception e) { out.add("ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]); }
      System.out.println("RESULT " + q[0] + " | " + q[1] + " | " + out);
    }
    rd.drop(); System.exit(0);
  }
}
