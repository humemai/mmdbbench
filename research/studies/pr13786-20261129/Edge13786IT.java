/*
 * Local probe for ArcadeData/arcadedb#13786 (fix for #13760). Reports, does not assert: one RESULT line per case and target,
 * with what the client saw and what committed on servers 0, 1, 2.
 */
package com.arcadedb.postgres;

import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ha.raft.BaseRaftHATest;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicInteger;

@Tag("slow")
class Edge13786IT extends BaseRaftHATest {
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

  private interface Scenario {
    String run(int server, String type) throws Exception;
  }

  private interface Jdbc {
    void run(Connection c) throws Exception;
  }

  private static final String KB4   = "x".repeat(4 * 1024);
  private static final String KB100 = "x".repeat(100 * 1024);
  private static final String MB1   = "x".repeat(1024 * 1024);

  @Test
  @Timeout(900)
  void edgeCases() throws Exception {
    // 1. exactly one write, then Sync
    sql("one-write-ok", (s, t) -> jdbc(s, "extended", c -> exec(c, "INSERT INTO " + t + " SET id = 2")));
    sql("one-write-dup", (s, t) -> jdbc(s, "extended", c -> exec(c, "INSERT INTO " + t + " SET id = 1")));

    // 2. a write, then a read, then a failing statement (pgjdbc splits the string: three Executes, one Sync)
    sql("write-read-fail", (s, t) -> jdbc(s, "extended", c -> run(c,
        "INSERT INTO " + t + " SET id = 2; SELECT FROM " + t + "; INSERT INTO " + t + " SET id = 1")));
    sql("write-read-ok", (s, t) -> jdbc(s, "extended", c -> run(c,
        "INSERT INTO " + t + " SET id = 2; SELECT FROM " + t + "; INSERT INTO " + t + " SET id = 3")));

    // 3. the next message arrives late (raw protocol: Flush, wait for the answer, sleep, send the rest)
    sql("raw-write,pause,dup+Sync", (s, t) -> delayed(s, "INSERT INTO " + t + " SET id = 2", "INSERT INTO " + t + " SET id = 1"));
    sql("raw-write,pause,write+Sync", (s, t) -> delayed(s, "INSERT INTO " + t + " SET id = 2", "INSERT INTO " + t + " SET id = 3"));
    sql("raw-one-write-ok,pause,Sync", (s, t) -> delayed(s, "INSERT INTO " + t + " SET id = 2", null));
    sql("raw-one-write-dup,pause,Sync", (s, t) -> delayed(s, "INSERT INTO " + t + " SET id = 1", null));

    // 4. large parameters, beyond the 1 KB look-ahead
    sql("big-batch-4K-100K-dup", (s, t) -> batch(s, "extended", t, new int[] { 2, 3, 1 }, new String[] { KB4, KB100, KB4 }));
    sql("big-first-1M-dup-last", (s, t) -> batch(s, "extended", t, new int[] { 2, 1 }, new String[] { MB1, "y" }));
    sql("big-one-write-1M-ok", (s, t) -> jdbc(s, "extended", c -> one(c, t, 2, MB1)));
    sql("big-one-write-1M-dup", (s, t) -> jdbc(s, "extended", c -> one(c, t, 1, MB1)));

    // 5. Cypher
    cypher("cypher-batch-dup", (s, t) -> cypherBatch(s, t, new int[] { 2, 3, 1 }));
    cypher("cypher-batch-ok", (s, t) -> cypherBatch(s, t, new int[] { 2, 3 }));
    cypher("cypher-one-dup", (s, t) -> cypherBatch(s, t, new int[] { 1 }));
    cypher("cypher-write-read-fail", (s, t) -> jdbc(s, "extended", c -> run(c,
        "{cypher}CREATE (:" + t + " {id: 2}); {cypher}MATCH (n:" + t + ") RETURN n.id; {cypher}CREATE (:" + t + " {id: 1})")));

    // 6. simple query protocol
    sql("simple-batch-dup", (s, t) -> batch(s, "simple", t, new int[] { 2, 3, 1 }, null));
    sql("simple-multi-stmt-dup", (s, t) -> jdbc(s, "simple", c -> run(c,
        "INSERT INTO " + t + " SET id = 2; INSERT INTO " + t + " SET id = 3; INSERT INTO " + t + " SET id = 1")));
    sql("simple-write-read-fail", (s, t) -> jdbc(s, "simple", c -> run(c,
        "INSERT INTO " + t + " SET id = 2; SELECT FROM " + t + "; INSERT INTO " + t + " SET id = 1")));

    // extra: an earlier write that only fails at commit, with a good write last
    sql("update-dup-then-write", (s, t) -> {
      leaderDb().transaction(() -> leaderDb().command("sql", "INSERT INTO " + t + " SET id = 5"));
      waitForAllServers();
      return jdbc(s, "extended", c -> run(c,
          "UPDATE " + t + " SET id = 1 WHERE id = 5; INSERT INTO " + t + " SET id = 2"));
    });
    // extra: schema change and a write in one pipeline (the DDL is forwarded, the write now is not)
    sql("ddl-then-write", (s, t) -> {
      final String made = t + "_new";
      final String out = jdbc(s, "extended",
          c -> run(c, "CREATE DOCUMENT TYPE " + made + "; INSERT INTO " + made + " SET id = 7"));
      waitForAllServers();
      final StringBuilder b = new StringBuilder(out).append("; new type rows:");
      for (int i = 0; i < getServerCount(); i++) {
        final Database db = getServerDatabase(i, getDatabaseName());
        b.append(' ').append(db.getSchema().existsType(made) ? String.valueOf(count(i, made)) : "no-type");
      }
      return b.toString();
    });
    // extra: pgjdbc splits a very large batch with Syncs of its own
    sql("batch-600-dup-last", (s, t) -> {
      final int[] ids = new int[600];
      for (int i = 0; i < 599; i++)
        ids[i] = i + 2;
      ids[599] = 1;
      return batch(s, "extended", t, ids, null);
    });

    concurrency();
    staleReads();
  }

  // ---------------------------------------------------------------- case runners

  private void sql(final String name, final Scenario scenario) throws Exception {
    runCase(name, scenario, false);
  }

  private void cypher(final String name, final Scenario scenario) throws Exception {
    runCase(name, scenario, true);
  }

  private void runCase(final String name, final Scenario scenario, final boolean vertex) throws Exception {
    final int leader = requireLeaderIndex();
    for (final boolean onLeader : new boolean[] { true, false }) {
      final int target = onLeader ? leader : firstFollowerOf(leader);
      final String type = "T" + name.replaceAll("[^A-Za-z0-9]", "") + (onLeader ? "L" : "F");
      create(type, vertex);
      String outcome;
      try {
        outcome = scenario.run(target, type);
      } catch (final Throwable e) {
        outcome = "PROBE-ERROR " + e;
      }
      waitForAllServers();
      final StringBuilder ids = new StringBuilder();
      for (int i = 0; i < getServerCount(); i++)
        ids.append(i == 0 ? "" : " / ").append(summary(idsOn(i, type)));
      System.out.println("RESULT|" + name + "|" + (onLeader ? "leader" : "follower") + "|" + outcome + "|" + ids);
    }
  }

  private Database leaderDb() {
    return getServerDatabase(requireLeaderIndex(), getDatabaseName());
  }

  private void create(final String type, final boolean vertex) {
    final Database db = leaderDb();
    db.command("sql", "CREATE " + (vertex ? "VERTEX" : "DOCUMENT") + " TYPE " + type);
    db.command("sql", "CREATE PROPERTY " + type + ".id INTEGER");
    db.command("sql", "CREATE INDEX ON " + type + " (id) UNIQUE");
    db.transaction(() -> db.command("sql", "INSERT INTO " + type + " SET id = 1"));
    waitForAllServers();
  }

  private static String summary(final List<Integer> ids) {
    if (ids.size() <= 8)
      return ids.toString();
    return "(" + ids.size() + " rows, " + ids.get(0) + ".." + ids.get(ids.size() - 1) + ")";
  }

  private List<Integer> idsOn(final int server, final String type) {
    final List<Integer> ids = new ArrayList<>();
    try (final ResultSet rs = getServerDatabase(server, getDatabaseName()).query("sql", "SELECT id FROM " + type + " ORDER BY id")) {
      while (rs.hasNext())
        ids.add(rs.next().<Number>getProperty("id").intValue());
    }
    return ids;
  }

  private long count(final int server, final String type) {
    try (final ResultSet rs = getServerDatabase(server, getDatabaseName()).query("sql", "SELECT count(*) AS c FROM " + type)) {
      return rs.next().<Number>getProperty("c").longValue();
    }
  }

  // ---------------------------------------------------------------- pgjdbc

  private Connection connect(final int server, final String mode) throws SQLException {
    final Properties props = new Properties();
    props.setProperty("user", "root");
    props.setProperty("password", DEFAULT_PASSWORD_FOR_TESTS);
    props.setProperty("sslmode", "disable");
    props.setProperty("preferQueryMode", mode);
    props.setProperty("socketTimeout", "60");
    return DriverManager.getConnection("jdbc:postgresql://localhost:" + postgresPorts[server] + "/" + getDatabaseName(), props);
  }

  private String jdbc(final int server, final String mode, final Jdbc body) throws Exception {
    try (final Connection c = connect(server, mode)) {
      try {
        body.run(c);
        return "ok";
      } catch (final SQLException e) {
        return describe(e);
      }
    }
  }

  private static String describe(final SQLException e) {
    String message = String.valueOf(e.getMessage()).replace('\n', ' ').replace('|', '/');
    final int at = message.indexOf("ERROR: ");
    final String entry = e instanceof BatchUpdateException && message.startsWith("Batch entry ")
        ? "entry " + message.split(" ")[2] + " " : "";
    if (at >= 0)
      message = message.substring(at + 7);
    return e.getSQLState() + " " + entry + (message.length() > 70 ? message.substring(0, 70) : message);
  }

  private static void exec(final Connection c, final String text) throws SQLException {
    try (final PreparedStatement p = c.prepareStatement(text)) {
      p.executeUpdate();
    }
  }

  private static void run(final Connection c, final String text) throws SQLException {
    try (final Statement s = c.createStatement()) {
      s.execute(text);
    }
  }

  private static void one(final Connection c, final String type, final int id, final String s) throws SQLException {
    try (final PreparedStatement p = c.prepareStatement("INSERT INTO " + type + " SET id = ?, s = ?")) {
      p.setInt(1, id);
      p.setString(2, s);
      p.executeUpdate();
    }
  }

  private String batch(final int server, final String mode, final String type, final int[] ids, final String[] strings)
      throws Exception {
    return jdbc(server, mode, c -> {
      try (final PreparedStatement p = c.prepareStatement(
          "INSERT INTO " + type + " SET id = ?" + (strings != null ? ", s = ?" : ""))) {
        for (int i = 0; i < ids.length; i++) {
          p.setInt(1, ids[i]);
          if (strings != null)
            p.setString(2, strings[i]);
          p.addBatch();
        }
        p.executeBatch();
      }
    });
  }

  private String cypherBatch(final int server, final String type, final int[] ids) throws Exception {
    return jdbc(server, "extended", c -> {
      try (final PreparedStatement p = c.prepareStatement("{cypher}CREATE (:" + type + " {id: ?})")) {
        for (final int id : ids) {
          p.setInt(1, id);
          p.addBatch();
        }
        p.executeBatch();
      }
    });
  }

  // ---------------------------------------------------------------- raw wire protocol

  private String delayed(final int server, final String first, final String second) throws Exception {
    try (final Raw raw = new Raw(postgresPorts[server], getDatabaseName(), DEFAULT_PASSWORD_FOR_TESTS)) {
      raw.statement(first);
      raw.message('H', new byte[0]);
      raw.flush();
      final String firstAnswer = raw.readUntil("CE");
      Thread.sleep(1500);
      if (second != null)
        raw.statement(second);
      raw.message('S', new byte[0]);
      raw.flush();
      final String rest = raw.readUntil("Z");
      return "first: " + firstAnswer + "; then: " + rest;
    }
  }

  private static final class Raw implements AutoCloseable {
    private final Socket                socket;
    private final DataInputStream       in;
    private final OutputStream          out;
    private final ByteArrayOutputStream pending = new ByteArrayOutputStream();

    Raw(final int port, final String database, final String password) throws IOException {
      socket = new Socket("localhost", port);
      socket.setSoTimeout(30_000);
      socket.setTcpNoDelay(true);
      in = new DataInputStream(socket.getInputStream());
      out = socket.getOutputStream();
      final ByteArrayOutputStream startup = new ByteArrayOutputStream();
      final DataOutputStream d = new DataOutputStream(startup);
      d.writeInt(196608);
      d.write(("user\0root\0database\0" + database + "\0\0").getBytes(StandardCharsets.UTF_8));
      final DataOutputStream o = new DataOutputStream(out);
      o.writeInt(startup.size() + 4);
      o.write(startup.toByteArray());
      o.flush();
      while (true) {
        final char type = (char) in.readByte();
        final byte[] body = new byte[in.readInt() - 4];
        in.readFully(body);
        if (type == 'R') {
          final int code = ((body[0] & 255) << 24) | ((body[1] & 255) << 16) | ((body[2] & 255) << 8) | (body[3] & 255);
          if (code == 3) {
            message('p', (password + "\0").getBytes(StandardCharsets.UTF_8));
            flush();
          } else if (code != 0)
            throw new IOException("unsupported auth " + code);
        } else if (type == 'E')
          throw new IOException("startup error " + error(body));
        else if (type == 'Z')
          return;
      }
    }

    void message(final char type, final byte[] body) throws IOException {
      final DataOutputStream d = new DataOutputStream(pending);
      d.writeByte(type);
      d.writeInt(body.length + 4);
      d.write(body);
    }

    /** Parse, Bind and Execute of one statement on the unnamed statement and portal, buffered until flush(). */
    void statement(final String text) throws IOException {
      final ByteArrayOutputStream parse = new ByteArrayOutputStream();
      parse.write(0);
      parse.write(text.getBytes(StandardCharsets.UTF_8));
      parse.write(new byte[] { 0, 0, 0 });
      message('P', parse.toByteArray());
      message('B', new byte[] { 0, 0, 0, 0, 0, 0, 0, 0 });
      message('E', new byte[] { 0, 0, 0, 0, 0 });
    }

    void flush() throws IOException {
      out.write(pending.toByteArray());
      out.flush();
      pending.reset();
    }

    /** Reads until a message of one of the given types, and says which message types came, with any error. */
    String readUntil(final String stop) throws IOException {
      final StringBuilder seen = new StringBuilder();
      while (true) {
        final char type = (char) in.readByte();
        final byte[] body = new byte[in.readInt() - 4];
        in.readFully(body);
        seen.append(type);
        if (type == 'E')
          seen.append('(').append(error(body)).append(')');
        if (stop.indexOf(type) >= 0)
          return seen.toString();
      }
    }

    private static String error(final byte[] body) {
      String code = "";
      String text = "";
      int i = 0;
      while (i < body.length && body[i] != 0) {
        int end = i + 1;
        while (body[end] != 0)
          end++;
        final String value = new String(body, i + 1, end - i - 1, StandardCharsets.UTF_8);
        if (body[i] == 'C')
          code = value;
        else if (body[i] == 'M')
          text = value.replace('\n', ' ').replace('|', '/');
        i = end + 1;
      }
      return code + " " + (text.length() > 40 ? text.substring(0, 40) : text);
    }

    @Override
    public void close() throws IOException {
      socket.close();
    }
  }

  // ---------------------------------------------------------------- what running the block on the replica changes

  /** Four connections to one server, each sending 25 two-increment batches against the same record. */
  private void concurrency() throws Exception {
    final int leader = requireLeaderIndex();
    for (final boolean onLeader : new boolean[] { true, false }) {
      final int target = onLeader ? leader : firstFollowerOf(leader);
      final String type = "Counter" + (onLeader ? "L" : "F");
      create(type, false);
      leaderDb().transaction(() -> leaderDb().command("sql", "UPDATE " + type + " SET n = 0 WHERE id = 1"));
      waitForAllServers();
      final AtomicInteger ok = new AtomicInteger();
      final Map<String, Integer> failed = new TreeMap<>();
      final List<Thread> threads = new ArrayList<>();
      for (int w = 0; w < 4; w++) {
        final Thread thread = new Thread(() -> {
          try (final Connection c = connect(target, "extended")) {
            final String update = "UPDATE " + type + " SET n = n + 1 WHERE id = 1";
            for (int i = 0; i < 25; i++)
              try {
                run(c, update + "; " + update);
                ok.incrementAndGet();
              } catch (final SQLException e) {
                synchronized (failed) {
                  failed.merge(e.getSQLState(), 1, Integer::sum);
                }
              }
          } catch (final SQLException e) {
            synchronized (failed) {
              failed.merge("connect " + e.getSQLState(), 1, Integer::sum);
            }
          }
        });
        threads.add(thread);
        thread.start();
      }
      for (final Thread thread : threads)
        thread.join();
      waitForAllServers();
      final StringBuilder values = new StringBuilder();
      for (int i = 0; i < getServerCount(); i++)
        try (final ResultSet rs = getServerDatabase(i, getDatabaseName()).query("sql", "SELECT n FROM " + type + " WHERE id = 1")) {
          values.append(i == 0 ? "" : " / ").append(rs.next().<Number>getProperty("n"));
        }
      System.out.println("RESULT|concurrent-2-increment-batches|" + (onLeader ? "leader" : "follower") + "|batches ok " + ok.get()
          + " of 100, failed " + failed + ", expected n " + 2 * ok.get() + "|n=" + values);
    }
  }

  /** A row committed through the leader, updated at once by a two-statement batch on the target. Does the batch see it? */
  private void staleReads() throws Exception {
    final int leader = requireLeaderIndex();
    for (final boolean onLeader : new boolean[] { true, false }) {
      final int target = onLeader ? leader : firstFollowerOf(leader);
      final String type = "Fresh" + (onLeader ? "L" : "F");
      create(type, false);
      int zero = 0;
      final Map<String, Integer> failed = new TreeMap<>();
      try (final Connection c = connect(target, "extended"); final Statement s = c.createStatement()) {
        for (int k = 2; k <= 201; k++) {
          final int id = k;
          final Database db = leaderDb();
          db.transaction(() -> db.command("sql", "INSERT INTO " + type + " SET id = " + id));
          s.addBatch("UPDATE " + type + " SET a = 1 WHERE id = " + id);
          s.addBatch("UPDATE " + type + " SET b = 1 WHERE id = " + id);
          try {
            for (final int n : s.executeBatch())
              if (n == 0)
                zero++;
          } catch (final SQLException e) {
            failed.merge(e.getSQLState(), 1, Integer::sum);
          }
          s.clearBatch();
        }
      }
      waitForAllServers();
      final StringBuilder values = new StringBuilder();
      for (int i = 0; i < getServerCount(); i++)
        try (final ResultSet rs = getServerDatabase(i, getDatabaseName()).query("sql",
            "SELECT count(*) AS c FROM " + type + " WHERE a = 1 AND b = 1")) {
          final Result r = rs.next();
          values.append(i == 0 ? "" : " / ").append(r.<Number>getProperty("c"));
        }
      System.out.println("RESULT|update-row-just-committed-on-leader|" + (onLeader ? "leader" : "follower")
          + "|200 batches, updates reporting 0 rows " + zero + " of 400, failed " + failed + "|rows fully updated " + values);
    }
  }
}
