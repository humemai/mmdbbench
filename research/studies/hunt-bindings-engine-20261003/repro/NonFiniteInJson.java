import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.serializer.json.JSONArray;
import com.arcadedb.serializer.json.JSONObject;

import java.util.*;

public class NonFiniteInJson {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final double nan = Double.NaN, inf = Double.POSITIVE_INFINITY;
    final List<Object> list = new ArrayList<>(List.of(1.0, nan, inf, 4.0));

    System.out.println("the JSON classes, called directly:");
    System.out.println("  new JSONObject().put(\"v\", NaN)                    = " + new JSONObject().put("v", nan));
    System.out.println("  new JSONObject().put(\"v\", (Object) [1.0, NaN, Inf, 4.0]) = " + new JSONObject().put("v", (Object) list));
    System.out.println("  new JSONObject(Map.of(\"v\", [1.0, NaN, Inf, 4.0]))  = " + new JSONObject(Map.of("v", list)));
    System.out.println("  new JSONObject().put(\"v\", float[] {1, NaN, Inf})   = "
        + new JSONObject().put("v", new float[] { 1f, Float.NaN, Float.POSITIVE_INFINITY }));
    System.out.println("  new JSONArray().put((Number) NaN)                 = " + new JSONArray().put((Number) nan));
    System.out.println("  new JSONArray().put((Object) NaN)                 = " + new JSONArray().put((Object) nan));
    System.out.println("  new JSONArray(List.of(1.0, NaN, Inf, 4.0))        = " + new JSONArray(list));

    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE Sample");
      db.transaction(() -> db.newDocument("Sample").set("alone", nan).set("big", inf).set("readings", list)
          .set("by_name", new HashMap<>(Map.of("a", nan, "b", 2.0))).set("nested", new HashMap<>(Map.of("vals", list))).save());
      System.out.println("one stored record, read back by the engine's own serializers:");
      final Result row = db.query("sql", "SELECT FROM Sample").next();
      System.out.println("  getProperty(\"readings\") = " + row.getProperty("readings") + ", getProperty(\"alone\") = " + row.getProperty("alone"));
      System.out.println("  record Result.toJSON()      = " + row.toJSON());
      final Result projected = db.query("sql", "SELECT alone, readings, by_name, nested FROM Sample").next();
      System.out.println("  projection Result.toJSON()  = " + projected.toJSON());
    }
  }
}
