/*
 * Copyright © 2021-present Arcade Data Ltd (info@arcadedata.com)
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 *
 * SPDX-FileCopyrightText: 2021-present Arcade Data Ltd (info@arcadedata.com)
 * SPDX-License-Identifier: Apache-2.0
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
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Properties;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowable;

/** A JDBC batch whose last statement fails must leave nothing behind, on the leader and on a follower. */
@Tag("slow")
class Repro13760IT extends BaseRaftHATest {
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
  @Timeout(120)
  void aFailedBatchSentToTheLeaderCommitsNothing() throws Exception {
    assertFailedBatchCommitsNothing(requireLeaderIndex(), "LeaderBatch");
  }

  @Test
  @Timeout(120)
  void aFailedBatchSentToAFollowerCommitsNothing() throws Exception {
    assertFailedBatchCommitsNothing(firstFollowerOf(requireLeaderIndex()), "FollowerBatch");
  }

  private void assertFailedBatchCommitsNothing(final int target, final String type) throws Exception {
    final int leader = requireLeaderIndex();
    final Database leaderDb = getServerDatabase(leader, getDatabaseName());
    leaderDb.command("sql", "CREATE DOCUMENT TYPE " + type);
    leaderDb.command("sql", "CREATE PROPERTY " + type + ".id INTEGER");
    leaderDb.command("sql", "CREATE INDEX ON " + type + " (id) UNIQUE");
    leaderDb.transaction(() -> leaderDb.command("sql", "INSERT INTO " + type + " SET id = 1"));
    waitForAllServers();

    final Properties props = new Properties();
    props.setProperty("user", "root");
    props.setProperty("password", DEFAULT_PASSWORD_FOR_TESTS);
    props.setProperty("sslmode", "disable");
    props.setProperty("preferQueryMode", "extended"); // pgjdbc's default

    final Throwable failure;
    try (final Connection connection = DriverManager.getConnection(
        "jdbc:postgresql://localhost:" + postgresPorts[target] + "/" + getDatabaseName(), props);
        final PreparedStatement insert = connection.prepareStatement("INSERT INTO " + type + " SET id = ?")) {
      // Autocommit stays on. id 1 is taken, so the last statement of the batch breaks the unique index
      for (final int id : new int[] { 2, 3, 1 }) {
        insert.setInt(1, id);
        insert.addBatch();
      }
      failure = catchThrowable(insert::executeBatch);
    }
    assertThat(failure).isInstanceOf(SQLException.class);

    waitForAllServers();
    final List<List<Integer>> ids = new ArrayList<>();
    for (int i = 0; i < getServerCount(); i++)
      ids.add(idsOn(i, type));

    System.out.println("batch sent to server " + target + " (leader is server " + leader + ")");
    System.out.println("executeBatch threw " + failure.getClass().getName() + ", SQLState "
        + ((SQLException) failure).getSQLState() + ": " + failure.getMessage());
    System.out.println("ids on servers 0, 1, 2 afterwards: " + ids);

    assertThat(ids).as("ids on servers 0, 1, 2 after the failed batch").containsOnly(List.of(1));
  }

  private List<Integer> idsOn(final int serverIndex, final String type) {
    final List<Integer> ids = new ArrayList<>();
    try (final ResultSet rs = getServerDatabase(serverIndex, getDatabaseName()).query("sql",
        "SELECT id FROM " + type + " ORDER BY id")) {
      while (rs.hasNext())
        ids.add(rs.next().<Number>getProperty("id").intValue());
    }
    return ids;
  }
}
