import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.DocumentType;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;

import java.sql.Array;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.util.Arrays;
import java.util.List;

public class PgListBinaryFirst {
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
    db.transaction(() -> db.newDocument("T").set("id", 1).set("lst", List.of(1, 2, 3)).save());
    try (ResultSet rs = db.query("sql", "SELECT lst FROM T WHERE id = 1")) {
      System.out.println("embedded: " + rs.next().getProperty("lst"));
    }

    // Default pgjdbc settings: the 5th execution of a PreparedStatement makes it a server-side prepared statement,
    // and from then on the driver asks for the int4[] column in binary format. The control turns binary transfer off.
    for (String url : new String[] { "jdbc:postgresql://127.0.0.1:5432/repro?sslmode=disable&socketTimeout=20&prepareThreshold=-1",
        "jdbc:postgresql://127.0.0.1:5432/repro?sslmode=disable&socketTimeout=20&binaryTransfer=false" }) {
      System.out.println(url);
      try (Connection c = DriverManager.getConnection(url, "root", "repro-password");
          PreparedStatement ps = c.prepareStatement("SELECT lst FROM T WHERE id = ?")) {
        for (int execution = 1; execution <= 1; execution++) {
          ps.setInt(1, 1);
          String answer;
          try (java.sql.ResultSet rs = ps.executeQuery()) {
            rs.next();
            String type = rs.getMetaData().getColumnTypeName(1);
            try {
              Array a = rs.getArray(1);
              answer = type + " " + Arrays.toString((Object[]) a.getArray());
            } catch (Exception e) {
              answer = type + " " + e;
            }
          } catch (Exception e) {
            answer = "executeQuery() failed: " + e;
          }
          System.out.println("  execution " + execution + ": " + answer);
        }
      }
    }
    server.stop();
  }
}
