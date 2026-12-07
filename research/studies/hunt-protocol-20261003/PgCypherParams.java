import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.server.ArcadeDBServer;
import java.math.BigDecimal;
import java.sql.*;
import java.time.*;
import java.util.*;

public class PgCypherParams {
  public static void main(String[] args) throws Exception {
    Thread.setDefaultUncaughtExceptionHandler((t, e) -> { e.printStackTrace(); System.exit(1); });
    ContextConfiguration cfg = new ContextConfiguration();
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "pw-pw-pw-pw");
    cfg.setValue(GlobalConfiguration.SERVER_ROOT_PATH, args[0]);
    cfg.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, args[0] + "/databases");
    cfg.setValue(GlobalConfiguration.SERVER_PLUGINS, "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin");
    ArcadeDBServer server = new ArcadeDBServer(cfg);
    server.start();
    Database db = server.getOrCreateDatabase("p");
    db.transaction(() -> db.getSchema().createVertexType("W"));
    Object[] vals = { 9007199254740993L, 0.1d, new BigDecimal("123456789012345678901234567890"), "a\u0000b", LocalDate.of(1969, 7, 20),
        LocalDateTime.of(2026, 10, 3, 12, 34, 56, 123456000), true, new byte[] { 1, (byte) 255 } };
    try (Connection c = DriverManager.getConnection("jdbc:postgresql://127.0.0.1:5432/p?sslmode=disable&socketTimeout=20", "root", "pw-pw-pw-pw")) {
      int id = 1;
      for (Object v : vals) {
        String r;
        try (PreparedStatement ps = c.prepareStatement("{cypher} CREATE (n:W {id: ?, v: ?})")) {
          ps.setInt(1, id); ps.setObject(2, v); ps.execute(); r = "ok";
        } catch (Exception e) { r = "ERR " + e.getMessage(); }
        try (PreparedStatement ps = c.prepareStatement("INSERT INTO W SET id = ?, v = ?")) {
          ps.setInt(1, id + 100); ps.setObject(2, v); ps.execute();
        } catch (Exception e) { r += " | sql ERR " + e.getMessage(); }
        final int fid = id;
        Object cy = null, sq = null;
        try (var rs = db.query("sql", "SELECT v FROM W WHERE id = ?", fid)) { if (rs.hasNext()) cy = rs.next().getProperty("v"); }
        try (var rs = db.query("sql", "SELECT v FROM W WHERE id = ?", fid + 100)) { if (rs.hasNext()) sq = rs.next().getProperty("v"); }
        System.out.println(v.getClass().getSimpleName() + " " + (v instanceof byte[] b ? Arrays.toString(b) : v) + " -> cypher: " + show(cy) + " ; sql: " + show(sq) + "  [" + r + "]");
        id++;
      }
      try (PreparedStatement ps = c.prepareStatement("{cypher} MATCH (n:W) WHERE n.id = ? RETURN n.v AS v")) {
        ps.setInt(1, 1);
        try (var rs = ps.executeQuery()) { while (rs.next()) System.out.println("cypher read id=1 -> " + rs.getMetaData().getColumnTypeName(1) + " " + rs.getObject(1)); }
      }
    }
    server.stop();
    System.exit(0);
  }
  static String show(Object o) { return o == null ? "null" : (o instanceof byte[] b ? Arrays.toString(b) : o) + " (" + o.getClass().getSimpleName() + ")"; }
}
