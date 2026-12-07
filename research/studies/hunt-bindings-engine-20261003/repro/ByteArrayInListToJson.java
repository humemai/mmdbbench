import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.serializer.json.JSONArray;
import com.arcadedb.serializer.json.JSONObject;

import java.util.*;

public class ByteArrayInListToJson {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final byte[] bytes = { 1, 2 };

    System.out.println("the JSON classes, called directly:");
    System.out.println("  new JSONObject().put(\"v\", byte[] {1, 2})              = " + new JSONObject().put("v", bytes));
    System.out.println("  new JSONObject().put(\"v\", Map.of(\"k\", byte[] {1, 2})) = " + new JSONObject().put("v", Map.of("k", bytes)));
    System.out.println("  new JSONObject().put(\"v\", List.of(byte[] {1, 2}))     = " + new JSONObject().put("v", List.of(bytes)));
    System.out.println("  new JSONArray(List.of(byte[] {1, 2}))                 = " + new JSONArray(List.of(bytes)));
    System.out.println("  new JSONArray().put(byte[] {1, 2})                    = " + new JSONArray().put((Object) bytes));
    System.out.println("  new JSONArray().put(int[] {1, 2})                     = " + new JSONArray().put((Object) new int[] { 1, 2 }));

    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE Blob");
      db.transaction(() -> db.newDocument("Blob").set("top", bytes).set("in_list", new ArrayList<>(List.of(bytes)))
          .set("in_map", new HashMap<>(Map.of("k", bytes))).save());
      System.out.println("one stored record, read back by the engine's own serializers:");
      final Result row = db.query("sql", "SELECT FROM Blob").next();
      System.out.println("  getProperty(\"in_list\") is a List holding a byte[]: "
          + (row.<List<?>>getProperty("in_list").get(0) instanceof byte[] b ? Arrays.toString(b) : "no"));
      System.out.println("  record Result.toJSON()     = " + row.toJSON());
      System.out.println("  projection Result.toJSON() = " + db.query("sql", "SELECT top, in_list, in_map FROM Blob").next().toJSON());
    }
  }
}
