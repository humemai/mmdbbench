import java.util.*;
public class X3 {
  static void show(String label, String[] r) { System.out.println(label + " -> " + r[0] + " " + H.cut(r[1].replaceAll("\"requestId\":\"[^\"]*\",", ""), 260)); }
  public static void main(String[] a) throws Exception {
    H.start(a[0], null);
    String[] r = H.serverCmd("root", H.ROOTPW, "create database acl"); System.out.println("create db " + r[0] + " " + r[1]);
    for (String s : new String[] { "CREATE VERTEX TYPE Pub", "CREATE VERTEX TYPE Sec", "CREATE EDGE TYPE E", "CREATE EDGE TYPE SE",
        "INSERT INTO Pub SET name = 'p1'", "INSERT INTO Sec SET code = 'SECRET1'" }) {
      r = H.rootCmd("acl", "sql", s); if (!r[0].equals("200")) System.out.println("SETUP FAIL " + s + " " + r[0] + " " + H.cut(r[1], 200));
    }
    String all = "[\"createRecord\",\"readRecord\",\"updateRecord\",\"deleteRecord\"]";
    H.groupAndUser("acl", "nosec", "[]", "{\"*\":{\"access\":" + all + "},\"Sec\":{\"access\":[]},\"SE\":{\"access\":[]}}");
    H.groupAndUser("acl", "ro", "[]", "{\"*\":{\"access\":[\"readRecord\"]}}");
    H.groupAndUser("acl", "nocreate", "[]", "{\"*\":{\"access\":[\"readRecord\",\"updateRecord\",\"deleteRecord\"]}}");
    String nd = "application/x-ndjson";
    String[][] bodies = {
      {"vertex Sec", "{\"@type\":\"vertex\",\"@class\":\"Sec\",\"@id\":\"t1\",\"code\":\"BATCH1\"}\n"},
      {"vertex Pub", "{\"@type\":\"vertex\",\"@class\":\"Pub\",\"@id\":\"t1\",\"name\":\"BATCHP\"}\n"},
      {"edge Pub->Sec existing", "{\"@type\":\"edge\",\"@class\":\"SE\",\"@from\":\"#1:0\",\"@to\":\"#2:0\"}\n"},
      {"edge Pub->Pub existing", "{\"@type\":\"edge\",\"@class\":\"E\",\"@from\":\"#1:0\",\"@to\":\"#1:0\"}\n"},
    };
    for (String u : new String[] {"nosec", "ro", "nocreate"}) {
      for (String[] b : bodies) {
        show(u + " batch " + b[0], H.http(u, H.pw(u), "POST", "/api/v1/batch/acl", b[1]));
      }
    }
    r = H.rootCmd("acl", "sql", "SELECT count(*) AS n, (SELECT count(*) FROM Sec) AS sec, (SELECT count(*) FROM E) AS e, (SELECT count(*) FROM SE) AS se FROM Pub");
    System.out.println("root after: " + H.cut(r[1], 300));
    r = H.rootCmd("acl", "sql", "SELECT code FROM Sec"); System.out.println("root Sec: " + H.cut(r[1], 300));
    r = H.rootCmd("acl", "sql", "SELECT name FROM Pub"); System.out.println("root Pub: " + H.cut(r[1], 300));
    H.server.stop();
  }
}
