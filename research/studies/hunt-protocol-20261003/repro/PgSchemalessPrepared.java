import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSetMetaData;

public class PgSchemalessPrepared {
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
    db.transaction(() -> db.getSchema().createDocumentType("M").createProperty("id", Type.INTEGER));
    db.transaction(() -> {
      db.newDocument("M").set("id", 1).set("u", 1).set("a", "x").save();
      db.newDocument("M").set("id", 2).set("u", 3000000000L).save();
      db.newDocument("M").set("id", 3).set("u", 1.5).save();
    });
    for (int id = 1; id <= 3; id++)
      try (ResultSet rs = db.query("sql", "SELECT FROM M WHERE id = ?", id)) {
        System.out.println("embedded id=" + id + ": " + rs.next().toElement().toMap(false));
      }

    // default settings: executions 1-4 are unnamed statements, the 5th is described and prepared on the server, 6+ reuse it
    run("jdbc:postgresql://127.0.0.1:5432/repro?sslmode=disable&socketTimeout=20", new int[] { 1, 1, 1, 1, 1, 2, 3 });
    // prepareThreshold=-1: the statement is described before its first execution
    run("jdbc:postgresql://127.0.0.1:5432/repro?sslmode=disable&socketTimeout=20&prepareThreshold=-1", new int[] { 1, 2, 3 });
    server.stop();
  }

  static void run(String url, int[] ids) throws Exception {
    System.out.println(url);
    try (Connection c = DriverManager.getConnection(url, "root", "repro-password");
        PreparedStatement ps = c.prepareStatement("SELECT FROM M WHERE id = ?")) {
      for (int k = 0; k < ids.length; k++) {
        ps.setInt(1, ids[k]);
        StringBuilder sb = new StringBuilder("  execution " + (k + 1) + " id=" + ids[k] + ":");
        try (java.sql.ResultSet rs = ps.executeQuery()) {
          ResultSetMetaData md = rs.getMetaData();
          rs.next();
          for (int i = 1; i <= md.getColumnCount(); i++) {
            String value;
            try {
              Object o = rs.getObject(i);
              value = o == null ? "null" : o.toString();
            } catch (Exception e) {
              value = "<" + e.getMessage() + ">";
            }
            sb.append(" ").append(md.getColumnLabel(i)).append("(").append(md.getColumnTypeName(i)).append(")=").append(value);
          }
        } catch (Exception e) {
          sb.append(" ").append(e);
        }
        System.out.println(sb);
      }
    }
  }
}
