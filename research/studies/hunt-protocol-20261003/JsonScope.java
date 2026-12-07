import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.serializer.json.JSONObject;

public class JsonScope {
  public static void main(String[] args) {
    System.out.println("JSONObject.get: " + new JSONObject("{\"x\":18446744073709551617,\"y\":123456789012345678901234567890}").toMap());
    DatabaseFactory f = new DatabaseFactory(args[0] + "/db");
    Database db = f.create();
    db.transaction(() -> db.getSchema().createDocumentType("T"));
    for (String q : new String[] { "INSERT INTO T CONTENT {\"id\": 1, \"x\": 18446744073709551617}", "INSERT INTO T SET id = 2, x = 18446744073709551617",
        "INSERT INTO T CONTENT {\"id\": 3, \"x\": 1.23456789012345678901234567890}" }) {
      try {
        db.transaction(() -> db.command("sql", q).close());
        System.out.println("ok: " + q);
      } catch (Exception e) {
        System.out.println("ERR " + q + " -> " + e.getMessage());
      }
    }
    try (ResultSet rs = db.query("sql", "SELECT FROM T ORDER BY id")) {
      rs.stream().forEach(r -> System.out.println(r.getProperty("id") + " x=" + r.getProperty("x") + " (" + (r.getProperty("x") == null ? null : r.getProperty("x").getClass().getSimpleName()) + ")"));
    }
    db.transaction(() -> {
      var d = db.newDocument("T");
      d.fromJSON(new JSONObject("{\"id\": 4, \"x\": 18446744073709551617}"));
      d.save();
    });
    try (ResultSet rs = db.query("sql", "SELECT FROM T WHERE id = 4")) {
      rs.stream().forEach(r -> System.out.println("fromJSON: x=" + r.getProperty("x")));
    }
    db.drop();
  }
}
