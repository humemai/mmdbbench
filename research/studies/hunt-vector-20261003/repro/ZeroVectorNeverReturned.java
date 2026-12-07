import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ZeroVectorNeverReturned {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    for (String similarity : List.of("EUCLIDEAN", "DOT_PRODUCT", "COSINE")) {
      String type = "P" + similarity.charAt(0);
      db.command("sql", "CREATE DOCUMENT TYPE " + type);
      db.command("sql", "CREATE PROPERTY " + type + ".name STRING");
      db.command("sql", "CREATE PROPERTY " + type + ".vector ARRAY_OF_FLOATS");
      db.command("sql", "CREATE INDEX ON " + type + " (vector) LSM_VECTOR METADATA { \"dimensions\": 2, \"similarity\": \"" + similarity + "\" }");
      db.transaction(() -> {
        db.newDocument(type).set("name", "origin", "vector", new float[] { 0f, 0f }).save();
        db.newDocument(type).set("name", "near", "vector", new float[] { 0.1f, 0.1f }).save();
        db.newDocument(type).set("name", "far", "vector", new float[] { 3f, 4f }).save();
        db.newDocument(type).set("name", "nan", "vector", new float[] { Float.NaN, 1f }).save();
        db.newDocument(type).set("name", "inf", "vector", new float[] { Float.POSITIVE_INFINITY, 1f }).save();
      });
      float[] query = { 0.01f, 0.01f };
      List<String> hits = new ArrayList<>();
      ResultSet rs = db.query("sql", "SELECT name, distance FROM (SELECT expand(vectorNeighbors('" + type + "[vector]', ?, 10)))", query);
      while (rs.hasNext()) {
        Result r = rs.next();
        hits.add(r.getProperty("name") + " " + r.getProperty("distance"));
      }
      System.out.println(similarity + ", 5 records, k = 10, query [0.01, 0.01]: " + hits);
    }
    db.close();
  }
}
