import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.schema.Type;
import com.arcadedb.server.ArcadeDBServer;

import java.sql.*;
import java.util.*;

public class PgProbe {
  static String PW = UUID.randomUUID().toString();

  public static void main(String[] args) throws Exception {
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, PW);
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    cfg.setValue(GlobalConfiguration.SERVER_PLUGINS, "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    Database db = server.getOrCreateDatabase("hunt");
    db.transaction(() -> {
      db.getSchema().createDocumentType("M").createProperty("id", Type.INTEGER);
      var l = db.getSchema().createDocumentType("L");
      l.createProperty("id", Type.INTEGER);
      l.createProperty("lst", Type.LIST);
    });
    db.transaction(() -> {
      db.newDocument("M").set("id", 1).set("u", 1).set("a", "x").save();
      db.newDocument("M").set("id", 2).set("u", 3000000000L).save();
      db.newDocument("M").set("id", 3).set("u", 1.5d).save();
      db.newDocument("M").set("id", 4).set("u", "abc").save();
      db.newDocument("M").set("id", 5).set("u", 7).set("extra", "only here").save();
      db.newDocument("L").set("id", 1).set("lst", new ArrayList<>(List.of(1, 2, 3))).save();
      db.newDocument("L").set("id", 2).set("lst", new ArrayList<>(List.of("a", "b"))).save();
      db.newDocument("L").set("id", 3).set("lst", new ArrayList<>(Arrays.asList(1, "a"))).save();
    });
    String mode = args.length > 1 ? args[1] : "";
    for (String url : new String[] { "jdbc:postgresql://127.0.0.1:5432/hunt?sslmode=disable",
        "jdbc:postgresql://127.0.0.1:5432/hunt?sslmode=disable&prepareThreshold=-1" }) {
      System.out.println("##### " + url.substring(url.indexOf('?')));
      try (Connection c = DriverManager.getConnection(url, "root", PW)) {
        System.out.println("-- SELECT FROM M WHERE id = ?  (same PreparedStatement, executed 10 times)");
        try (PreparedStatement ps = c.prepareStatement("SELECT FROM M WHERE id = ?")) {
          for (int k = 0; k < 10; k++) {
            int id = k % 5 + 1;
            ps.setInt(1, id);
            try (ResultSet rs = ps.executeQuery()) {
              ResultSetMetaData md = rs.getMetaData();
              StringBuilder sb = new StringBuilder("  exec " + (k + 1) + " id=" + id + " cols=[");
              for (int i = 1; i <= md.getColumnCount(); i++)
                sb.append(md.getColumnLabel(i)).append(":").append(md.getColumnTypeName(i)).append(" ");
              sb.append("]");
              while (rs.next()) {
                for (String col : new String[] { "u", "extra" }) {
                  try {
                    Object o = rs.getObject(col);
                    sb.append(" ").append(col).append("=").append(o == null ? "null" : o.getClass().getSimpleName() + ":" + o);
                  } catch (Exception e) {
                    sb.append(" ").append(col).append("=ERR ").append(e.getMessage());
                  }
                }
              }
              System.out.println(sb);
            } catch (Exception e) {
              System.out.println("  exec " + (k + 1) + " ERR " + e);
            }
          }
        }
        System.out.println("-- SELECT lst FROM L WHERE id = ?  (same PreparedStatement, executed 6 times)");
        try (PreparedStatement ps = c.prepareStatement("SELECT lst FROM L WHERE id = ?")) {
          for (int k = 0; k < 6; k++) {
            int id = k % 3 + 1;
            ps.setInt(1, id);
            try (ResultSet rs = ps.executeQuery()) {
              rs.next();
              String t = rs.getMetaData().getColumnTypeName(1);
              String v;
              try {
                Array a = rs.getArray(1);
                v = Arrays.deepToString((Object[]) a.getArray());
              } catch (Exception e) {
                v = "ERR " + e;
              }
              System.out.println("  exec " + (k + 1) + " id=" + id + " " + t + " " + v);
            } catch (Exception e) {
              System.out.println("  exec " + (k + 1) + " ERR " + e);
            }
          }
        }
      }
    }
    server.stop();
  }
}
