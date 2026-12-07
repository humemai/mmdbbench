/*
 * Third local probe for ArcadeData/arcadedb#13786. Reports, does not assert. How long after a commit on the leader can a
 * two-statement autocommit batch on a follower still miss the row? Idle cluster, laptop loopback.
 */
package com.arcadedb.postgres;

import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.server.ha.raft.BaseRaftHATest;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;
import java.util.Properties;
import java.util.TreeMap;

@Tag("slow")
class Lag13786IT extends BaseRaftHATest {
  private final int[] postgresPorts = allocateFixturePorts(3);

  @Override
  protected void onServerConfiguration(final ContextConfiguration config) {
    super.onServerConfiguration(config);
    config.setValue(GlobalConfiguration.SERVER_PLUGINS.getKey(), "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin");
    config.setValue(GlobalConfiguration.POSTGRES_PORT.getKey(), String.valueOf(postgresPorts[serverIndexOf(config)]));
  }

  @Override
  protected int getServerCount() {
    return 3;
  }

  @Test
  @Timeout(600)
  void lag() throws Exception {
    final int leader = requireLeaderIndex();
    final int follower = firstFollowerOf(leader);
    final Database setup = getServerDatabase(leader, getDatabaseName());
    setup.command("sql", "CREATE DOCUMENT TYPE Lag");
    setup.command("sql", "CREATE PROPERTY Lag.id INTEGER");
    setup.command("sql", "CREATE INDEX ON Lag (id) UNIQUE");
    waitForAllServers();

    final Properties props = new Properties();
    props.setProperty("user", "root");
    props.setProperty("password", DEFAULT_PASSWORD_FOR_TESTS);
    props.setProperty("sslmode", "disable");
    props.setProperty("socketTimeout", "60");
    int id = 0;
    try (final Connection c = DriverManager.getConnection(
        "jdbc:postgresql://localhost:" + postgresPorts[follower] + "/" + getDatabaseName(), props);
        final Statement s = c.createStatement()) {
      for (final int delayMs : new int[] { 0, 10, 100, 1000, 3000 }) {
        final int rounds = delayMs >= 3000 ? 10 : 30;
        int missed = 0;
        final Map<String, Integer> failed = new TreeMap<>();
        for (int i = 0; i < rounds; i++) {
          final String insert = "INSERT INTO Lag SET id = " + ++id;
          final Database db = getServerDatabase(requireLeaderIndex(), getDatabaseName());
          db.transaction(() -> db.command("sql", insert));
          if (delayMs > 0)
            Thread.sleep(delayMs);
          s.addBatch("UPDATE Lag SET a = 1 WHERE id = " + id);
          s.addBatch("UPDATE Lag SET b = 1 WHERE id = " + id);
          try {
            final int[] counts = s.executeBatch();
            if (counts[0] == 0 || counts[1] == 0)
              missed++;
          } catch (final SQLException e) {
            failed.merge(e.getSQLState(), 1, Integer::sum);
          }
          s.clearBatch();
          waitForAllServers();
        }
        System.out.println("RESULT|lag-" + delayMs + "ms|follower|batches that updated 0 rows " + missed + " of " + rounds
            + ", errors " + failed + "|-");
      }
    }
  }
}
