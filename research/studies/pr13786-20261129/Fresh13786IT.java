/*
 * Second local probe for ArcadeData/arcadedb#13786. Reports, does not assert. (1) A pgjdbc batch in preferQueryMode=simple.
 * (2) A row that was just committed through the leader, updated at once through the target: do the updates find it?
 */
package com.arcadedb.postgres;

import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ha.raft.BaseRaftHATest;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.TreeMap;

@Tag("slow")
class Fresh13786IT extends BaseRaftHATest {
  private static final int ROWS = 100;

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

  private enum Variant {
    leaderWriteThenAutocommitBatch, leaderWriteThenBeginBlock, leaderWriteThenOneUpdate, sameConnectionInsertThenBatch,
    sameConnectionBatchInsertThenBatch
  }

  @Test
  @Timeout(900)
  void probes() throws Exception {
    final int leader = requireLeaderIndex();
    for (final boolean onLeader : new boolean[] { true, false }) {
      final int target = onLeader ? leader : firstFollowerOf(leader);
      simpleBatch(target, onLeader);
    }
    for (final Variant variant : Variant.values())
      for (final boolean onLeader : new boolean[] { true, false }) {
        final int target = onLeader ? leader : firstFollowerOf(leader);
        fresh(variant, target, onLeader);
      }
  }

  private void simpleBatch(final int target, final boolean onLeader) throws Exception {
    final String type = "SimpleStmtBatch" + (onLeader ? "L" : "F");
    create(type);
    leaderDb().transaction(() -> leaderDb().command("sql", "INSERT INTO " + type + " SET id = 1"));
    waitForAllServers();
    String outcome = "ok";
    try (final Connection c = connect(target, "simple"); final Statement s = c.createStatement()) {
      for (final int id : new int[] { 2, 3, 1 })
        s.addBatch("INSERT INTO " + type + " SET id = " + id);
      try {
        s.executeBatch();
      } catch (final SQLException e) {
        outcome = e.getSQLState() + " " + String.valueOf(e.getMessage()).replace('\n', ' ').replace('|', '/')
            .replaceAll("^(.{110}).*", "$1");
      }
    }
    waitForAllServers();
    final List<String> ids = new ArrayList<>();
    for (int i = 0; i < getServerCount(); i++) {
      final List<Integer> one = new ArrayList<>();
      try (final ResultSet rs = getServerDatabase(i, getDatabaseName()).query("sql", "SELECT id FROM " + type + " ORDER BY id")) {
        while (rs.hasNext())
          one.add(rs.next().<Number>getProperty("id").intValue());
      }
      ids.add(one.toString());
    }
    System.out.println("RESULT|simple-statement-batch-dup|" + (onLeader ? "leader" : "follower") + "|" + outcome + "|"
        + String.join(" / ", ids));
  }

  private void fresh(final Variant variant, final int target, final boolean onLeader) throws Exception {
    final String type = variant.name() + (onLeader ? "L" : "F");
    create(type);
    int zero = 0;
    int reported = 0;
    final Map<String, Integer> failed = new TreeMap<>();
    try (final Connection c = connect(target, "extended"); final Statement s = c.createStatement()) {
      for (int k = 1; k <= ROWS; k++) {
        final String insert = "INSERT INTO " + type + " SET id = " + k;
        try {
          if (variant == Variant.sameConnectionInsertThenBatch)
            s.executeUpdate(insert);
          else if (variant == Variant.sameConnectionBatchInsertThenBatch) {
            // two inserts in one batch, so the block runs where the batch was sent
            s.addBatch(insert);
            s.addBatch("INSERT INTO " + type + " SET id = " + (k + 100_000));
            s.executeBatch();
            s.clearBatch();
          } else {
            final Database db = leaderDb();
            db.transaction(() -> db.command("sql", insert));
          }
          final String a = "UPDATE " + type + " SET a = 1 WHERE id = " + k;
          final String b = "UPDATE " + type + " SET b = 1 WHERE id = " + k;
          if (variant == Variant.leaderWriteThenOneUpdate) {
            reported++;
            if (s.executeUpdate(a) == 0)
              zero++;
          } else {
            if (variant == Variant.leaderWriteThenBeginBlock)
              c.setAutoCommit(false);
            s.addBatch(a);
            s.addBatch(b);
            for (final int n : s.executeBatch()) {
              reported++;
              if (n == 0)
                zero++;
            }
            if (variant == Variant.leaderWriteThenBeginBlock) {
              c.commit();
              c.setAutoCommit(true);
            }
          }
        } catch (final SQLException e) {
          failed.merge(e.getSQLState(), 1, Integer::sum);
          if (!c.getAutoCommit()) {
            c.rollback();
            c.setAutoCommit(true);
          }
        }
        s.clearBatch();
      }
    }
    waitForAllServers();
    final StringBuilder updated = new StringBuilder();
    for (int i = 0; i < getServerCount(); i++)
      try (final ResultSet rs = getServerDatabase(i, getDatabaseName()).query("sql", "SELECT count(*) AS c FROM " + type
          + " WHERE a = 1" + (variant == Variant.leaderWriteThenOneUpdate ? "" : " AND b = 1"))) {
        updated.append(i == 0 ? "" : " / ").append(rs.next().<Number>getProperty("c"));
      }
    System.out.println("RESULT|" + variant + "|" + (onLeader ? "leader" : "follower") + "|updates reporting 0 rows " + zero + " of "
        + reported + ", errors " + failed + "|rows updated of " + ROWS + ": " + updated);
  }

  private Database leaderDb() {
    return getServerDatabase(requireLeaderIndex(), getDatabaseName());
  }

  private void create(final String type) {
    final Database db = leaderDb();
    db.command("sql", "CREATE DOCUMENT TYPE " + type);
    db.command("sql", "CREATE PROPERTY " + type + ".id INTEGER");
    db.command("sql", "CREATE INDEX ON " + type + " (id) UNIQUE");
    waitForAllServers();
  }

  private Connection connect(final int server, final String mode) throws SQLException {
    final Properties props = new Properties();
    props.setProperty("user", "root");
    props.setProperty("password", DEFAULT_PASSWORD_FOR_TESTS);
    props.setProperty("sslmode", "disable");
    props.setProperty("preferQueryMode", mode);
    props.setProperty("socketTimeout", "60");
    return DriverManager.getConnection("jdbc:postgresql://localhost:" + postgresPorts[server] + "/" + getDatabaseName(), props);
  }
}
