import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.Schema;

import java.util.*;
import java.util.concurrent.atomic.*;

/** Workload dispatch plus W1 (documents with several index kinds, two types, counters). */
public class Workloads {
  static void schema(final String w, final Database db) throws Exception {
    switch (w) {
    case "w1" -> W1.schema(db);
    default -> Others.schema(w, db);
    }
  }

  static void write(final String w, final Database db) throws Exception {
    switch (w) {
    case "w1" -> W1.write(db);
    default -> Others.write(w, db);
    }
  }

  static void verify(final String w, final Database db, final Map<Integer, Hunt.TA> acks) throws Exception {
    switch (w) {
    case "w1" -> W1.verify(db, acks);
    default -> Others.verify(w, db, acks);
    }
  }

  /** Runs one writer thread body per tid; returns when stop is set. Exceptions after stop are ignored. */
  interface Body {
    void run(int tid, int t, Hunt.Ack ack) throws Exception;
  }

  static void runThreads(final int n, final Body body) throws Exception {
    final List<Thread> ts = new ArrayList<>();
    final java.io.File ready = new java.io.File(Hunt.ackDir, "ready-" + Hunt.epoch);
    for (int i = 0; i < n; i++) {
      final int tid = i, t = Hunt.epoch * 100 + i;
      final Thread th = new Thread(() -> {
        try (Hunt.Ack ack = new Hunt.Ack("e" + Hunt.epoch + "-t" + tid + ".log")) {
          body.run(tid, t, ack);
        } catch (final Throwable e) {
          if (Hunt.stop || Hunt.shuttingDown())
            return;
          System.out.println("WRITER_ERROR t=" + t + " " + e.getClass().getName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
          e.printStackTrace(System.out);
          System.out.flush();
          Runtime.getRuntime().halt(14);
        }
      }, "hunt-writer-" + tid);
      ts.add(th);
    }
    for (final Thread th : ts)
      th.start();
    try {
      ready.getParentFile().mkdirs();
      new java.io.FileOutputStream(ready).close();
    } catch (final java.io.IOException e) {
    }
    System.out.println("WRITING threads=" + n);
    System.out.flush();
    for (final Thread th : ts)
      th.join();
  }

  /** Commit with the engine's own retry on write conflicts; keeps trying while the conflict persists. */
  static void tx(final Database db, final Database.TransactionScope r) {
    for (int i = 0; ; i++) {
      try {
        db.transaction(r, false, 100);
        return;
      } catch (final NeedRetryException e) {
        if (Hunt.stop)
          throw e;
      }
    }
  }

  // ======================================================================== W1
  static class W1 {
    static void schema(final Database db) {
      db.command("sql", "CREATE DOCUMENT TYPE A");
      db.command("sql", "CREATE PROPERTY A.t INTEGER");
      db.command("sql", "CREATE PROPERTY A.s LONG");
      db.command("sql", "CREATE PROPERTY A.j INTEGER");
      db.command("sql", "CREATE PROPERTY A.k STRING");
      db.command("sql", "CREATE PROPERTY A.g INTEGER");
      db.command("sql", "CREATE PROPERTY A.gh INTEGER");
      db.command("sql", "CREATE PROPERTY A.hk STRING");
      db.command("sql", "CREATE PROPERTY A.c LONG");
      db.command("sql", "CREATE PROPERTY A.u LONG");
      if (Boolean.getBoolean("hunt.smallPages")) {
        final int ps = Integer.getInteger("hunt.indexPageSize", 16384);
        db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "A", new String[] { "k" }, ps);
        db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "A", new String[] { "g" }, ps);
        db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, "A", new String[] { "t", "s", "j" }, ps);
      } else {
        db.command("sql", "CREATE INDEX ON A (k) UNIQUE");
        db.command("sql", "CREATE INDEX ON A (g) NOTUNIQUE");
        db.command("sql", "CREATE INDEX ON A (t, s, j) UNIQUE");
      }
      db.command("sql", "CREATE INDEX ON A (hk) UNIQUE_HASH");
      db.command("sql", "CREATE INDEX ON A (gh) NOTUNIQUE_HASH");
      db.command("sql", "CREATE DOCUMENT TYPE B");
      db.command("sql", "CREATE PROPERTY B.t INTEGER");
      db.command("sql", "CREATE PROPERTY B.s LONG");
      db.command("sql", "CREATE PROPERTY B.c LONG");
      db.command("sql", "CREATE INDEX ON B (t, s) UNIQUE");
      db.command("sql", "CREATE INDEX ON B (t) NOTUNIQUE");
      db.command("sql", "CREATE DOCUMENT TYPE Cn");
      db.command("sql", "CREATE PROPERTY Cn.t INTEGER");
      db.command("sql", "CREATE PROPERTY Cn.n LONG");
      db.command("sql", "CREATE INDEX ON Cn (t) UNIQUE");
    }

    static int g0(final long t, final long s, final int j) {
      return (int) Math.floorMod(Hunt.h(t, s, j, 1), 50L);
    }

    static int g2(final long t, final long s) {
      return (int) Math.floorMod(Hunt.h(t, s, 9, 2), 50L);
    }

    static void write(final Database db) throws Exception {
      runThreads(Hunt.threads, (tid, t, ack) -> {
        final RID[] cn = new RID[1];
        tx(db, () -> cn[0] = db.newDocument("Cn").set("t", t).set("n", 0L).save().getIdentity());
        ack.line("S", true);
        final RID[] r0 = new RID[4], r1 = new RID[4];
        for (long s = 0; Hunt.go(s); s++) {
          ack.intent(s);
          final long fs = s;
          final RID[] n0 = new RID[1], n1 = new RID[1];
          tx(db, () -> {
            final MutableDocument a0 = db.newDocument("A").set("t", t).set("s", fs).set("j", 0).set("k", t + ":" + fs + ":0").set("g", g0(t, fs, 0)).set("gh", g0(t, fs, 0))
                .set("hk", "h" + t + "_" + fs + "_0").set("c", 3L).set("u", -1L);
            a0.save();
            final MutableDocument a1 = db.newDocument("A").set("t", t).set("s", fs).set("j", 1).set("k", t + ":" + fs + ":1").set("g", g0(t, fs, 1)).set("gh", g0(t, fs, 1))
                .set("hk", "h" + t + "_" + fs + "_1").set("c", 3L).set("u", -1L);
            a1.save();
            n0[0] = a0.getIdentity();
            n1[0] = a1.getIdentity();
            db.newDocument("B").set("t", t).set("s", fs).set("c", 5L).save();
            final MutableDocument c = db.lookupByRID(cn[0], true).asDocument().modify();
            c.set("n", c.getLong("n") + 1).save();
            if (fs % 4 == 3) {
              // update an earlier A record (an index key changes) and delete another one
              final RID upd = r0[(int) ((fs - 2) % 4)], del = r1[(int) ((fs - 1) % 4)];
              final MutableDocument u = db.lookupByRID(upd, true).asDocument().modify();
              u.set("g", g2(t, fs)).set("u", fs).save(); // gh (hash) is not changed: HASH key changes are #8983
              db.lookupByRID(del, true).delete();
            }
          });
          r0[(int) (s % 4)] = n0[0];
          r1[(int) (s % 4)] = n1[0];
          ack.acked(s);
        }
      });
    }

    static void verify(final Database db, final Map<Integer, Hunt.TA> acks) {
      final Map<String, Document> A = new HashMap<>(), B = new HashMap<>();
      final Map<Integer, Document> Cn = new HashMap<>();
      final Iterator<com.arcadedb.database.Record> ia = db.iterateType("A", false);
      while (ia.hasNext()) {
        final Document d = (Document) ia.next();
        final String key = d.getInteger("t") + ":" + d.getLong("s") + ":" + d.getInteger("j");
        if (A.put(key, d) != null)
          Hunt.viol("duplicate A record " + key);
      }
      final Iterator<com.arcadedb.database.Record> ib = db.iterateType("B", false);
      while (ib.hasNext()) {
        final Document d = (Document) ib.next();
        B.put(d.getInteger("t") + ":" + d.getLong("s"), d);
      }
      final Iterator<com.arcadedb.database.Record> ic = db.iterateType("Cn", false);
      while (ic.hasNext()) {
        final Document d = (Document) ic.next();
        Cn.put(d.getInteger("t"), d);
      }
      long totalTx = 0, sumA = 0, expA = 0, acked = 0;
      final Set<String> expectedKeys = new HashSet<>();
      for (final Hunt.TA ta : acks.values()) {
        final int t = ta.t;
        long p = -1;
        while (B.containsKey(t + ":" + (p + 1)))
          p++;
        // no hole: nothing beyond the prefix
        for (final String k : B.keySet())
          if (k.startsWith(t + ":") && Long.parseLong(k.substring(k.indexOf(':') + 1)) > p)
            Hunt.viol("thread " + t + ": B record " + k + " present although B " + t + ":" + (p + 1) + " is absent (partial commit order)");
        if (p < ta.maxAck)
          Hunt.viol("thread " + t + ": acknowledged commit " + ta.maxAck + " is lost, the last surviving commit is " + p + " (intent " + ta.maxIntent + ")");
        if (p > ta.maxIntent)
          Hunt.viol("thread " + t + ": commit " + p + " survived but the writer never started it (last intent " + ta.maxIntent + ")");
        final Document cn = Cn.get(t);
        if (cn == null) {
          if (ta.setupAcked || p >= 0)
            Hunt.viol("thread " + t + ": counter record missing (setup acknowledged=" + ta.setupAcked + ", surviving commits " + (p + 1) + ")");
        } else if (cn.getLong("n") != p + 1)
          Hunt.viol("thread " + t + ": counter says " + cn.getLong("n") + " commits, B has " + (p + 1));
        acked += ta.maxAck + 1;
        totalTx += p + 1;
        for (long s = 0; s <= p; s++) {
          final boolean upd = s + 2 <= p && (s + 2) % 4 == 3;
          final boolean del = s + 1 <= p && (s + 1) % 4 == 3;
          for (int j = 0; j < 2; j++) {
            final String key = t + ":" + s + ":" + j;
            final Document d = A.get(key);
            if (j == 1 && del) {
              if (d != null)
                Hunt.viol("A " + key + " should have been deleted by commit " + (s + 1) + " but exists");
              continue;
            }
            if (d == null) {
              Hunt.viol("A " + key + " missing although commit " + s + " survived");
              continue;
            }
            expectedKeys.add(key);
            final int g = j == 0 && upd ? g2(t, s + 2) : g0(t, s, j);
            final long u = j == 0 && upd ? s + 2 : -1;
            if (d.getInteger("g") != g || d.getInteger("gh") != g0(t, s, j) || d.getLong("u") != u || d.getLong("c") != 3L || !d.getString("k").equals(key.replace("/", ""))
                || !d.getString("hk").equals("h" + t + "_" + s + "_" + j))
              Hunt.viol("A " + key + " has wrong content: g=" + d.get("g") + " gh=" + d.get("gh") + " u=" + d.get("u") + " expected g=" + g + " u=" + u);
            sumA += d.getLong("c");
            expA += 3;
          }
        }
      }
      for (final String k : A.keySet())
        if (!expectedKeys.contains(k))
          Hunt.viol("A record " + k + " exists but no surviving commit wrote it (partial or foreign)");
      final long sqlSum = Hunt.sqlLong(db, "SELECT sum(c) AS c FROM A");
      if (sqlSum != sumA)
        Hunt.viol("SELECT sum(c) FROM A = " + sqlSum + ", the records add up to " + sumA);
      final long cnt = Hunt.sqlLong(db, "SELECT count(*) AS c FROM A");
      if (cnt != A.size())
        Hunt.viol("SELECT count(*) FROM A = " + cnt + ", a scan finds " + A.size());
      final long cb = Hunt.sqlLong(db, "SELECT count(*) AS c FROM B");
      if (cb != B.size())
        Hunt.viol("SELECT count(*) FROM B = " + cb + ", a scan finds " + B.size());
      // SQL through the index vs scan, per group value
      for (int g = 0; g < 50; g++) {
        final long viaIdx = Hunt.sqlLong(db, "SELECT count(*) AS c FROM A WHERE g = ?", g);
        long viaScan = 0;
        for (final Document d : A.values())
          if (d.getInteger("g") == g)
            viaScan++;
        if (viaIdx != viaScan)
          Hunt.viol("SELECT count(*) FROM A WHERE g = " + g + " (index) = " + viaIdx + ", the scan counts " + viaScan);
      }
      Hunt.checkIndexes(db, "A");
      Hunt.checkIndexes(db, "B");
      Hunt.checkIndexes(db, "Cn");
      System.out.println("W1 summary: surviving commits=" + totalTx + " acknowledged=" + acked + " A=" + A.size() + " B=" + B.size() + " threads=" + acks.size());
    }
  }
}
