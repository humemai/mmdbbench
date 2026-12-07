import com.arcadedb.database.*;
import com.arcadedb.schema.Type;
import java.util.*;
public class FloatEq {
  public static void main(String[] a) {
    Database db = new DatabaseFactory(a[0] + "/db").create();
    db.transaction(() -> { var t = db.getSchema().createDocumentType("T"); t.createProperty("i", Type.INTEGER); t.createProperty("d", Type.DOUBLE); });
    db.transaction(() -> { db.newDocument("T").set("id", 2).set("i", 123456792).set("d", 3.1415927410125732).set("u", 123456792).save(); db.newDocument("T").set("id", 3).set("i", 7).set("u", 7).save(); });
    for (Object p : new Object[] { 1.23456792E8f, 1.23456792E8d, 123456792L, 7.0f, 7.0d }) {
      for (String q : new String[] { "SELECT id FROM T WHERE i = ?", "SELECT id FROM T WHERE u = ?" }) {
        List<Object> ids = new ArrayList<>();
        try (var rs = db.query("sql", q, p)) { rs.stream().forEach(r -> ids.add(r.getProperty("id"))); }
        System.out.println(q + " [" + p + " " + p.getClass().getSimpleName() + "] -> " + ids);
      }
    }
    db.drop();
  }
}
