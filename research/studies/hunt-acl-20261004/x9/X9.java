import java.util.*;
public class X9 {
  public static void main(String[] a) throws Exception {
    H.start(a[0], null);
    H.serverCmd("root", H.ROOTPW, "create database acl");
    H.serverCmd("root", H.ROOTPW, "create database other");
    for (String st : new String[] { "CREATE VERTEX TYPE Pub", "CREATE VERTEX TYPE Sec", "INSERT INTO Sec SET code = 'SECRET1'", "INSERT INTO Pub SET name='p'" }) H.rootCmd("acl", "sql", st);
    H.rootCmd("other", "sql", "CREATE DOCUMENT TYPE O"); H.rootCmd("other", "sql", "INSERT INTO O SET secret='OTHERDB'");
    String full = "[\"createRecord\",\"readRecord\",\"updateRecord\",\"deleteRecord\"]";
    H.groupAndUser("acl", "nosec", "[]", "{\"*\":{\"access\":" + full + "},\"Sec\":{\"access\":[]}}");
    H.http("root", H.ROOTPW, "POST", "/api/v1/server/users", "{\"name\":\"nodb\",\"password\":\"pw-nodb-123456\"}");
    String[][] routes = {
      {"GET","/api/v1/databases",null}, {"GET","/api/v1/exists/other",null}, {"GET","/api/v1/exists/acl",null}, {"GET","/api/v1/progress/other",null}, {"GET","/api/v1/progress/acl",null},
      {"GET","/api/v1/sessions",null}, {"GET","/api/v1/server",null}, {"GET","/api/v1/server?mode=default",null}, {"GET","/api/v1/server?mode=cluster",null},
      {"GET","/api/v1/server/api-tokens",null}, {"GET","/api/v1/server/users",null}, {"GET","/api/v1/server/groups",null}, {"GET","/api/v1/server/groups?database=acl",null},
      {"GET","/api/v1/server/support",null}, {"GET","/api/v1/server/support/peers",null}, {"GET","/api/v1/server/support/issues",null}, {"GET","/api/v1/server/support/connect",null},
      {"POST","/api/v1/server/support/preview","{}"}, {"POST","/api/v1/server/support/bundle","{}"}, {"POST","/api/v1/server/support/peer-query","{}"},
      {"GET","/api/v1/openapi.json",null}, {"GET","/api/v1/docs",null}, {"GET","/api/v1/ready",null}, {"GET","/api/v1/health",null},
      {"POST","/api/v1/query/other","{\"language\":\"sql\",\"command\":\"select from O\"}"}, {"POST","/api/v1/command/other","{\"language\":\"sql\",\"command\":\"select from O\"}"},
      {"GET","/api/v1/query/other/sql/select%20from%20O",null}, {"GET","/api/v1/query/acl/sql/select%20from%20Sec",null},
      {"POST","/api/v1/begin/other",null}, {"POST","/api/v1/batch/other","{\"@type\":\"vertex\",\"@class\":\"O\"}\n"},
      {"POST","/api/v1/vector/other/search","{\"indexName\":\"x\",\"queryVector\":[1],\"k\":1}"},
      {"GET","/api/v1/ts/other/latest?type=x",null}, {"GET","/api/v1/ts/other/grafana/metadata",null}, {"GET","/api/v1/ts/other/prom/api/v1/labels",null},
      {"POST","/api/v1/ts/other/query","{\"type\":\"x\"}"},
      {"GET","/api/v1/ai/config",null}, {"POST","/api/v1/ai/activate","{}"}, {"GET","/api/v1/ai/chats",null}, {"POST","/api/v1/ai/analyze-profiler","{}"},
      {"POST","/api/v1/server","{\"command\":\"list databases\"}"}, {"POST","/api/v1/server","{\"command\":\"create database zz\"}"}, {"POST","/api/v1/server","{\"command\":\"drop database other\"}"},
      {"POST","/api/v1/server","{\"command\":\"set server setting arcadedb.server.name x\"}"}, {"POST","/api/v1/server","{\"command\":\"get server events\"}"},
      {"POST","/api/v1/server","{\"command\":\"profiler start\"}"}, {"POST","/api/v1/server","{\"command\":\"shutdown\"}"},
      {"POST","/api/v1/server","{\"command\":\"close database other\"}"}, {"POST","/api/v1/server","{\"command\":\"open database other\"}"},
      {"POST","/api/v1/server","{\"command\":\"backup database other\"}"}, {"POST","/api/v1/server","{\"command\":\"restore database x file:///tmp/none\"}"},
      {"POST","/api/v1/server","{\"command\":\"import database url\"}"},
      {"GET","/",null}, {"GET","/index.html",null},
      {"GET","/api/v1/ts/other/prom/api/v1/query?query=up",null},
    };
    for (String who : new String[] {"anon", "nosec", "nodb"}) {
      System.out.println("=== " + who);
      for (String[] r : routes) {
        String[] res = who.equals("anon") ? H.http(null, null, r[0], r[1], r[2]) : H.http(who, H.pw(who), r[0], r[1], r[2]);
        System.out.println(who + " " + r[0] + " " + r[1] + (r[2] != null ? " " + H.cut(r[2], 50) : "") + " -> " + res[0] + " " + H.cut(res[1].replaceAll("\"requestId\":\"[^\"]*\",", ""), 140));
      }
    }
    H.server.stop();
  }
}
