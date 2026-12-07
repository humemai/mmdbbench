import java.util.*;
import com.arcadedb.serializer.json.*;
public class X10 {
  public static void main(String[] a) throws Exception {
    H.start(a[0], null);
    H.serverCmd("root", H.ROOTPW, "create database acl");
    H.http("root", H.ROOTPW, "POST", "/api/v1/server/users", "{\"name\":\"nodb\",\"password\":\"pw-nodb-123456\"}");
    for (String who : new String[] {"root", "nodb"}) {
      String[] r = H.http(who, who.equals("root") ? H.ROOTPW : "pw-nodb-123456", "GET", "/api/v1/server", null);
      JSONObject j = new JSONObject(r[1]);
      JSONArray s = j.getJSONArray("settings");
      System.out.println("== " + who + " settings=" + s.length());
      for (int i = 0; i < s.length(); i++) {
        JSONObject e = s.getJSONObject(i);
        String k = e.getString("key").toLowerCase();
        if (k.contains("password") || k.contains("secret") || k.contains("token") || k.contains("key") && !k.contains("keys") || k.contains("rootpath") || k.contains("directory") || k.contains("ssl") || k.contains("url") || k.contains("user"))
          System.out.println("  " + e.getString("key") + " = " + H.cut(String.valueOf(e.get("value")), 80));
      }
    }
    H.server.stop();
  }
}
