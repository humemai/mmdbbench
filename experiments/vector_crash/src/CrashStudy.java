// Part of the vector crash and concurrency study of humemai/mmdbbench#107 (experiments/vector_crash/README.md). Engine API only, no maven.
// Study A (R3, crash consistency of an LSM_VECTOR index under kill -9). Modes (all through run_all.sh):
//   seed DB N0                       template database: N0 rows at version 0, unique id index, vector index (graph built), closed cleanly
//   child DB LEDGER KP SEED N0 STOP  the workload (inserts, rollbacks, updates, deletes, queries); writes a ledger; prints "M ..." markers; STOP = kill | calib | clean:<ms>
//   firstquery DB                    opens a database and runs one vector query (the target of the kill point `reopen`)
//   verify DB LEDGER N0 LABEL        reopen + every check; prints one "RES ..." line and up to five "EX ..." lines per violation class
//   drive LABEL KP ITERS TEMPLATE WORKROOT N0 OUTFILE   spawns children, kills them with SIGKILL (Process.destroyForcibly), runs verify, appends results
// Ledger lines (one write() each, so a kill -9 cannot lose them): II a b = insert of ids [a,b) is about to begin; I a b = it was committed (commit() returned);
// XI a b = a transaction inserting ids [a,b) is about to begin and WILL be rolled back (these ids must never appear); UI id v / U id v = update to version v intended / committed;
// DI id / D id = delete intended / committed. Version 0 of seed ids 0..N0-1 is in the template.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class CrashStudy {
  static final String T = "Memory";
  static final long RB_BASE = 50_000_000L;
  static final String NN = Common.nnSql(T, 10, 100);

  public static void main(final String[] a) throws Exception {
    switch (a[0]) {
    case "seed":
      Common.seed(a[1], T, 0, Integer.parseInt(a[2]));
      System.out.println("SEEDED " + a[1] + " n0 " + a[2]);
      break;
    case "child":
      System.exit(child(a[1], a[2], a[3], Long.parseLong(a[4]), Integer.parseInt(a[5]), a[6]));
      break;
    case "firstquery":
      System.exit(firstQuery(a[1]));
      break;
    case "selftest":
      System.exit(selftest());
      break;
    case "verify":
      System.exit(verify(a[1], a[2], Integer.parseInt(a[3]), a[4]));
      break;
    case "drive":
      System.exit(drive(a));
      break;
    default:
      System.err.println("usage: see the header of CrashStudy.java");
      System.exit(2);
    }
  }

  // ------------------------------------------------------------------------------------------------ child
  static String graphSig(final String dir) {
    long s = 0;
    final File[] fs = new File(dir).listFiles();
    if (fs == null)
      return "";
    for (final File f : fs)
      if (f.getName().contains("vecgraph") || f.getName().contains("vecordmap"))
        s = s * 31 + f.getName().hashCode() + f.length() * 7 + f.lastModified();
    return Long.toString(s);
  }

  static int child(final String dir, final String ledgerPath, final String kp, final long seed, final int n0, final String stop) throws Exception {
    final PrintStream out = System.out;
    final Common.Ledger L = new Common.Ledger(ledgerPath);
    final Random rnd = new Random(seed);
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      final Database db = f.open();
      if (!Common.engineCheck(db))
        return 4;
      final LSMVectorIndex idx = Common.lsm(db, T);
      idx.warmUp();
      final AtomicBoolean stopW = new AtomicBoolean();
      final long[] rbOn = { 0 }, rbOff = { 0 };
      final Thread w = new Thread(() -> {
        boolean rbState = false, seen = false;
        String sig = graphSig(dir);
        long lastCnt = Common.stat(idx.getStats(), "graphRebuildCount");
        while (!stopW.get()) {
          try {
            final Map<String, Long> stw = idx.getStats();
            final boolean now = Common.stat(stw, "asyncRebuildInProgress") != 0;
            final long cnt = Common.stat(stw, "graphRebuildCount");
            final long t = System.currentTimeMillis();
            // 2026-11-11: under this unthrottled write stream the accumulated mutations already exceed the threshold when a rebuild ends, so the next rebuild starts in the same millisecond and the flag never reads 0 between two polls (the 2026-11-11 dry run: 4 of 5 calibration runs saw no end of the first rebuild in 60 s). graphRebuildCount moving while the flag is set is the end of one rebuild and the start of the next. ArcadeDB 26.12.1 increments graphRebuildCount when it publishes the graph, before persisting it, so RB 0 marks the publish whenever a poll sees the count move with the flag still set (else the flag clearing, under one poll later); after a lone rebuild the RB 1 that follows covers its persistence (rb_alive_at_kill reads 1 there).
            if (cnt != lastCnt) {
              lastCnt = cnt;
              if (rbState && now) {
                rbOff[0] = t;
                out.println("M RB 0 " + t);
                rbOn[0] = t;
                out.println("M RB 1 " + t);
              }
            }
            if (now != rbState) {
              rbState = now;
              if (now) {
                seen = true;
                rbOn[0] = t;
              } else
                rbOff[0] = t;
              out.println("M RB " + (now ? 1 : 0) + " " + t);
            }
            if (seen) {
              final String s2 = graphSig(dir);
              if (!s2.equals(sig)) {
                sig = s2;
                out.println("M GF " + t);
              }
            }
            Thread.sleep(3);
          } catch (final InterruptedException e) {
            return;
          } catch (final Throwable e) {
            out.println("M WATCHERR " + e);
            return;
          }
        }
      }, "vcc-watch");
      w.setDaemon(true);
      w.start();

      final List<Long> live = new ArrayList<>();
      final Map<Long, Integer> ver = new HashMap<>();
      for (long i = 0; i < n0; i++) {
        live.add(i);
        ver.put(i, 0);
      }
      long nextId = n0, rb = RB_BASE;
      int acks = 0, step = 0;
      final long t0 = System.currentTimeMillis();
      final long limitMs = stop.startsWith("clean:") ? Long.parseLong(stop.substring(6)) : 90_000;
      out.println("M READY " + t0);
      long calibDoneAt = 0, nullSeen = 0;
      while (true) {
        final long now = System.currentTimeMillis();
        if (stop.startsWith("clean:") && now - t0 >= limitMs)
          break;
        if (stop.equals("calib")) {
          if (rbOff[0] != 0 && calibDoneAt == 0)
            calibDoneAt = now;
          if (calibDoneAt != 0 && now - calibDoneAt >= 300)
            break;
        }
        if (now - t0 > (stop.equals("calib") ? 60_000 : limitMs)) {
          out.println("M TIMEOUT");
          stopW.set(true);
          return 7;
        }
        final int r = rnd.nextInt(100);
        if (r < 55) {
          final int n = 1 + rnd.nextInt(20);
          L.line("II " + nextId + " " + (nextId + n));
          db.begin();
          for (int j = 0; j < n; j++)
            Common.exec(db, String.format(Common.INS_FMT, T), nextId + j, Common.vec(nextId + j, 0));
          db.commit();
          L.line("I " + nextId + " " + (nextId + n));
          for (int j = 0; j < n; j++) {
            live.add(nextId + j);
            ver.put(nextId + j, 0);
          }
          nextId += n;
          out.println("M ACK " + (++acks));
        } else if (r < 65) {
          final int n = 1 + rnd.nextInt(5);
          L.line("XI " + rb + " " + (rb + n));
          db.begin();
          for (int j = 0; j < n; j++)
            Common.exec(db, String.format(Common.INS_FMT, T), rb + j, Common.vec(rb + j, 0));
          db.rollback();
          rb += n;
        } else if (r < 80 && !live.isEmpty()) {
          final long id = live.get(rnd.nextInt(live.size()));
          final int v = ver.get(id) + 1;
          L.line("UI " + id + " " + v);
          db.begin();
          Common.exec(db, "UPDATE " + T + " SET embedding = ? WHERE id = ?", Common.vec(id, v), id);
          db.commit();
          L.line("U " + id + " " + v);
          ver.put(id, v);
          out.println("M ACK " + (++acks));
        } else if (r < 92 && !live.isEmpty()) {
          final int pos = rnd.nextInt(live.size());
          final long id = live.get(pos);
          L.line("DI " + id);
          db.begin();
          Common.exec(db, "DELETE FROM " + T + " WHERE id = ?", id);
          db.commit();
          L.line("D " + id);
          live.set(pos, live.get(live.size() - 1));
          live.remove(live.size() - 1);
          ver.remove(id);
          out.println("M ACK " + (++acks));
        } else if (!live.isEmpty()) {
          final long id = live.get(rnd.nextInt(live.size()));
          Common.ids(db, NN, Common.vec(id, ver.get(id)));
        }
        if (++step % 5 == 0 && !live.isEmpty()) {
          final long id = live.get(rnd.nextInt(live.size()));
          Common.ids(db, NN, Common.vec(id, ver.get(id)));   // the search path is what triggers the count-based rebuild
        }
        final long nr = Common.NULL_ROWS.get();   // a result row without an id seen by this process: told to the driver at once, a kill may follow
        if (nr != nullSeen) {
          nullSeen = nr;
          out.println("M NULL " + nr);
        }
      }
      stopW.set(true);
      db.close();
      L.close();
      out.println("M CLEAN " + System.currentTimeMillis());
      return 0;
    }
  }

  static int firstQuery(final String dir) throws Exception {
    final long t = System.nanoTime();
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      final Database db = f.open();
      System.out.println("M OPENED " + Common.f(Common.ms(t)));
      Common.ids(db, NN, Common.vec(-1, 0));
      if (Common.NULL_ROWS.get() > 0)
        System.out.println("M NULL " + Common.NULL_ROWS.get());
      System.out.println("M FQ " + Common.f(Common.ms(t)));
      db.close();
    }
    return 0;
  }

  // ------------------------------------------------------------------------------------------------ verify
  static final class Led {
    boolean existsAcked, delIntent, delAcked;
    int ackedVer, intentVer;
  }

  static boolean inRanges(final List<long[]> rs, final long id) {
    for (final long[] r : rs)
      if (id >= r[0] && id < r[1])
        return true;
    return false;
  }

  static String first5(final List<Long> l) {
    final StringBuilder b = new StringBuilder();
    for (int i = 0; i < Math.min(5, l.size()); i++)
      b.append(i == 0 ? "" : ",").append(l.get(i));
    return b.toString();
  }

  static int verify(final String dir, final String ledgerPath, final int n0, final String label) throws Exception {
    final StringBuilder res = new StringBuilder("RES label=" + label + " n0=" + n0);
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      final long tOpen = System.nanoTime();
      final Database db = f.open();
      res.append(" open_ms=").append(Common.f(Common.ms(tOpen)));
      if (!Common.engineCheck(db))
        return 4;
      final LSMVectorIndex idx = Common.lsm(db, T);
      long t = System.nanoTime();
      Common.ids(db, NN, Common.vec(-1, 0));
      res.append(" first_q_ms=").append(Common.f(Common.ms(t)));
      t = System.nanoTime();
      Common.ids(db, NN, Common.vec(-2, 0));
      res.append(" second_q_ms=").append(Common.f(Common.ms(t)));
      // settle: the background gap rebuild after reopen; time until no rebuild is running and the delta count has not moved for three polls
      t = System.nanoTime();
      long lastDelta = -2;
      int same = 0;
      while (Common.ms(t) < 60_000 && same < 3) {
        final Map<String, Long> st = idx.getStats();
        final long d = Common.stat(st, "deltaVectorsCount");
        same = (Common.stat(st, "asyncRebuildInProgress") == 0 && d == lastDelta) ? same + 1 : 0;
        lastDelta = d;
        Thread.sleep(100);
      }
      res.append(" settle_ms=").append(Common.f(Common.ms(t)));

      // ---- ledger
      final Map<Long, Led> led = new HashMap<>();
      for (long i = 0; i < n0; i++) {
        final Led l = new Led();
        l.existsAcked = true;
        led.put(i, l);
      }
      final List<long[]> ii = new ArrayList<>(), ack = new ArrayList<>(), xi = new ArrayList<>();
      final List<Long> recent = new ArrayList<>();
      final Set<String> ackedKeys = new HashSet<>();
      int lines = 0;
      final String all = Files.exists(Path.of(ledgerPath)) ? Files.readString(Path.of(ledgerPath), StandardCharsets.US_ASCII) : "";
      final int lastNl = all.lastIndexOf('\n');
      for (final String line : (lastNl < 0 ? "" : all.substring(0, lastNl)).split("\n")) {   // a torn last line (no newline) is ignored
        final String[] p = line.split(" ");
        try {
          lines++;
          switch (p[0]) {
          case "II":
            ii.add(new long[] { Long.parseLong(p[1]), Long.parseLong(p[2]) });
            break;
          case "I": {
            final long a0 = Long.parseLong(p[1]), b0 = Long.parseLong(p[2]);
            ack.add(new long[] { a0, b0 });
            ackedKeys.add(a0 + ":" + b0);
            for (long id = a0; id < b0; id++) {
              final Led l = new Led();
              l.existsAcked = true;
              led.put(id, l);
              recent.add(id);
            }
            break;
          }
          case "XI":
            xi.add(new long[] { Long.parseLong(p[1]), Long.parseLong(p[2]) });
            break;
          case "UI":
            led.get(Long.parseLong(p[1])).intentVer = Integer.parseInt(p[2]);
            break;
          case "U": {
            final Led l = led.get(Long.parseLong(p[1]));
            l.ackedVer = Integer.parseInt(p[2]);
            l.intentVer = Math.max(l.intentVer, l.ackedVer);
            recent.add(Long.parseLong(p[1]));
            break;
          }
          case "DI":
            led.get(Long.parseLong(p[1])).delIntent = true;
            break;
          case "D":
            led.get(Long.parseLong(p[1])).delAcked = true;
            break;
          default:
            break;
          }
        } catch (final RuntimeException e) {
          res.append(" ledger_parse_error=1");
        }
      }
      final List<Long> recentTail = recent.subList(Math.max(0, recent.size() - 100), recent.size());
      res.append(" ledger_lines=").append(lines);

      // ---- table scan (ground truth for the exact checks)
      final Map<Long, float[]> rows = new HashMap<>();
      int dup = 0, badVecType = 0;
      try (ResultSet rs = db.query("sql", "SELECT id, embedding FROM " + T)) {
        while (rs.hasNext()) {
          final Result r = rs.next();
          final long id = r.<Number>getProperty("id").longValue();
          final float[] v = Common.toFloats(r.<Object>getProperty("embedding"));
          if (v == null || v.length != Common.DIM)
            badVecType++;
          if (rows.put(id, v) != null)
            dup++;
        }
      }
      res.append(" rows=").append(rows.size()).append(" dup_rows=").append(dup).append(" bad_vec_type=").append(badVecType);

      final List<Long> lost = new ArrayList<>(), badVec = new ArrayList<>(), phantomRb = new ArrayList<>(), delPresent = new ArrayList<>(), unknown = new ArrayList<>(),
          partial = new ArrayList<>();
      final Map<Long, Integer> rowVer = new HashMap<>();
      int durableUnacked = 0;
      for (final Map.Entry<Long, Led> e : led.entrySet()) {
        final long id = e.getKey();
        final Led l = e.getValue();
        final float[] row = rows.get(id);
        if (l.delAcked) {
          if (row != null)
            delPresent.add(id);
          continue;
        }
        if (l.existsAcked && !l.delIntent && row == null)
          lost.add(id);
        if (row != null && row.length == Common.DIM) {
          int match = -1;
          for (int v = l.ackedVer; v <= l.intentVer && match < 0; v++)
            if (maxDiff(row, Common.vec(id, v)) < 1e-5)
              match = v;
          if (match < 0)
            badVec.add(id);
          else
            rowVer.put(id, match);
        }
      }
      for (final Map.Entry<Long, float[]> e : rows.entrySet()) {
        final long id = e.getKey();
        if (led.containsKey(id))
          continue;
        if (inRanges(xi, id))
          phantomRb.add(id);
        else if (inRanges(ii, id)) {
          durableUnacked++;
          if (e.getValue() == null || e.getValue().length != Common.DIM || !(maxDiff(e.getValue(), Common.vec(id, 0)) < 1e-5))
            badVec.add(id);
          else
            rowVer.put(id, 0);
        } else
          unknown.add(id);
      }
      for (final long[] r : ii) {   // an insert transaction that was never acknowledged: all of its rows or none
        if (ackedKeys.contains(r[0] + ":" + r[1]))
          continue;
        int present = 0;
        for (long id = r[0]; id < r[1]; id++)
          if (rows.containsKey(id))
            present++;
        if (present != 0 && present != r[1] - r[0])
          partial.add(r[0]);
      }
      res.append(" lost=").append(lost.size()).append(" bad_vec=").append(badVec.size()).append(" phantom_rb=").append(phantomRb.size()).append(" deleted_present=")
          .append(delPresent.size()).append(" unknown_rows=").append(unknown.size()).append(" partial_txn=").append(partial.size()).append(" durable_unacked=").append(durableUnacked);

      // ---- id index agrees with the table (sample of present ids plus deleted ids)
      final List<Long> present = new ArrayList<>(rowVer.keySet());
      final Random rnd = new Random(7);
      final List<Long> sample = new ArrayList<>();
      for (int i = 0; i < 300 && !present.isEmpty(); i++)
        sample.add(present.get(rnd.nextInt(present.size())));
      final List<Long> idxBad = new ArrayList<>();
      for (final long id : sample)
        if (countById(db, id) != 1)
          idxBad.add(id);
      int dn = 0;
      for (final Map.Entry<Long, Led> e : led.entrySet())
        if (e.getValue().delAcked && dn++ < 300 && countById(db, e.getKey()) != 0)
          idxBad.add(e.getKey());
      res.append(" idindex_bad=").append(idxBad.size());

      // ---- exact searches: engine SQL scan against the ids it must find
      final List<Long> exactSet = new ArrayList<>(sample.subList(0, Math.min(300, sample.size())));
      for (final long id : recentTail)
        if (rowVer.containsKey(id))
          exactSet.add(id);
      final List<Long> exactMiss = new ArrayList<>();
      for (final long id : exactSet) {
        final List<Long> top = Common.ids(db, Common.exactSql(T, 1), Common.vec(id, rowVer.get(id)));
        if (top.isEmpty() || top.get(0) != id)
          exactMiss.add(id);
      }
      res.append(" exact_checked=").append(exactSet.size()).append(" exact_miss=").append(exactMiss.size());

      // ---- graph searches: self query of every touched id plus a sample of seed ids; ghosts and deleted ids in any result
      final Set<Long> recentSet = new HashSet<>(recentTail);
      final List<Long> graphSet = new ArrayList<>();
      for (final long id : rowVer.keySet())
        if (id >= n0 || led.get(id) != null && (led.get(id).intentVer > 0 || led.get(id).delIntent))
          graphSet.add(id);
      for (int i = 0; i < 1000 && !present.isEmpty(); i++)
        graphSet.add(present.get(rnd.nextInt(present.size())));
      graphSet.addAll(recentSet);
      final List<Long> gMiss = new ArrayList<>(), gMissRecent = new ArrayList<>(), ghost = new ArrayList<>(), delReturned = new ArrayList<>();
      final Set<Long> seenGhost = new HashSet<>();
      int checked = 0;
      for (final long id : new HashSet<>(graphSet)) {
        if (!rowVer.containsKey(id))
          continue;
        checked++;
        final List<Long> top = Common.ids(db, NN, Common.vec(id, rowVer.get(id)));
        if (!top.contains(id)) {
          gMiss.add(id);
          if (recentSet.contains(id))
            gMissRecent.add(id);
        }
        for (final long r : top)
          if (!rows.containsKey(r) && seenGhost.add(r)) {
            ghost.add(r);
            if (led.containsKey(r) && led.get(r).delAcked)
              delReturned.add(r);
          }
      }
      int dq = 0;
      for (final Map.Entry<Long, Led> e : led.entrySet())   // queries by the last vector of a deleted id and by rolled-back vectors
        if (e.getValue().delAcked && dq++ < 300)
          for (final long r : Common.ids(db, NN, Common.vec(e.getKey(), e.getValue().intentVer)))
            if (!rows.containsKey(r) && seenGhost.add(r)) {
              ghost.add(r);
              delReturned.add(r);
            }
      int rq = 0;
      for (final long[] r : xi)
        for (long id = r[0]; id < r[1] && rq++ < 200; id++)
          for (final long x : Common.ids(db, NN, Common.vec(id, 0)))
            if (!rows.containsKey(x) && seenGhost.add(x))
              ghost.add(x);
      res.append(" graph_checked=").append(checked).append(" graph_miss=").append(gMiss.size()).append(" graph_miss_recent=").append(gMissRecent.size()).append(" ghost=")
          .append(ghost.size()).append(" deleted_returned=").append(delReturned.size());

      // ---- recall of the graph against exact (Java brute force over the table rows) on 200 held-out queries; the SQL scan is compared on 20 of them
      final long[] rid = new long[rows.size()];
      final float[][] rv = new float[rows.size()][];
      int k = 0;
      for (final Map.Entry<Long, float[]> e : rows.entrySet())
        if (e.getValue() != null && e.getValue().length == Common.DIM) {
          rid[k] = e.getKey();
          rv[k++] = e.getValue();
        }
      final long[] rid2 = Arrays.copyOf(rid, k);
      final float[][] rv2 = Arrays.copyOf(rv, k);
      double sum = 0, min = 1;
      int sqlMismatch = 0;
      final int NQ = 200;
      for (int j = 0; j < NQ; j++) {
        final float[] q = Common.vec(-2000 - j, 0);
        final List<Long> truth = Common.exactTop(q, rid2, rv2, 10);
        final List<Long> g = Common.ids(db, NN, q);
        int hit = 0;
        for (final long x : new HashSet<>(g))   // each returned id counts once: ten copies of one reference id are recall 0.1, not 1.0
          if (truth.contains(x))
            hit++;
        final double rc = truth.isEmpty() ? 1.0 : hit / (double) truth.size();
        sum += rc;
        min = Math.min(min, rc);
        if (j < 20 && !new HashSet<>(Common.ids(db, Common.exactSql(T, 10), q)).equals(new HashSet<>(truth)))
          sqlMismatch++;
      }
      res.append(" recall_mean=").append(Common.f(sum / NQ)).append(" recall_min=").append(Common.f(min)).append(" exact_sql_mismatch=").append(sqlMismatch);
      res.append(" null_rows=").append(Common.NULL_ROWS.get());
      res.append(" verify_exception=0");
      System.out.println(res);
      for (final String s : Common.NULL_ROW_EXAMPLES)
        System.out.println("EX null_rows " + s);
      ex("lost", lost);
      ex("bad_vec", badVec);
      ex("phantom_rb", phantomRb);
      ex("deleted_present", delPresent);
      ex("unknown_rows", unknown);
      ex("partial_txn", partial);
      ex("idindex_bad", idxBad);
      ex("exact_miss", exactMiss);
      ex("graph_miss_recent", gMissRecent);
      ex("ghost", ghost);
      ex("deleted_returned", delReturned);
      db.close();
      return 0;
    } catch (final Throwable e) {
      res.append(" verify_exception=1 exception_class=").append(e.getClass().getSimpleName());
      System.out.println(res);
      e.printStackTrace();
      return 5;
    }
  }

  static void ex(final String name, final List<Long> l) {
    if (!l.isEmpty())
      System.out.println("EX " + name + " " + first5(l));
  }

  static long countById(final Database db, final long id) {
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM " + T + " WHERE id = ?", id)) {
      return rs.hasNext() ? rs.next().<Number>getProperty("c").longValue() : -1;
    }
  }

  /** Largest absolute component difference; +Infinity when any component of either vector is NaN or infinite (Math.max would propagate NaN, and a NaN compares false against every tolerance). */
  static double maxDiff(final float[] a, final float[] b) {
    double m = 0;
    for (int i = 0; i < a.length; i++) {
      if (!Float.isFinite(a[i]) || !Float.isFinite(b[i]))
        return Double.POSITIVE_INFINITY;
      m = Math.max(m, Math.abs((double) a[i] - b[i]));
    }
    return m;
  }

  /** Self test of the vector comparison (humemai/mmdbbench#765): a NaN or infinite component is never "intact". Exit 0 when all cases hold. */
  static int selftest() {
    final float[] exp = Common.vec(7, 0);
    final float[] ok = exp.clone(), nan = exp.clone(), pinf = exp.clone(), ninf = exp.clone(), off = exp.clone();
    nan[3] = Float.NaN;
    pinf[5] = Float.POSITIVE_INFINITY;
    ninf[0] = Float.NEGATIVE_INFINITY;
    off[1] += 1e-3f;
    int bad = 0;
    bad += check("identical vector is intact", maxDiff(ok, exp) < 1e-5);
    bad += check("NaN component is not intact", !(maxDiff(nan, exp) < 1e-5) && maxDiff(nan, exp) >= 1e-5);
    bad += check("+Inf component is not intact", !(maxDiff(pinf, exp) < 1e-5) && maxDiff(pinf, exp) >= 1e-5);
    bad += check("-Inf component is not intact", !(maxDiff(ninf, exp) < 1e-5) && maxDiff(ninf, exp) >= 1e-5);
    bad += check("finite difference above the tolerance is not intact", !(maxDiff(off, exp) < 1e-5));
    return bad == 0 ? 0 : 1;
  }

  static int check(final String what, final boolean ok) {
    System.out.println((ok ? "PASS " : "FAIL ") + what);
    return ok ? 0 : 1;
  }

  // ------------------------------------------------------------------------------------------------ driver
  static final class Probe {
    volatile int acks;
    volatile long readyAt, rbOnAt, rbOffAt, gfAt, openedAt, fqAt;
    volatile boolean rbAlive, clean;
    volatile String last = "none";
    volatile long calibMs = -1;
    volatile long nulls;
    volatile Thread reader;
    volatile long gfT;   // the child's own timestamp of the first GF marker
    final List<long[]> rbEv = Collections.synchronizedList(new ArrayList<>());   // {state, child timestamp} of every RB marker, in order

    /** Wait (bounded) for the stdout reader to reach EOF, so every marker the child printed is processed before the final state is read. The child must have exited. */
    void drain() throws InterruptedException {
      final Thread r = reader;
      if (r != null)
        r.join(10_000);
    }

    /** The RB state as of `at` (child timestamps), not as of the moment the reader got to the marker: {alive 0/1, first on, last off} with 0 for none. */
    long[] rbAt(final long at) {
      long alive = 0, firstOn = 0, lastOff = 0;
      synchronized (rbEv) {
        for (final long[] e : rbEv) {
          if (e[1] > at)
            break;
          alive = e[0];
          if (e[0] == 1 && firstOn == 0)
            firstOn = e[1];
          if (e[0] == 0)
            lastOff = e[1];
        }
      }
      return new long[] { alive, firstOn, lastOff };
    }
  }

  /** Wait for a child to exit; one that outlives the wait is killed and reaped, and false is returned (it is never inspected as if it had exited). */
  static boolean reap(final Process p, final long seconds) throws InterruptedException {
    if (p.waitFor(seconds, TimeUnit.SECONDS))
      return true;
    p.destroyForcibly();
    p.waitFor();
    return false;
  }

  static Process spawn(final List<String> args, final Path err, final Probe pr) throws IOException {
    final List<String> cmd = new ArrayList<>();
    cmd.add(System.getProperty("vcc.java"));
    for (final String s : System.getProperty("vcc.jflags", "").trim().split("\\s+"))
      if (!s.isEmpty())
        cmd.add(s);
    cmd.add("-cp");
    cmd.add(System.getProperty("vcc.cp"));
    cmd.add("-Dvcc.engine.build=" + System.getProperty("vcc.engine.build", ""));
    cmd.add("CrashStudy");
    cmd.addAll(args);
    final ProcessBuilder pb = new ProcessBuilder(cmd);
    pb.redirectError(err.toFile());
    final Process p = pb.start();
    final Thread rd = new Thread(() -> {
      try (BufferedReader br = new BufferedReader(new InputStreamReader(p.getInputStream(), StandardCharsets.UTF_8))) {
        String s;
        while ((s = br.readLine()) != null) {
          final long now = System.currentTimeMillis();
          final String[] w = s.split(" ");
          if (!s.startsWith("M "))
            continue;
          if (w[1].equals("NULL")) {   // not a progress marker: it must not become last_marker
            pr.nulls = Long.parseLong(w[2]);
            continue;
          }
          pr.last = w[1];
          switch (w[1]) {
          case "READY":
            pr.readyAt = now;
            break;
          case "ACK":
            pr.acks = Integer.parseInt(w[2]);
            break;
          case "RB":
            pr.rbEv.add(new long[] { w[2].equals("1") ? 1 : 0, w.length > 3 ? Long.parseLong(w[3]) : now });
            if (w[2].equals("1")) {
              pr.rbAlive = true;
              if (pr.rbOnAt == 0)
                pr.rbOnAt = now;
            } else {
              pr.rbAlive = false;
              pr.rbOffAt = now;
              if (pr.calibMs < 0 && pr.rbOnAt != 0)
                pr.calibMs = now - pr.rbOnAt;
            }
            break;
          case "GF":
            if (pr.gfAt == 0) {
              pr.gfAt = now;
              pr.gfT = w.length > 2 ? Long.parseLong(w[2]) : now;
            }
            break;
          case "OPENED":
            pr.openedAt = now;
            break;
          case "FQ":
            pr.fqAt = now;
            break;
          case "CLEAN":
            pr.clean = true;
            break;
          default:
            break;
          }
        }
      } catch (final IOException e) {
        // process gone
      }
    }, "vcc-reader");
    rd.setDaemon(true);
    pr.reader = rd;
    rd.start();
    return p;
  }

  static String run(final List<String> args, final Path out, final Path err) throws Exception {
    final List<String> cmd = new ArrayList<>();
    cmd.add(System.getProperty("vcc.java"));
    for (final String s : System.getProperty("vcc.jflags", "").trim().split("\\s+"))
      if (!s.isEmpty())
        cmd.add(s);
    cmd.add("-cp");
    cmd.add(System.getProperty("vcc.cp"));
    cmd.add("-Dvcc.engine.build=" + System.getProperty("vcc.engine.build", ""));
    cmd.add("CrashStudy");
    cmd.addAll(args);
    final ProcessBuilder pb = new ProcessBuilder(cmd);
    pb.redirectOutput(out.toFile());
    pb.redirectError(err.toFile());
    final long t = System.nanoTime();
    final Process p = pb.start();
    if (!reap(p, 600))   // killed and reaped before the caller reads its output
      return "exit=timeout wall_ms=" + Common.f(Common.ms(t));
    return "exit=" + p.exitValue() + " wall_ms=" + Common.f(Common.ms(t));
  }

  static int drive(final String[] a) throws Exception {
    final String jdk = a[1], kp = a[2];
    final int iters = Integer.parseInt(a[3]), n0 = Integer.parseInt(a[6]);
    final Path template = Path.of(a[4]), root = Path.of(a[5]), outFile = Path.of(a[7]);
    final double dCal = Double.parseDouble(System.getProperty("vcc.D", "1500"));
    Files.createDirectories(root);
    if (kp.equals("calib")) {   // five uninterrupted runs, at least three valid: the duration of the first async rebuild (marker RB 1 to RB 0) under the workload. RB 0 is the publish of the new graph (graphRebuildCount moves), before its persistence, while asyncRebuildInProgress stays set; only when the publish and the whole persistence fall between two 3 ms polls does RB 0 come from the flag clearing, which is then less than one poll later
      final List<Long> ds = new ArrayList<>();
      for (int i = 1; i <= 5; i++) {
        final Path d = root.resolve("calib-" + i);
        Common.deleteTree(d);
        Files.createDirectories(d);
        Common.copyTree(template, d.resolve("db"));
        final Probe pr = new Probe();
        final Process p = spawn(List.of("child", d.resolve("db").toString(), d.resolve("ledger.txt").toString(), "calib", String.valueOf(1000 + i), String.valueOf(n0), "calib"),
            d.resolve("child.err"), pr);
        final boolean exited = reap(p, 120);
        pr.drain();
        final int cexit = exited ? p.exitValue() : -1;
        if (exited && cexit == 0 && pr.clean && pr.calibMs > 0)   // a child that failed after printing a rebuild duration must not set the delays of the later trials
          ds.add(pr.calibMs);
        Files.writeString(outFile, "CALIB jdk=" + jdk + " run=" + i + " rebuild_ms=" + pr.calibMs + " exit=" + (exited ? String.valueOf(cexit) : "timeout") + " clean=" + (pr.clean ? 1 : 0) + "\n", StandardOpenOption.CREATE, StandardOpenOption.APPEND);
        Common.deleteTree(d);
      }
      java.util.Collections.sort(ds);
      final long med = ds.isEmpty() ? -1 : ds.get(ds.size() / 2);
      Files.writeString(outFile, "D_MS=" + med + " jdk=" + jdk + " n=" + ds.size() + "\n", StandardOpenOption.CREATE, StandardOpenOption.APPEND);
      System.out.println("D_MS=" + med);
      return ds.size() >= 3 ? 0 : 1;
    }
    int valid = 0, attempts = 0;
    while (valid < iters && attempts < 2 * iters) {
      attempts++;
      final Random dr = new Random((kp + "/" + jdk).hashCode() * 1000003L + attempts);
      final Path d = root.resolve(kp + "-" + attempts);
      Common.deleteTree(d);
      Files.createDirectories(d);
      final Path db = d.resolve("db"), ledger = d.resolve("ledger.txt");
      Common.copyTree(template, db);
      final Probe pr = new Probe();
      Probe first = null;   // the first crashed process of the kill point `reopen`
      String info = "kp=" + kp + " jdk=" + jdk + " attempt=" + attempts;
      boolean validRun = true;
      final long seed = 4242L * attempts + kp.hashCode();
      if (kp.equals("control")) {
        // amendment A5: the stop time is uniform in 300 ms .. 2 x D + 2,000 ms, so the controls cover the table sizes of the killed runs; the child's limit is this stop time
        final long ms = 300 + dr.nextInt((int) Math.max(1, 2 * dCal + 2000 - 300) + 1);
        final Process p = spawn(List.of("child", db.toString(), ledger.toString(), kp, String.valueOf(seed), String.valueOf(n0), "clean:" + ms), d.resolve("child.err"), pr);
        final boolean exited = reap(p, 300);
        pr.drain();
        final int cexit = exited ? p.exitValue() : -1;
        validRun = exited && cexit == 0 && pr.clean;
        info += " delay_ms=" + ms + " child_exit=" + (exited ? String.valueOf(cexit) : "timeout");
      } else {
        Process p;
        long delay;
        if (kp.equals("reopen")) {   // first crash during inserts, then a second kill during the reopen and first query
          final Probe p1 = new Probe();
          first = p1;
          final Process c1 = spawn(List.of("child", db.toString(), ledger.toString(), "insert", String.valueOf(seed), String.valueOf(n0), "kill"), d.resolve("child1.err"), p1);
          final long d1 = 300 + dr.nextInt(700);
          final boolean c1Ready = waitUntil(() -> p1.readyAt != 0 && System.currentTimeMillis() - p1.readyAt >= d1, c1, 60_000);
          final boolean c1Alive = c1.isAlive();
          c1.destroyForcibly();
          c1.waitFor();
          p1.drain();
          if (!c1Ready || !c1Alive || c1.exitValue() != 137)   // the first crash must be a forced kill of a running child that got as far as READY
            validRun = false;
          final long tStart = System.currentTimeMillis();
          final long dl2 = dr.nextInt(1500);
          delay = dl2;
          p = spawn(List.of("firstquery", db.toString()), d.resolve("child.err"), pr);
          waitUntil(() -> System.currentTimeMillis() - tStart >= dl2, p, 60_000);
          info += " first_kill_ms=" + d1;
        } else {
          p = spawn(List.of("child", db.toString(), ledger.toString(), kp, String.valueOf(seed), String.valueOf(n0), "kill"), d.resolve("child.err"), pr);
          delay = 0;
          switch (kp) {
          case "insert": {
            final long dl = 50 + dr.nextInt(1450);
            delay = dl;
            validRun = waitUntil(() -> pr.readyAt != 0 && System.currentTimeMillis() - pr.readyAt >= dl, p, 60_000);
            break;
          }
          case "aftercommit": {
            final int kAck = 5 + dr.nextInt(400);
            final long dl = dr.nextInt(4);
            delay = dl;
            validRun = waitUntil(() -> pr.acks >= kAck, p, 60_000);
            if (validRun)
              Thread.sleep(dl);
            break;
          }
          case "rebuild": {
            final long dl = (long) (dr.nextDouble() * 1.2 * dCal);
            delay = dl;
            validRun = waitUntil(() -> pr.rbOnAt != 0 && System.currentTimeMillis() - pr.rbOnAt >= dl, p, 60_000);
            break;
          }
          case "swap": {
            final long dl = (long) (dCal * (0.9 + 0.25 * dr.nextDouble()));
            delay = dl;
            validRun = waitUntil(() -> pr.rbOnAt != 0 && System.currentTimeMillis() - pr.rbOnAt >= dl, p, 60_000);
            break;
          }
          case "graphwrite": {
            final long dl = dr.nextInt(80);
            delay = dl;
            validRun = waitUntil(() -> pr.gfAt != 0 && System.currentTimeMillis() - pr.gfAt >= dl, p, 60_000);
            break;
          }
          default:
            throw new IllegalArgumentException("kill point " + kp);
          }
        }
        final long killAt = System.currentTimeMillis();
        final boolean aliveBefore = p.isAlive();
        p.destroyForcibly();
        p.waitFor();
        pr.drain();
        final int exit = p.exitValue();
        if (!aliveBefore || exit != 137)
          validRun = false;
        if (kp.equals("reopen") && pr.fqAt != 0)   // the first query had already finished: this is not a kill during the reopen and first query
          validRun = false;
        final long[] rbk = pr.rbAt(killAt);   // the state at the kill from the markers' own timestamps, not from when the reader got to them
        info += " delay_ms=" + delay + " child_exit=" + exit + " rb_alive_at_kill=" + rbk[0] + " ms_since_rb_on=" + (rbk[1] == 0 ? -1 : killAt - rbk[1])
            + " ms_since_rb_off=" + (rbk[2] == 0 ? -1 : killAt - rbk[2]) + " ms_since_gf=" + (pr.gfT == 0 || pr.gfT > killAt ? -1 : killAt - pr.gfT) + " acks=" + pr.acks + " last_marker=" + pr.last
            + " d_cal_ms=" + (long) dCal;
      }
      final String v = run(List.of("verify", db.toString(), ledger.toString(), String.valueOf(n0), kp + "/" + jdk + "/" + attempts), d.resolve("verify.out"), d.resolve("verify.err"));
      final String vout = Files.exists(d.resolve("verify.out")) ? Files.readString(d.resolve("verify.out")) : "";
      String resLine = "";
      for (final String l : vout.split("\n"))
        if (l.startsWith("RES "))
          resLine = l.substring(4);
      if (resLine.isEmpty())
        resLine = "verify_exception=1 exception_class=NoResultLine";
      if (validRun)
        valid++;
      final long childNulls = pr.nulls + (first == null ? 0 : first.nulls);
      Files.writeString(outFile, "RUN " + info + " child_null_rows=" + childNulls + " valid=" + (validRun ? 1 : 0) + " verify_" + v.replace(" ", " verify_") + " " + resLine + "\n", StandardOpenOption.CREATE, StandardOpenOption.APPEND);
      if (childNulls == 0 && v.startsWith("exit=0 ") && validRun && cleanVerdict(resLine) && vout.lines().noneMatch(l -> l.startsWith("EX ")))
        Common.deleteTree(d);   // a clean valid run is deleted; violating or invalid ones stay on disk with their ledger, logs and database
    }
    System.out.println("drive " + kp + " jdk " + jdk + " valid " + valid + " of " + iters + " attempts " + attempts);
    return valid >= iters ? 0 : 1;
  }

  /** True when the RES line shows no violation: every violation counter is 0 and the verifier finished (`verify_exception=0`). The `EX` lines are examples only (`exact_sql_mismatch`, `dup_rows` and `bad_vec_type` print none). */
  static boolean cleanVerdict(final String resLine) {
    final String[] keys = { "lost", "bad_vec", "phantom_rb", "deleted_present", "unknown_rows", "partial_txn", "idindex_bad", "exact_miss", "graph_miss_recent", "ghost", "deleted_returned",
        "dup_rows", "bad_vec_type", "exact_sql_mismatch", "null_rows", "verify_exception" };
    final Map<String, String> kv = new HashMap<>();
    for (final String t : resLine.split(" ")) {
      final int i = t.indexOf('=');
      if (i > 0)
        kv.put(t.substring(0, i), t.substring(i + 1));
    }
    for (final String k : keys)
      if (!"0".equals(kv.get(k)))   // a missing counter is not clean either
        return false;
    return !kv.containsKey("ledger_parse_error") || "0".equals(kv.get("ledger_parse_error"));   // printed only when the ledger did not parse
  }

  interface Cond {
    boolean ok();
  }

  /** Polls every millisecond; false when the child exits first or the timeout passes. */
  static boolean waitUntil(final Cond c, final Process p, final long timeoutMs) throws InterruptedException {
    final long t = System.currentTimeMillis();
    while (System.currentTimeMillis() - t < timeoutMs) {
      if (c.ok())
        return true;
      if (!p.isAlive())
        return false;
      Thread.sleep(1);
    }
    return false;
  }
}
