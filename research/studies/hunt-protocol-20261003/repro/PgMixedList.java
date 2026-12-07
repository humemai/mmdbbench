import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.DocumentType;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.Statement;
import java.util.Arrays;
import java.util.List;

public class PgMixedList {
  public static void main(String[] args) throws Exception {
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "repro-password");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    cfg.setValue(GlobalConfiguration.SERVER_PLUGINS, "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version") + ", pgjdbc " + org.postgresql.util.DriverInfo.DRIVER_VERSION);
    Database db = server.getOrCreateDatabase("repro");
    db.transaction(() -> {
      DocumentType t = db.getSchema().createDocumentType("T");
      t.createProperty("id", Type.INTEGER);
      t.createProperty("lst", Type.LIST);
    });
    db.transaction(() -> {
      db.newDocument("T").set("id", 1).set("lst", List.of(1, 2.5)).save();
      db.newDocument("T").set("id", 2).set("lst", List.of(1, 3000000000L)).save();
      db.newDocument("T").set("id", 3).set("lst", List.of(1, "a")).save();
    });
    try (Connection c = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:5432/repro?sslmode=disable", "root", "repro-password");
        Statement st = c.createStatement()) {
      for (int id = 1; id <= 3; id++) {
        try (ResultSet rs = db.query("sql", "SELECT lst FROM T WHERE id = ?", id)) {
          System.out.println("embedded  id=" + id + ": " + rs.next().getProperty("lst"));
        }
        try (java.sql.ResultSet rs = st.executeQuery("SELECT lst FROM T WHERE id = " + id)) {
          rs.next();
          String text = rs.getString(1);
          String array;
          try {
            array = Arrays.toString((Object[]) rs.getArray(1).getArray());
          } catch (Exception e) {
            array = e.toString();
          }
          System.out.println("postgres  id=" + id + ": column type " + rs.getMetaData().getColumnTypeName(1) + ", text " + text + ", getArray() " + array);
        }
      }
    }
    server.stop();
  }
}
