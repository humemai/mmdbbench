import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class EmptyFilterVectorSearch {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE Doc");
    db.command("sql", "CREATE PROPERTY Doc.name STRING");
    db.command("sql", "CREATE PROPERTY Doc.tenant STRING");
    db.command("sql", "CREATE PROPERTY Doc.vector ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON Doc (vector) LSM_VECTOR METADATA { \"dimensions\": 2, \"similarity\": \"COSINE\" }");

    db.transaction(() -> {
      db.newDocument("Doc").set("name", "a1", "tenant", "a", "vector", new float[] { 0.9f, 0.1f }).save();
      db.newDocument("Doc").set("name", "a2", "tenant", "a", "vector", new float[] { 0.1f, 0.9f }).save();
      db.newDocument("Doc").set("name", "b1", "tenant", "b", "vector", new float[] { 0.8f, 0.2f }).save();
      db.newDocument("Doc").set("name", "b2", "tenant", "b", "vector", new float[] { 0.2f, 0.8f }).save();
    });

    float[] query = { 1.0f, 0.0f };
    for (String tenant : List.of("a", "b", "c")) {
      List<RID> ids = new ArrayList<>();
      db.query("sql", "SELECT FROM Doc WHERE tenant = ?", tenant).forEachRemaining(r -> ids.add(r.getIdentity().get()));
      System.out.println("tenant = '" + tenant + "' has " + ids.size() + " records");
      System.out.println("  filter: (SELECT @rid ...)  -> " + run(db, "(SELECT @rid FROM Doc WHERE tenant = :tenant)", query, tenant, ids));
      System.out.println("  filter: :ids (a RID list) -> " + run(db, ":ids", query, tenant, ids));
    }
    db.close();
  }

  static String run(Database db, String filter, float[] query, String tenant, List<RID> ids) {
    try {
      List<String> rows = new ArrayList<>();
      ResultSet rs = db.query("sql", "SELECT name, tenant FROM (SELECT expand(vectorNeighbors('Doc[vector]', :v, 3, { filter: "
          + filter + " })))", Map.of("v", query, "tenant", tenant, "ids", ids));
      while (rs.hasNext()) {
        Result r = rs.next();
        rows.add(r.getProperty("name") + "(tenant " + r.getProperty("tenant") + ")");
      }
      return rows.toString();
    } catch (Exception e) {
      return e.getClass().getSimpleName() + ": " + e.getMessage();
    }
  }
}
