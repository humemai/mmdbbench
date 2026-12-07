package com.arcadedb.server.security;

import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.DatabaseContext;
import com.arcadedb.database.DatabaseInternal;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.security.SecurityDatabaseUser;
import com.arcadedb.server.ArcadeDBServer;
import com.arcadedb.server.TestServerHelper;
import com.arcadedb.serializer.json.JSONArray;
import com.arcadedb.serializer.json.JSONObject;
import com.arcadedb.utility.FileUtils;
import org.junit.jupiter.api.*;

import java.io.File;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

/** PRIVATE research probe (2026-10-24): does a reload/cache give a user quotas/groups that are no longer in force? Prints RESULT lines. */
class SecurityReloadRaceIT {
  static final String DB = "SecReloadRace";
  static ArcadeDBServer SERVER;
  static ServerSecurity SEC;
  static final int DOCS = 10000;

  static void out(String s) { System.out.println("RESULT " + s); System.out.flush(); }

  @BeforeAll
  static void up() {
    FileUtils.deleteRecursively(new File("./target/config"));
    FileUtils.deleteRecursively(new File("./target/databases"));
    GlobalConfiguration.SERVER_ROOT_PASSWORD.setValue("dD5ed08c");
    GlobalConfiguration.SERVER_DATABASE_DIRECTORY.setValue("./target/databases");
    GlobalConfiguration.SERVER_ROOT_PATH.setValue("./target");
    GlobalConfiguration.SERVER_SECURITY_RELOAD_EVERY.setValue(100);
    SERVER = new ArcadeDBServer();
    SERVER.start();
    SEC = SERVER.getSecurity();
    final JSONObject types = new JSONObject().put("*", new JSONObject().put("access", new JSONArray(new String[] { "readRecord" })));
    final JSONObject g = SEC.getDatabaseGroupsConfiguration(DB);
    g.put("gFree", new JSONObject().put("types", types));
    g.put("gLimit5", new JSONObject().put("resultSetLimit", 5).put("types", types));
    g.put("gTimeout1", new JSONObject().put("readTimeout", 1).put("types", types));
    SEC.saveGroups();
    SERVER.getOrCreateDatabase(DB);
    final DatabaseInternal db = SERVER.getDatabase(DB);
    as("root", db);
    for (final String t : new String[] { "DocP0", "DocP1", "DocP2", "DocP3", "DocP4", "DocP5", "DocR", "DocW" }) {
      db.getSchema().createDocumentType(t);
      db.transaction(() -> { for (int i = 0; i < DOCS; i++) db.newDocument(t).save(); });
    }
  }

  @AfterAll
  static void down() {
    SERVER.stop();
    GlobalConfiguration.SERVER_ROOT_PASSWORD.setValue(null);
    FileUtils.deleteRecursively(new File("./target/config"));
    TestServerHelper.deleteDatabaseFolders(1);
    GlobalConfiguration.resetAll();
  }

  static SecurityDatabaseUser as(final String user, final DatabaseInternal db) {
    final SecurityDatabaseUser dbu = SEC.getUser(user).getDatabaseUser(db);
    DatabaseContext.INSTANCE.init(db).setCurrentUser(dbu);
    return dbu;
  }

  static void mk(final String user, final String group) {
    SEC.createUser(new JSONObject().put("name", user).put("password", SEC.encodePassword("pw-" + user))
        .put("databases", new JSONObject().put(DB, new JSONArray(new String[] { group }))));
  }

  /** rows read through the SQL path by the current user; -1 = TimeoutException */
  static int sql(final DatabaseInternal db, final String q) {
    int n = 0;
    try (final ResultSet rs = db.query("sql", q)) {
      while (rs.hasNext()) { rs.next(); n++; }
    } catch (final com.arcadedb.exception.TimeoutException e) {
      return -1;
    }
    return n;
  }

  /** PHASE 0: drop + recreate the SAME user name with a different group while the users watcher is re-reading the file all the time. */
  @Test
  void phase0_staleGroupsAfterRecreate() throws Exception {
    final DatabaseInternal db = SERVER.getDatabase(DB);
    final File usersFile = new File("./target/config/server-users.jsonl");
    final AtomicInteger stop = new AtomicInteger();
    final Thread toucher = new Thread(() -> {
      while (stop.get() == 0) { usersFile.setLastModified(System.currentTimeMillis() + 1000L * (long) (Math.random() * 5)); try { Thread.sleep(3); } catch (InterruptedException e) { return; } }
    });
    toucher.start();
    final String[][] cycle = { { "gFree", "-1" }, { "gLimit5", "5" }, { "gFree", "-1" }, { "gTimeout1", "-1" } };
    int bad = 0, total = 0, badGroup = 0;
    final int N = 1500;
    for (int i = 0; i < N; i++) {
      final String[] c = cycle[i % cycle.length];
      mk("U0", c[0]);
      if (ThreadLocalRandom.current().nextInt(3) == 0) Thread.sleep(ThreadLocalRandom.current().nextInt(40));
      final SecurityDatabaseUser dbu = as("U0", db);
      total++;
      final String[] groups = ((ServerSecurityDatabaseUser) dbu).getGroups();
      if (!(groups.length == 1 && groups[0].equals(c[0]))) badGroup++;
      final long wantLimit = Long.parseLong(c[1]);
      final long wantTimeout = c[0].equals("gTimeout1") ? 1 : -1;
      if (dbu.getResultSetLimit() != wantLimit || dbu.getReadTimeout() != wantTimeout) bad++;
      // also the live principal, as a wire-protocol connection / HTTP request would resolve it
      final ServerSecurityDatabaseUser live = SEC.getUser("U0").getDatabaseUser(db) instanceof ServerSecurityDatabaseUser x ? x : null;
      if (live != null && live.getResultSetLimit() != wantLimit) bad++;
      SEC.dropUser("U0");
    }
    stop.set(1);
    toucher.join();
    out("phase0 iterations=" + total + " wrongGroups=" + badGroup + " wrongQuota=" + bad + " (users file re-read forced ~every 100ms)");
  }

  /** PHASE 1: shared parsed statement / cached plan across principals. Each scenario has its own type (own SQL text). */
  @Test
  void phase1_sharedStatementAcrossUsers() {
    final DatabaseInternal db = SERVER.getDatabase(DB);
    mk("S5", "gLimit5");
    mk("ST", "gTimeout1");
    mk("FR", "gFree");
    try {
      // P0: strict(timeout) first, then free: does the free user inherit the 1ms timeout?
      as("ST", db); final int p0a = sql(db, "select from DocP0");
      as("FR", db); final int p0b = sql(db, "select from DocP0");
      as("root", db); final int p0c = sql(db, "select from DocP0");
      out("P0 strictTimeoutFirst: strict=" + p0a + " (expect -1) free=" + p0b + " root=" + p0c + " (expect " + DOCS + " each; -1=TimeoutException)");
      // P1: strict(limit) first, then free
      as("S5", db); final int p1a = sql(db, "select from DocP1");
      as("FR", db); final int p1b = sql(db, "select from DocP1");
      as("root", db); final int p1c = sql(db, "select from DocP1");
      out("P1 strictLimitFirst: strict=" + p1a + " (expect 5) free=" + p1b + " root=" + p1c + " (expect " + DOCS + " each)");
      // P2: free first, then strict limit
      as("FR", db); final int p2a = sql(db, "select from DocP2");
      as("S5", db); final int p2b = sql(db, "select from DocP2");
      out("P2 freeFirst->limit5: free=" + p2a + " (expect " + DOCS + ") strict=" + p2b + " (expect 5; " + DOCS + " = quota bypassed)");
      // P3: free first, then strict timeout
      as("FR", db); final int p3a = sql(db, "select from DocP3");
      as("ST", db); final int p3b = sql(db, "select from DocP3");
      out("P3 freeFirst->timeout1: free=" + p3a + " (expect " + DOCS + ") strict=" + p3b + " (expect -1; " + DOCS + " = quota bypassed)");
      // P4: root first, then strict limit / timeout, repeated several times
      as("root", db); final int p4a = sql(db, "select from DocP4");
      as("S5", db); final int p4b = sql(db, "select from DocP4");
      as("ST", db); final int p4c = sql(db, "select from DocP4");
      out("P4 rootFirst: root=" + p4a + " limit5=" + p4b + " (expect 5) timeout1=" + p4c + " (expect -1)");
      // P5: command()-path (also idempotent select) via query with parameter
      as("FR", db); final int p5a = sql(db, "select from DocP5 where @rid is not null");
      as("S5", db); final int p5b = sql(db, "select from DocP5 where @rid is not null");
      out("P5 free->limit5 with WHERE: free=" + p5a + " strict=" + p5b + " (expect " + DOCS + " / 5)");
    } finally {
      SEC.dropUser("S5"); SEC.dropUser("ST"); SEC.dropUser("FR");
    }
  }

  /** PHASE 2: concurrent same-text queries by limit-5 users and unrestricted users. */
  @Test
  void phase2_concurrentSameText() throws Exception {
    final DatabaseInternal db = SERVER.getDatabase(DB);
    final int T = 8, ITER = 1500;
    for (int t = 0; t < T; t++) mk(t % 2 == 0 ? "RS" + t : "RF" + t, t % 2 == 0 ? "gLimit5" : "gFree");
    final AtomicInteger bypass = new AtomicInteger(), poisoned = new AtomicInteger(), okStrict = new AtomicInteger(), okFree = new AtomicInteger();
    final CountDownLatch go = new CountDownLatch(1);
    final ExecutorService ex = Executors.newFixedThreadPool(T);
    final List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < T; t++) {
      final int tt = t;
      fs.add(ex.submit(() -> {
        final String name = tt % 2 == 0 ? "RS" + tt : "RF" + tt;
        go.await();
        as(name, db);
        for (int i = 0; i < ITER; i++) {
          final int n = sql(db, "select from DocR");
          if (tt % 2 == 0) { if (n == 5) okStrict.incrementAndGet(); else bypass.incrementAndGet(); }
          else { if (n == DOCS) okFree.incrementAndGet(); else poisoned.incrementAndGet(); }
        }
        return null;
      }));
    }
    go.countDown();
    for (final Future<?> f : fs) f.get();
    ex.shutdown();
    for (int t = 0; t < T; t++) SEC.dropUser(t % 2 == 0 ? "RS" + t : "RF" + t);
    out("phase2 strict(limit5): ok=" + okStrict + " BYPASSED=" + bypass + " | free: ok=" + okFree + " POISONED(limited)=" + poisoned);
  }
}
