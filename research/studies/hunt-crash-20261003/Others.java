import com.arcadedb.database.*;
import com.arcadedb.database.async.*;
import com.arcadedb.exception.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import com.arcadedb.utility.Pair;

import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.zip.CRC32;


/** W2 graph, W2B graph batch, W3 vector, W4 time series, W5 schema changes, W6 async and bulk, W7 large records. */
public class Others {
  static void schema(final String w, final Database db) throws Exception {
    switch (w) {
    case "w2", "w2b" -> W2.schema(db);
    case "w3" -> W3.schema(db);
    case "w4" -> W4.schema(db);
    case "w5" -> W5.schema(db);
    case "w6" -> W6.schema(db);
    case "w7" -> W7.schema(db);
    case "w8" -> W8.schema(db);
    case "w9" -> W9.schema(db);
    case "w10" -> W10.schema(db);
    case "w11" -> W11.schema(db);
    default -> throw new IllegalArgumentException(w);
    }
  }

  static void write(final String w, final Database db) throws Exception {
    switch (w) {
    case "w2" -> W2.write(db);
    case "w2b" -> W2.writeBatch(db);
    case "w3" -> W3.write(db);
    case "w4" -> W4.write(db);
    case "w5" -> W5.write(db);
    case "w6" -> W6.write(db);
    case "w7" -> W7.write(db);
    case "w8" -> W8.write(db);
    case "w9" -> W9.write(db);
    case "w10" -> W10.write(db);
    case "w11" -> W11.write(db);
    default -> throw new IllegalArgumentException(w);
    }
  }

  static void verify(final String w, final Database db, final Map<Integer, Hunt.TA> acks) throws Exception {
    switch (w) {
    case "w2" -> W2.verify(db, acks, false);
    case "w2b" -> W2.verify(db, acks, true);
    case "w3" -> W3.verify(db, acks);
    case "w4" -> W4.verify(db, acks);
    case "w5" -> W5.verify(db, acks);
    case "w6" -> W6.verify(db, acks);
    case "w7" -> W7.verify(db, acks);
    case "w8" -> W8.verify(db, acks);
    case "w9" -> W9.verify(db, acks);
    case "w10" -> W10.verify(db, acks);
    case "w11" -> W11.verify(db, acks);
    default -> throw new IllegalArgumentException(w);
    }
  }

  static void tx(final Database db, final Database.TransactionScope r) {
    Workloads.tx(db, r);
  }

  static Iterable<com.arcadedb.database.Record> scan(final Database db, final String type) {
    final Iterator<com.arcadedb.database.Record> it = db.iterateType(type, false);
    return () -> it;
  }

  // ======================================================================== W2: graph
  static class W2 {
    static void schema(final Database db) {
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.t INTEGER");
      db.command("sql", "CREATE PROPERTY V.s LONG");
      db.command("sql", "CREATE INDEX ON V (t, s) UNIQUE");
      db.command("sql", "CREATE VERTEX TYPE H");
      db.command("sql", "CREATE PROPERTY H.t INTEGER");
      db.command("sql", "CREATE PROPERTY H.n LONG");
      db.command("sql", "CREATE INDEX ON H (t) UNIQUE");
      db.command("sql", "CREATE EDGE TYPE E");
      db.command("sql", "CREATE PROPERTY E.k STRING");
    }

    static void write(final Database db) throws Exception {
      Workloads.runThreads(Hunt.threads, (tid, t, ack) -> {
        final RID[] hub = new RID[1];
        tx(db, () -> hub[0] = db.newVertex("H").set("t", t).set("n", 0L).save().getIdentity());
        ack.line("S", true);
        final RID[] ring = new RID[8];
        for (long s = 0; Hunt.go(s); s++) {
          ack.intent(s);
          final long fs = s;
          final RID[] mine = new RID[1];
          tx(db, () -> {
            final MutableVertex v = db.newVertex("V").set("t", t).set("s", fs);
            v.save();
            mine[0] = v.getIdentity();
            final MutableVertex h = db.lookupByRID(hub[0], true).asVertex().modify();
            h.set("n", h.getLong("n") + 1).save();
            h.newEdge("E", v, "k", "h" + t + "_" + fs);
            if (fs > 0)
              v.newEdge("E", ring[(int) ((fs - 1) % 8)], "k", "c" + t + "_" + fs);
            if (fs % 5 == 4)
              db.lookupByRID(ring[(int) ((fs - 3) % 8)], true).asVertex().delete();
          });
          ring[(int) (s % 8)] = mine[0];
          ack.acked(s);
        }
      });
    }

    /** Each unit is one GraphBatch session: 8 vertices chained to each other and hung off the hub, committed by close(). */
    static void writeBatch(final Database db) throws Exception {
      Workloads.runThreads(1, (tid, t, ack) -> { // one GraphBatch at a time per database
        final RID[] hub = new RID[1];
        tx(db, () -> hub[0] = db.newVertex("H").set("t", t).set("n", 0L).save().getIdentity());
        ack.line("S", true);
        for (long s = 0; Hunt.go(s); s++) {
          ack.intent(s);
          // a session is s' = s: vertices (t, s*8 .. s*8+7)
          try (GraphBatch b = db.batch().withBatchSize(64).withWAL(true).withCommitEvery(0).withLightEdges(false).build()) {
            final RID[] vr = new RID[8];
            db.begin();
            for (int i = 0; i < 8; i++)
              vr[i] = b.newVertex("V").set("t", t).set("s", s * 8 + i).save().getIdentity();
            db.commit();
            for (int i = 0; i < 8; i++) {
              final long vs = s * 8 + i;
              b.newEdge(hub[0], "E", vr[i], "k", "h" + t + "_" + vs);
              if (i > 0)
                b.newEdge(vr[i], "E", vr[i - 1], "k", "c" + t + "_" + vs);
            }
          }
          final long fs = s;
          tx(db, () -> {
            final MutableVertex h = db.lookupByRID(hub[0], true).asVertex().modify();
            h.set("n", h.getLong("n") + 1).save();
          });
          ack.acked(s);
        }
      });
    }

    static void verify(final Database db, final Map<Integer, Hunt.TA> acks, final boolean batch) {
      final Map<String, Vertex> V = new HashMap<>();
      final Map<Integer, Vertex> H = new HashMap<>();
      for (final com.arcadedb.database.Record r : scan(db, "V")) {
        final Vertex v = r.asVertex();
        if (V.put(v.getInteger("t") + ":" + v.getLong("s"), v) != null)
          Hunt.viol("duplicate vertex " + v.getInteger("t") + ":" + v.getLong("s"));
      }
      for (final com.arcadedb.database.Record r : scan(db, "H"))
        H.put(r.asVertex().getInteger("t"), r.asVertex());
      final Map<RID, Edge> E = new HashMap<>();
      for (final com.arcadedb.database.Record r : scan(db, "E"))
        E.put(r.getIdentity(), r.asEdge());

      final Map<RID, String> vname = new HashMap<>();
      for (final Map.Entry<String, Vertex> e : V.entrySet())
        vname.put(e.getValue().getIdentity(), "V" + e.getKey());
      for (final Map.Entry<Integer, Vertex> e : H.entrySet())
        vname.put(e.getValue().getIdentity(), "H" + e.getKey());

      final Set<String> expectedEdges = new HashSet<>();
      final Set<String> expectedV = new HashSet<>();
      long acked = 0, total = 0;
      for (final Hunt.TA ta : acks.values()) {
        final int t = ta.t;
        final Vertex h = H.get(t);
        if (h == null) {
          if (ta.setupAcked || ta.maxAck >= 0)
            Hunt.viol("thread " + t + ": hub vertex missing");
          continue;
        }
        final long n = h.getLong("n");
        final long p = n - 1;
        if (p < ta.maxAck)
          Hunt.viol("thread " + t + ": acknowledged unit " + ta.maxAck + " is lost, hub counts " + n + " units (intent " + ta.maxIntent + ")");
        if (p > ta.maxIntent)
          Hunt.viol("thread " + t + ": unit " + p + " survived but was never started (intent " + ta.maxIntent + ")");
        acked += ta.maxAck + 1;
        total += n;
        if (!batch) {
          for (long s = 0; s <= p; s++) {
            final boolean deleted = s % 5 == 1 && s + 3 <= p;
            final Vertex v = V.get(t + ":" + s);
            if (deleted) {
              if (v != null)
                Hunt.viol("vertex " + t + ":" + s + " should be deleted but exists");
              continue;
            }
            if (v == null) {
              Hunt.viol("vertex " + t + ":" + s + " missing although unit " + s + " survived (hub counts " + n + ")");
              continue;
            }
            expectedV.add(t + ":" + s);
            expectedEdges.add("H" + t + "->V" + t + ":" + s);
            if (s > 0 && V.containsKey(t + ":" + (s - 1)) && !(((s - 1) % 5 == 1) && s - 1 + 3 <= p))
              expectedEdges.add("V" + t + ":" + s + "->V" + t + ":" + (s - 1));
          }
        } else {
          for (long u = 0; u <= p; u++)
            for (int i = 0; i < 8; i++) {
              final long s = u * 8 + i;
              if (!V.containsKey(t + ":" + s))
                Hunt.viol("vertex " + t + ":" + s + " missing although unit " + u + " was acknowledged-or-counted");
              expectedV.add(t + ":" + s);
              expectedEdges.add("H" + t + "->V" + t + ":" + s);
              if (i > 0)
                expectedEdges.add("V" + t + ":" + s + "->V" + t + ":" + (s - 1));
            }
        }
      }
      // vertices that nothing counted: partial or foreign (for the batch workload the in-flight session may legitimately leave some)
      final Hunt.TA any = acks.values().stream().findFirst().orElse(null);
      int stray = 0;
      for (final String k : V.keySet())
        if (!expectedV.contains(k)) {
          stray++;
          if (!batch)
            Hunt.viol("vertex " + k + " exists but no surviving unit created it");
        }
      if (batch && stray > 0)
        Hunt.note("graph batch: " + stray + " vertices of in-flight sessions survived (a session is not atomic)");
      // edges
      final Set<String> actualEdges = new HashSet<>();
      for (final Edge e : E.values()) {
        final String o = vname.get(e.getOut()), i = vname.get(e.getIn());
        if (o == null || i == null) {
          Hunt.viol("edge " + e.getIdentity() + " points to a vertex that does not exist (out " + e.getOut() + " in " + e.getIn() + ")");
          continue;
        }
        final String key = o + "->" + i;
        if (!actualEdges.add(key))
          Hunt.viol("duplicate edge " + key);
      }
      for (final String k : expectedEdges)
        if (!actualEdges.contains(k))
          Hunt.viol("edge " + k + " missing");
      for (final String k : actualEdges)
        if (!expectedEdges.contains(k) && !(batch && !expectedV.contains(k.substring(k.indexOf("->V") + 3))))
          Hunt.viol("edge " + k + " exists but no surviving unit created it");
      // both directions through the vertices
      long outSum = 0, inSum = 0;
      final List<Vertex> all = new ArrayList<>(V.values());
      all.addAll(H.values());
      int dirBad = 0;
      for (final Vertex v : all) {
        final Set<RID> outs = new HashSet<>(), ins = new HashSet<>();
        for (final Edge e : v.getEdges(Vertex.DIRECTION.OUT, "E")) {
          outs.add(e.getIdentity());
          if (!E.containsKey(e.getIdentity()))
            Hunt.viol("vertex " + vname.get(v.getIdentity()) + " lists an outgoing edge " + e.getIdentity() + " that does not exist");
          else if (!e.getOut().equals(v.getIdentity()))
            Hunt.viol("vertex " + vname.get(v.getIdentity()) + " lists outgoing edge " + e.getIdentity() + " whose out vertex is " + e.getOut());
        }
        for (final Edge e : v.getEdges(Vertex.DIRECTION.IN, "E")) {
          ins.add(e.getIdentity());
          if (!E.containsKey(e.getIdentity()))
            Hunt.viol("vertex " + vname.get(v.getIdentity()) + " lists an incoming edge " + e.getIdentity() + " that does not exist");
          else if (!e.getIn().equals(v.getIdentity()))
            Hunt.viol("vertex " + vname.get(v.getIdentity()) + " lists incoming edge " + e.getIdentity() + " whose in vertex is " + e.getIn());
        }
        if (v.countEdges(Vertex.DIRECTION.OUT, "E") != outs.size() || v.countEdges(Vertex.DIRECTION.IN, "E") != ins.size())
          Hunt.viol("vertex " + vname.get(v.getIdentity()) + " countEdges out/in " + v.countEdges(Vertex.DIRECTION.OUT, "E") + "/" + v.countEdges(Vertex.DIRECTION.IN, "E") + " but the lists hold "
              + outs.size() + "/" + ins.size());
        outSum += outs.size();
        inSum += ins.size();
        // edges of the scan that start/end here must be in the lists
        // (checked below through the totals and the per-edge pass)
      }
      final Map<RID, Set<RID>> outOf = new HashMap<>(), inOf = new HashMap<>();
      for (final Edge e : E.values()) {
        final String tn = vname.get(e.getIn());
        if (batch && tn != null && tn.startsWith("V") && !expectedV.contains(tn.substring(1)))
          continue; // an edge of the in-flight graph batch session
        outOf.computeIfAbsent(e.getOut(), k -> new HashSet<>()).add(e.getIdentity());
        inOf.computeIfAbsent(e.getIn(), k -> new HashSet<>()).add(e.getIdentity());
      }
      for (final Vertex v : all) {
        final Set<RID> outs = new HashSet<>(), ins = new HashSet<>();
        for (final Edge e : v.getEdges(Vertex.DIRECTION.OUT, "E"))
          outs.add(e.getIdentity());
        for (final Edge e : v.getEdges(Vertex.DIRECTION.IN, "E"))
          ins.add(e.getIdentity());
        final String vn = vname.get(v.getIdentity());
        final boolean inflight = batch && vn != null && vn.startsWith("V") && !expectedV.contains(vn.substring(1));
        if (inflight)
          continue; // a graph batch session is not atomic: its incoming edges are connected by close()
        if (batch)
          outs.removeIf(er -> {
            final Edge ee = E.get(er);
            final String tn2 = ee == null ? null : vname.get(ee.getIn());
            return tn2 != null && tn2.startsWith("V") && !expectedV.contains(tn2.substring(1));
          });
        if (!outs.equals(outOf.getOrDefault(v.getIdentity(), Set.of())) && dirBad++ < 5)
          Hunt.viol("vertex " + vname.get(v.getIdentity()) + " outgoing list " + outs.size() + " disagrees with the edges that start there (" + outOf.getOrDefault(v.getIdentity(), Set.of()).size() + ")");
        if (!ins.equals(inOf.getOrDefault(v.getIdentity(), Set.of())) && dirBad++ < 5)
          Hunt.viol("vertex " + vname.get(v.getIdentity()) + " incoming list " + ins.size() + " disagrees with the edges that end there (" + inOf.getOrDefault(v.getIdentity(), Set.of()).size() + ")");
      }
      if ((outSum != E.size() || inSum != E.size()) && !(batch && stray > 0))
        Hunt.viol("edge count " + E.size() + " but outgoing lists add up to " + outSum + " and incoming lists to " + inSum);
      final long sqlE = Hunt.sqlLong(db, "SELECT count(*) AS c FROM E");
      if (sqlE != E.size())
        Hunt.viol("SELECT count(*) FROM E = " + sqlE + ", a scan finds " + E.size());
      Hunt.checkIndexes(db, "V");
      Hunt.checkIndexes(db, "H");
      System.out.println("W2 summary: units=" + total + " acknowledged=" + acked + " V=" + V.size() + " E=" + E.size());
    }
  }

  // ======================================================================== W3: vector
  static class W3 {
    static final int DIM = 8;

    static void schema(final Database db) {
      db.command("sql", "CREATE DOCUMENT TYPE P");
      db.command("sql", "CREATE PROPERTY P.pid LONG");
      db.command("sql", "CREATE PROPERTY P.t INTEGER");
      db.command("sql", "CREATE PROPERTY P.s LONG");
      db.command("sql", "CREATE PROPERTY P.gen INTEGER");
      db.command("sql", "CREATE PROPERTY P.emb ARRAY_OF_FLOATS");
      db.command("sql", "CREATE INDEX ON P (pid) UNIQUE");
      db.command("sql", "CREATE INDEX ON P (emb) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"COSINE\", \"mutationsBeforeRebuild\": 150 }");
      db.command("sql", "CREATE DOCUMENT TYPE Cn");
      db.command("sql", "CREATE PROPERTY Cn.t INTEGER");
      db.command("sql", "CREATE PROPERTY Cn.n LONG");
      db.command("sql", "CREATE INDEX ON Cn (t) UNIQUE");
    }

    static float[] vec(final long t, final long s, final int gen) {
      final float[] v = new float[DIM];
      for (int i = 0; i < DIM; i++)
        v[i] = (float) ((Hunt.h(t, s, gen * 31 + i, 7) >>> 11) * (1.0 / (1L << 53)) * 2 - 1);
      return v;
    }

    static void write(final Database db) throws Exception {
      final Thread compactor = new Thread(() -> {
        try {
          Thread.sleep(300);
          while (!Hunt.stop) {
            try (ResultSet rs = db.command("sql", "COMPACT INDEX `P[emb]`")) {
              while (rs.hasNext())
                rs.next();
            } catch (final Exception e) {
              if (Hunt.stop)
                return;
              System.out.println("COMPACT_ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
            }
            Thread.sleep(250);
          }
        } catch (final InterruptedException e) {
        }
      }, "hunt-compactor");
      compactor.setDaemon(true);
      compactor.start();
      Workloads.runThreads(Hunt.threads, (tid, t, ack) -> {
        final RID[] cn = new RID[1];
        tx(db, () -> cn[0] = db.newDocument("Cn").set("t", t).set("n", 0L).save().getIdentity());
        ack.line("S", true);
        final RID[] ring = new RID[8];
        for (long s = 0; Hunt.go(s); s++) {
          ack.intent(s);
          final long fs = s;
          final RID[] mine = new RID[1];
          tx(db, () -> {
            final MutableDocument d = db.newDocument("P").set("pid", t * 1_000_000L + fs).set("t", t).set("s", fs).set("gen", 0).set("emb", vec(t, fs, 0));
            d.save();
            mine[0] = d.getIdentity();
            final MutableDocument c = db.lookupByRID(cn[0], true).asDocument().modify();
            c.set("n", c.getLong("n") + 1).save();
            if (fs % 5 == 4)
              db.lookupByRID(ring[(int) ((fs - 3) % 8)], true).asDocument().modify().set("gen", 1).set("emb", vec(t, fs - 3, 1)).save();
            if (fs % 7 == 6)
              db.lookupByRID(ring[(int) ((fs - 4) % 8)], true).delete();
          });
          ring[(int) (s % 8)] = mine[0];
          ack.acked(s);
        }
      });
    }

    static double cosDist(final float[] a, final float[] b) {
      double dot = 0, na = 0, nb = 0;
      for (int i = 0; i < a.length; i++) {
        dot += a[i] * b[i];
        na += a[i] * a[i];
        nb += b[i] * b[i];
      }
      return 1.0 - dot / (Math.sqrt(na) * Math.sqrt(nb));
    }

    static void verify(final Database db, final Map<Integer, Hunt.TA> acks) {
      final Map<String, Document> P = new HashMap<>();
      final Map<Integer, Document> Cn = new HashMap<>();
      for (final com.arcadedb.database.Record r : scan(db, "P")) {
        final Document d = (Document) r;
        P.put(d.getInteger("t") + ":" + d.getLong("s"), d);
      }
      for (final com.arcadedb.database.Record r : scan(db, "Cn"))
        Cn.put(((Document) r).getInteger("t"), (Document) r);
      final Set<String> expected = new HashSet<>();
      final Map<RID, float[]> live = new HashMap<>();
      long total = 0, acked = 0;
      for (final Hunt.TA ta : acks.values()) {
        final int t = ta.t;
        final Document cn = Cn.get(t);
        if (cn == null) {
          if (ta.setupAcked || ta.maxAck >= 0)
            Hunt.viol("thread " + t + ": counter missing");
          continue;
        }
        final long n = cn.getLong("n"), p = n - 1;
        if (p < ta.maxAck)
          Hunt.viol("thread " + t + ": acknowledged commit " + ta.maxAck + " lost, counter says " + n + " (intent " + ta.maxIntent + ")");
        if (p > ta.maxIntent)
          Hunt.viol("thread " + t + ": commit " + p + " survived but was never started");
        acked += ta.maxAck + 1;
        total += n;
        for (long s = 0; s <= p; s++) {
          final boolean deleted = s % 7 == 2 && s + 4 <= p;
          final Document d = P.get(t + ":" + s);
          if (deleted) {
            if (d != null)
              Hunt.viol("P " + t + ":" + s + " should be deleted but exists");
            continue;
          }
          if (d == null) {
            Hunt.viol("P " + t + ":" + s + " missing although commit " + s + " survived");
            continue;
          }
          expected.add(t + ":" + s);
          final int gen = s % 5 == 1 && s + 3 <= p ? 1 : 0;
          final float[] ev = vec(t, s, gen);
          final float[] got = toFloats(d.get("emb"));
          if (d.getInteger("gen") != gen || !Arrays.equals(got, ev))
            Hunt.viol("P " + t + ":" + s + " has gen=" + d.get("gen") + " vector " + Arrays.toString(got) + ", expected gen=" + gen + " " + Arrays.toString(ev));
          live.put(d.getIdentity(), ev);
        }
      }
      for (final String k : P.keySet())
        if (!expected.contains(k))
          Hunt.viol("P " + k + " exists but no surviving commit wrote it");
      Hunt.checkIndexes(db, "P");
      // vector queries against brute force over the surviving records
      final TypeIndex vi = (TypeIndex) db.getSchema().getIndexByName("P[emb]");
      final List<Map.Entry<RID, float[]>> entries = new ArrayList<>(live.entrySet());
      final Random rnd = new Random(Hunt.seed);
      int ownFirst = 0, queries = 0, wrongDist = 0, ghost = 0, sqlDiff = 0;
      double recall = 0;
      final int Q = Math.min(Integer.getInteger("hunt.vecQueries", 400), entries.size());
      for (int qi = 0; qi < Q; qi++) {
        final Map.Entry<RID, float[]> q = entries.size() <= Q ? entries.get(qi) : entries.get(rnd.nextInt(entries.size()));
        final int k = 10;
        // brute force
        final List<Pair<RID, Double>> bf = new ArrayList<>();
        for (final Map.Entry<RID, float[]> e : entries)
          bf.add(new Pair<>(e.getKey(), cosDist(q.getValue(), e.getValue())));
        bf.sort(Comparator.comparingDouble(Pair::getSecond));
        final List<Pair<RID, Float>> hits = new ArrayList<>();
        for (final com.arcadedb.index.IndexInternal ii : vi.getIndexesOnBuckets())
          hits.addAll(((LSMVectorIndex) ii).findNeighborsFromVector(q.getValue(), k, 100, null));
        hits.sort(Comparator.comparingDouble(Pair::getSecond));
        queries++;
        if (!hits.isEmpty() && hits.get(0).getFirst().equals(q.getKey()))
          ownFirst++;
        else if (!hits.isEmpty() && Math.abs(hits.get(0).getSecond()) < 1e-4)
          ownFirst++; // duplicate vector at distance 0
        final Set<RID> exact = new HashSet<>();
        for (int i = 0; i < Math.min(k, bf.size()); i++)
          exact.add(bf.get(i).getFirst());
        int found = 0;
        for (final Pair<RID, Float> h : hits) {
          final float[] stored = live.get(h.getFirst());
          if (stored == null) {
            ghost++;
            continue;
          }
          if (Math.abs(cosDist(q.getValue(), stored) - h.getSecond()) > 1e-3)
            wrongDist++;
          if (exact.contains(h.getFirst()))
            found++;
        }
        recall += exact.isEmpty() ? 1 : found / (double) exact.size();
        // the same question through SQL
        if (qi < 10) {
          final Set<RID> viaSql = new HashSet<>();
          try (ResultSet rs = db.query("sql", "SELECT expand(vectorNeighbors('P[emb]', ?, ?, ?))", q.getValue(), k, 100)) {
            while (rs.hasNext()) {
              final Result r = rs.next();
              if (r.getIdentity().isPresent())
                viaSql.add(r.getIdentity().get());
              else if (r.getProperty("@rid") != null)
                viaSql.add(((Identifiable) r.getProperty("@rid")).getIdentity());
            }
          }
          for (final RID r : viaSql)
            if (!live.containsKey(r)) {
              sqlDiff++;
              break;
            }
        }
      }
      if (ghost > 0)
        Hunt.viol("vector search returned " + ghost + " records that do not exist (deleted or foreign)");
      if (wrongDist > 0)
        Hunt.viol("vector search reported a distance that is not the distance to the record's stored vector, " + wrongDist + " times");
      if (sqlDiff > 0)
        Hunt.viol("vectorNeighbors() returned a record that does not exist in " + sqlDiff + " of 10 queries");
      if (queries > 0 && ownFirst < queries)
        Hunt.viol("vector search with a stored vector returned another record first in " + (queries - ownFirst) + " of " + queries + " queries");
      if (vi.countEntries() != live.size())
        Hunt.note("vector index countEntries=" + vi.countEntries() + " live records=" + live.size());
      System.out.println("W3 summary: commits=" + total + " acknowledged=" + acked + " P=" + P.size() + " selfFirst=" + ownFirst + "/" + queries + " recall@10=" + (queries == 0 ? 1 : String.format("%.3f", recall / queries)));
    }

    static float[] toFloats(final Object o) {
      if (o instanceof float[])
        return (float[]) o;
      if (o instanceof List) {
        final List<?> l = (List<?>) o;
        final float[] f = new float[l.size()];
        for (int i = 0; i < f.length; i++)
          f[i] = ((Number) l.get(i)).floatValue();
        return f;
      }
      if (o instanceof Object[]) {
        final Object[] l = (Object[]) o;
        final float[] f = new float[l.length];
        for (int i = 0; i < f.length; i++)
          f[i] = ((Number) l[i]).floatValue();
        return f;
      }
      return new float[0];
    }
  }

  // ======================================================================== W4: time series
  static class W4 {
    static final long T0 = 1_700_000_000_000L;
    static final int ROWS = 4;

    static void schema(final Database db) {
      db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (v DOUBLE, n LONG) SHARDS 2");
      db.command("sql", "CREATE DOCUMENT TYPE Cn");
      db.command("sql", "CREATE PROPERTY Cn.t INTEGER");
      db.command("sql", "CREATE PROPERTY Cn.n LONG");
      db.command("sql", "CREATE INDEX ON Cn (t) UNIQUE");
    }

    static long tsOf(final long t, final long s, final int j) {
      return T0 + t * 10_000_000L + s * 10 + j;
    }

    static double vOf(final long t, final long s, final int j) {
      return (Hunt.h(t, s, j, 3) % 100000) / 100.0;
    }

    static void write(final Database db) throws Exception {
      final Thread compactor = new Thread(() -> {
        try {
          Thread.sleep(400);
          while (!Hunt.stop) {
            try (ResultSet rs = db.command("sql", "COMPACT TIMESERIES TYPE T")) {
              while (rs.hasNext())
                rs.next();
            } catch (final Exception e) {
              if (Hunt.stop)
                return;
              System.out.println("COMPACT_ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
            }
            Thread.sleep(200);
          }
        } catch (final InterruptedException e) {
        }
      }, "hunt-ts-compactor");
      compactor.setDaemon(true);
      compactor.start();
      Workloads.runThreads(Hunt.threads, (tid, t, ack) -> {
        final RID[] cn = new RID[1];
        tx(db, () -> cn[0] = db.newDocument("Cn").set("t", t).set("n", 0L).save().getIdentity());
        ack.line("S", true);
        for (long s = 0; Hunt.go(s); s++) {
          ack.intent(s);
          final long fs = s;
          tx(db, () -> {
            for (int j = 0; j < ROWS; j++)
              db.command("sql", "INSERT INTO T SET ts = ?, host = ?, v = ?, n = ?", new Date(tsOf(t, fs, j)), "h" + t, vOf(t, fs, j), 1L);
            final MutableDocument c = db.lookupByRID(cn[0], true).asDocument().modify();
            c.set("n", c.getLong("n") + 1).save();
          });
          ack.acked(s);
        }
      });
    }

    static long tsMillis(final Object o) {
      if (o instanceof Date)
        return ((Date) o).getTime();
      if (o instanceof Long)
        return (Long) o;
      if (o instanceof java.time.LocalDateTime)
        return ((java.time.LocalDateTime) o).toInstant(java.time.ZoneOffset.UTC).toEpochMilli();
      if (o instanceof java.time.Instant)
        return ((java.time.Instant) o).toEpochMilli();
      if (o instanceof Number)
        return ((Number) o).longValue();
      throw new IllegalStateException("ts of type " + (o == null ? null : o.getClass()));
    }

    static void verify(final Database db, final Map<Integer, Hunt.TA> acks) {
      final Map<Integer, Document> Cn = new HashMap<>();
      for (final com.arcadedb.database.Record r : scan(db, "Cn"))
        Cn.put(((Document) r).getInteger("t"), (Document) r);
      // all rows, by (host, ts)
      final Map<String, double[]> rows = new HashMap<>(); // host:ts -> [v, n]
      long dup = 0;
      try (ResultSet rs = db.query("sql", "SELECT FROM T")) {
        while (rs.hasNext()) {
          final Result r = rs.next();
          final String key = r.getProperty("host") + ":" + tsMillis(r.getProperty("ts"));
          final double[] prev = rows.put(key, new double[] { ((Number) r.getProperty("v")).doubleValue(), ((Number) r.getProperty("n")).doubleValue() });
          if (prev != null)
            dup++;
        }
      }
      if (dup > 0)
        Hunt.viol(dup + " time series rows share a (host, ts) with another row (a sample was applied twice)");
      long total = 0, acked = 0;
      final Set<String> expectedKeys = new HashSet<>();
      double expSumV = 0;
      long expRows = 0;
      for (final Hunt.TA ta : acks.values()) {
        final int t = ta.t;
        final Document cn = Cn.get(t);
        if (cn == null) {
          if (ta.setupAcked || ta.maxAck >= 0)
            Hunt.viol("thread " + t + ": counter missing");
          continue;
        }
        final long n = cn.getLong("n"), p = n - 1;
        if (p < ta.maxAck)
          Hunt.viol("thread " + t + ": acknowledged commit " + ta.maxAck + " lost, counter says " + n + " (intent " + ta.maxIntent + ")");
        if (p > ta.maxIntent)
          Hunt.viol("thread " + t + ": commit " + p + " survived but was never started");
        acked += ta.maxAck + 1;
        total += n;
        for (long s = 0; s <= p; s++)
          for (int j = 0; j < ROWS; j++) {
            final String key = "h" + t + ":" + tsOf(t, s, j);
            expectedKeys.add(key);
            final double[] row = rows.get(key);
            if (row == null) {
              Hunt.viol("time series row host=h" + t + " commit " + s + " sample " + j + " missing although the commit survived (counter " + n + ")");
              continue;
            }
            if (row[0] != vOf(t, s, j) || row[1] != 1)
              Hunt.viol("time series row " + key + " has v=" + row[0] + " n=" + row[1] + ", expected v=" + vOf(t, s, j) + " n=1");
            expSumV += vOf(t, s, j);
            expRows++;
          }
      }
      // an INSERT INTO a time series type commits on its own, whatever transaction is open (#7410, #7657): the rows of the one
      // transaction that was in flight at the kill may be there as a prefix, ahead of the document update that never committed
      for (final Hunt.TA ta : acks.values()) {
        final Document cn = Cn.get(ta.t);
        final long p = cn == null ? -1 : cn.getLong("n") - 1;
        for (long s = p + 1; s <= ta.maxIntent; s++) {
          boolean gap = false;
          for (int j = 0; j < ROWS; j++) {
            final String key = "h" + ta.t + ":" + tsOf(ta.t, s, j);
            if (rows.containsKey(key)) {
              if (gap)
                Hunt.viol("time series row " + key + " of the unfinished commit " + s + " is present after a missing earlier sample (self-committing appends are in order)");
              expectedKeys.add(key);
              Hunt.inflightRows.incrementAndGet();
            } else
              gap = true;
          }
        }
      }
      for (final String k : rows.keySet())
        if (!expectedKeys.contains(k))
          Hunt.viol("time series row " + k + " exists but no surviving commit wrote it (a partly applied commit or a foreign sample)");
      // aggregate queries against the rows
      final long cnt = Hunt.sqlLong(db, "SELECT count(*) AS c FROM T");
      if (cnt != rows.size())
        Hunt.viol("SELECT count(*) FROM T = " + cnt + ", SELECT FROM T returns " + rows.size() + " rows");
      try (ResultSet rs = db.query("sql", "SELECT sum(v) AS s, count(*) AS c, min(ts) AS lo, max(ts) AS hi FROM T")) {
        final Result r = rs.next();
        double sv = 0;
        long lo = Long.MAX_VALUE, hi = Long.MIN_VALUE;
        for (final Map.Entry<String, double[]> e : rows.entrySet()) {
          sv += e.getValue()[0];
          final long ts = Long.parseLong(e.getKey().substring(e.getKey().indexOf(':') + 1));
          lo = Math.min(lo, ts);
          hi = Math.max(hi, ts);
        }
        final double s = ((Number) r.getProperty("s")).doubleValue();
        if (!rows.isEmpty() && Math.abs(s - sv) > 1e-6 * Math.max(1, Math.abs(sv)))
          Hunt.viol("SELECT sum(v) FROM T = " + s + ", the rows add up to " + sv);
        if (!rows.isEmpty()) {
          final long qlo = tsMillis(r.getProperty("lo")), qhi = tsMillis(r.getProperty("hi"));
          if (qlo != lo || qhi != hi)
            Hunt.viol("SELECT min(ts), max(ts) FROM T = " + qlo + ", " + qhi + ", the rows span " + lo + ", " + hi);
        }
      }
      for (final Hunt.TA ta : acks.values()) {
        final int t = ta.t;
        long c = 0;
        double sv = 0;
        for (final Map.Entry<String, double[]> e : rows.entrySet())
          if (e.getKey().startsWith("h" + t + ":")) {
            c++;
            sv += e.getValue()[0];
          }
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS c, sum(v) AS s FROM T WHERE host = ?", "h" + t)) {
          final Result r = rs.next();
          final long qc = ((Number) r.getProperty("c")).longValue();
          final double qs = r.getProperty("s") == null ? 0 : ((Number) r.getProperty("s")).doubleValue();
          if (qc != c || Math.abs(qs - sv) > 1e-6 * Math.max(1, Math.abs(sv)))
            Hunt.viol("SELECT count(*), sum(v) FROM T WHERE host = 'h" + t + "' = " + qc + ", " + qs + "; the rows give " + c + ", " + sv);
        }
        // a time range (tests the sealed/compacted blocks and the mutable bucket)
        final long a = tsOf(t, 3, 0), b = tsOf(t, 40, 3);
        long cr = 0;
        for (final Map.Entry<String, double[]> e : rows.entrySet())
          if (e.getKey().startsWith("h" + t + ":")) {
            final long ts = Long.parseLong(e.getKey().substring(e.getKey().indexOf(':') + 1));
            if (ts >= a && ts <= b)
              cr++;
          }
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE host = ? AND ts >= ? AND ts <= ?", "h" + t, new Date(a), new Date(b))) {
          final long qc = ((Number) rs.next().getProperty("c")).longValue();
          if (qc != cr)
            Hunt.viol("SELECT count(*) FROM T WHERE host = 'h" + t + "' AND ts in [" + a + ", " + b + "] = " + qc + ", the rows give " + cr);
        }
      }
      System.out.println("W4 summary: commits=" + total + " acknowledged=" + acked + " rows=" + rows.size() + " inflightRows=" + Hunt.inflightRows.get());
    }
  }

  // ======================================================================== W5: schema changes in flight
  static class W5 {
    static void schema(final Database db) {
      db.command("sql", "CREATE DOCUMENT TYPE D");
      db.command("sql", "CREATE PROPERTY D.t INTEGER");
      db.command("sql", "CREATE PROPERTY D.s LONG");
      db.command("sql", "CREATE INDEX ON D (t, s) UNIQUE");
    }

    static final int STEPS = 8;
    static final int ROWS = Integer.getInteger("hunt.ddlRows", 200);

    static String typeName(final int e, final int g) {
      return "Tn_" + e + "_" + g;
    }

    static void write(final Database db) throws Exception {
      final Thread ddl = new Thread(() -> {
        try (Hunt.Ack ack = new Hunt.Ack("e" + Hunt.epoch + "-ddl.log")) {
          for (int op = 0; !Hunt.stop; op++) {
            final int g = op / STEPS, step = op % STEPS;
            final String tn = typeName(Hunt.epoch, g);
            ack.line("I " + op, false);
            switch (step) {
            case 0 -> db.command("sql", "CREATE DOCUMENT TYPE " + tn).close();
            case 1 -> db.command("sql", "CREATE PROPERTY " + tn + ".p INTEGER").close();
            case 2 -> tx(db, () -> {
              for (int i = 0; i < ROWS; i++)
                db.newDocument(tn).set("p", i).save();
            });
            case 3 -> db.command("sql", "CREATE INDEX ON " + tn + " (p) NOTUNIQUE").close();
            case 4 -> {
              for (final TypeIndex ti : db.getSchema().getType(tn).getAllIndexes(false))
                db.getSchema().dropIndex(ti.getName());
            }
            case 5 -> db.command("sql", "ALTER PROPERTY " + tn + ".p NAME pp").close();
            case 6 -> db.command("sql", "CREATE INDEX ON " + tn + " (pp) UNIQUE").close();
            case 7 -> db.command("sql", "DROP TYPE " + tn + " UNSAFE").close();
            default -> {
            }
            }
            ack.line("A " + op + " " + System.nanoTime(), true);
          }
        } catch (final Throwable e) {
          if (Hunt.stop || Hunt.shuttingDown())
            return;
          System.out.println("WRITER_ERROR ddl " + e.getClass().getName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
          e.printStackTrace(System.out);
          System.out.flush();
          Runtime.getRuntime().halt(14);
        }
      }, "hunt-ddl");
      ddl.start();
      Workloads.runThreads(Math.max(1, Hunt.threads / 2), (tid, t, ack) -> {
        for (long s = 0; Hunt.go(s); s++) {
          ack.intent(s);
          final long fs = s;
          tx(db, () -> db.newDocument("D").set("t", t).set("s", fs).save());
          ack.acked(s);
        }
      });
    }

    /** What the schema of one group looks like after k of its 8 steps: [typeExists, propertyName or "", rows, index description]. */
    static String model(final int k) {
      final boolean exists = k >= 1 && k <= 7;
      final String prop = k < 2 ? "" : k < 6 ? "p" : "pp";
      final int rows = k >= 3 && exists ? ROWS : 0;
      String idx = "";
      if (k == 4)
        idx = "NOTUNIQUE(p)";
      if (k == 7)
        idx = "UNIQUE(pp)";
      return exists ? "type prop=" + prop + " rows=" + rows + " idx=" + idx : "absent";
    }

    static String observe(final Database db, final String tn) {
      if (!db.getSchema().existsType(tn))
        return "absent";
      final DocumentType dt = db.getSchema().getType(tn);
      final List<String> props = new ArrayList<>(dt.getPropertyNames());
      Collections.sort(props);
      final StringBuilder idx = new StringBuilder();
      final List<String> is = new ArrayList<>();
      for (final TypeIndex ti : dt.getAllIndexes(false))
        is.add((ti.isUnique() ? "UNIQUE" : "NOTUNIQUE") + "(" + String.join(",", ti.getPropertyNames()) + ")");
      Collections.sort(is);
      final long rows = db.countType(tn, false);
      return "type prop=" + String.join(",", props) + " rows=" + rows + " idx=" + String.join(";", is);
    }

    static void verify(final Database db, final Map<Integer, Hunt.TA> acks) throws Exception {
      // the D records: prefix and acknowledgement
      final Map<String, Document> D = new HashMap<>();
      for (final com.arcadedb.database.Record r : scan(db, "D"))
        D.put(((Document) r).getInteger("t") + ":" + ((Document) r).getLong("s"), (Document) r);
      long dtotal = 0;
      for (final Hunt.TA ta : acks.values()) {
        long p = -1;
        while (D.containsKey(ta.t + ":" + (p + 1)))
          p++;
        for (final String k : D.keySet())
          if (k.startsWith(ta.t + ":") && Long.parseLong(k.substring(k.indexOf(':') + 1)) > p)
            Hunt.viol("D record " + k + " present after a gap");
        if (p < ta.maxAck)
          Hunt.viol("thread " + ta.t + ": acknowledged D commit " + ta.maxAck + " lost, last present " + p);
        if (p > ta.maxIntent)
          Hunt.viol("thread " + ta.t + ": D commit " + p + " present but never started");
        dtotal += p + 1;
      }
      Hunt.checkIndexes(db, "D");
      // schema model
      final java.io.File[] fs = Hunt.ackDir.listFiles((d, n) -> n.matches("e\\d+-ddl\\.log"));
      int groups = 0;
      long ackedOps = 0;
      final Set<String> known = new HashSet<>();
      if (fs != null)
        for (final java.io.File f : fs) {
          final int e = Integer.parseInt(f.getName().substring(1, f.getName().indexOf('-')));
          long a = -1, i = -1;
          for (final String line : java.nio.file.Files.readAllLines(f.toPath())) {
            final String[] w = line.split(" ");
            if (w.length < 2)
              continue;
            if (w[0].equals("A"))
              a = Math.max(a, Long.parseLong(w[1]));
            if (w[0].equals("I"))
              i = Math.max(i, Long.parseLong(w[1]));
          }
          ackedOps += a + 1;
          final int maxGroup = (int) (Math.max(i, a) / STEPS);
          for (int g = 0; g <= maxGroup; g++) {
            final String tn = typeName(e, g);
            known.add(tn);
            final int doneMin = (int) Math.max(0, Math.min(STEPS, a + 1 - (long) g * STEPS));
            final int doneMax = (int) Math.max(0, Math.min(STEPS, i + 1 - (long) g * STEPS));
            final String obs = observe(db, tn);
            boolean okk = false;
            final StringBuilder allowed = new StringBuilder();
            for (int k = doneMin; k <= doneMax; k++) {
              final String m = model(k);
              allowed.append(" [").append(m).append("]");
              if (m.equals(obs))
                okk = true;
            }
            if (!okk)
              Hunt.viol("schema group " + tn + " is [" + obs + "] but after " + doneMin + " acknowledged and up to " + doneMax + " started steps it must be one of" + allowed);
            groups++;
            if (db.getSchema().existsType(tn))
              Hunt.checkIndexes(db, tn);
          }
        }
      for (final DocumentType dt : db.getSchema().getTypes())
        if (dt.getName().startsWith("Tn_") && !known.contains(dt.getName()))
          Hunt.viol("type " + dt.getName() + " exists but no writer started creating it");
      System.out.println("W5 summary: D commits=" + dtotal + " ddl groups=" + groups + " acknowledged ops=" + ackedOps);
    }
  }

  // ======================================================================== W6: async executor and bulk SQL
  static class W6 {
    static void schema(final Database db) {
      db.command("sql", "CREATE DOCUMENT TYPE As BUCKETS 4");
      db.command("sql", "CREATE PROPERTY As.t INTEGER");
      db.command("sql", "CREATE PROPERTY As.s LONG");
      db.command("sql", "CREATE PROPERTY As.c LONG");
      db.command("sql", "CREATE INDEX ON As (t, s) UNIQUE");
      db.command("sql", "CREATE INDEX ON As (c) NOTUNIQUE");
      db.command("sql", "CREATE DOCUMENT TYPE Bk");
      db.command("sql", "CREATE PROPERTY Bk.t INTEGER");
      db.command("sql", "CREATE PROPERTY Bk.s LONG");
      db.command("sql", "CREATE PROPERTY Bk.j INTEGER");
      db.command("sql", "CREATE INDEX ON Bk (t, s, j) UNIQUE");
    }

    static final int GROUP = 10;

    static void write(final Database db) throws Exception {
      final DatabaseAsyncExecutor async = db.async();
      async.setCommitEvery(Integer.getInteger("hunt.commitEvery", 40));
      async.setParallelLevel(4);
      final AtomicBoolean useWal = new AtomicBoolean(!Boolean.getBoolean("hunt.noWal"));
      if (!useWal.get()) {
        async.setTransactionUseWAL(false);
        System.out.println("ASYNC WAL OFF");
      }
      Workloads.runThreads(Hunt.threads, (tid, t, ack) -> {
        // even tids use async createRecord with an onOk callback as the acknowledgement, odd tids use multi-statement SQL scripts
        if (tid % 2 == 0) {
          // the durable signal of the async executor is waitCompletion(): every task submitted before it has been committed
          final int G = 50;
          for (long s0 = 0; !Hunt.stop; s0 += G) {
            for (long s = s0; s < s0 + G; s++) {
              ack.intent(s);
              final MutableDocument d = db.newDocument("As").set("t", t).set("s", s).set("c", s % 13);
              async.createRecord(d, (NewRecordCallback) null, (ErrorCallback) (exc) -> {
                if (!Hunt.stop)
                  System.out.println("ASYNC_ERROR " + exc);
              });
            }
            async.waitCompletion();
            for (long s = s0; s < s0 + G; s++)
              ack.acked(s);
          }
        } else {
          for (long s = 0; Hunt.go(s); s++) {
            ack.intent(s);
            final StringBuilder sb = new StringBuilder("BEGIN;\n");
            for (int j = 0; j < GROUP; j++)
              sb.append("INSERT INTO Bk SET t = ").append(t).append(", s = ").append(s).append(", j = ").append(j).append(";\n");
            sb.append("COMMIT;");
            while (true) {
              try {
                db.command("sqlscript", sb.toString()).close();
                break;
              } catch (final NeedRetryException e) {
                if (Hunt.stop)
                  throw e;
              }
            }
            ack.acked(s);
          }
        }
      });
    }

    static void verify(final Database db, final Map<Integer, Hunt.TA> acks) {
      final Map<String, Document> As = new HashMap<>();
      for (final com.arcadedb.database.Record r : scan(db, "As")) {
        final Document d = (Document) r;
        if (As.put(d.getInteger("t") + ":" + d.getLong("s"), d) != null)
          Hunt.viol("duplicate As " + d.getInteger("t") + ":" + d.getLong("s"));
      }
      final Map<String, Integer> bk = new HashMap<>();
      for (final com.arcadedb.database.Record r : scan(db, "Bk")) {
        final Document d = (Document) r;
        bk.merge(d.getInteger("t") + ":" + d.getLong("s"), 1, Integer::sum);
      }
      long asAcked = 0, bkAcked = 0, asPresent = 0, bkGroups = 0;
      for (final Hunt.TA ta : acks.values()) {
        final int t = ta.t;
        final boolean async = (t % 100) % 2 == 0;
        if (async) {
          for (long s = 0; s <= ta.maxAck; s++)
            if (ta.ackNanos.containsKey(s) && !As.containsKey(t + ":" + s))
              Hunt.viol("async record " + t + ":" + s + " was acknowledged by onOk and is missing");
          asAcked += ta.ackNanos.size();
          for (final String k : As.keySet())
            if (k.startsWith(t + ":")) {
              asPresent++;
              final long s = Long.parseLong(k.substring(k.indexOf(':') + 1));
              if (s > ta.maxIntent)
                Hunt.viol("async record " + k + " exists but the writer never submitted it (last submitted " + ta.maxIntent + ")");
              if (As.get(k).getLong("c") != s % 13)
                Hunt.viol("async record " + k + " has c=" + As.get(k).get("c"));
            }
        } else {
          for (final Map.Entry<String, Integer> e : bk.entrySet())
            if (e.getKey().startsWith(t + ":")) {
              final long s = Long.parseLong(e.getKey().substring(e.getKey().indexOf(':') + 1));
              bkGroups++;
              if (e.getValue() != GROUP)
                Hunt.viol("script group " + e.getKey() + " has " + e.getValue() + " of " + GROUP + " rows (a transaction applied partly)");
              if (s > ta.maxIntent)
                Hunt.viol("script group " + e.getKey() + " exists but was never started");
            }
          for (long s = 0; s <= ta.maxAck; s++)
            if (ta.ackNanos.containsKey(s) && bk.getOrDefault(t + ":" + s, 0) != GROUP)
              Hunt.viol("script group " + t + ":" + s + " was acknowledged and has " + bk.getOrDefault(t + ":" + s, 0) + " of " + GROUP + " rows");
          bkAcked += ta.ackNanos.size();
        }
      }
      Hunt.checkIndexes(db, "As");
      Hunt.checkIndexes(db, "Bk");
      System.out.println("W6 summary: async acked=" + asAcked + " present=" + asPresent + " script groups=" + bkGroups + " acked=" + bkAcked);
    }
  }

  // ======================================================================== W7: large records
  static class W7 {
    static final int RECS = 4;

    static void schema(final Database db) {
      db.command("sql", "CREATE DOCUMENT TYPE Big");
      db.command("sql", "CREATE PROPERTY Big.t INTEGER");
      db.command("sql", "CREATE PROPERTY Big.id INTEGER");
      db.command("sql", "CREATE PROPERTY Big.ver LONG");
      db.command("sql", "CREATE PROPERTY Big.crc LONG");
      db.command("sql", "CREATE PROPERTY Big.len INTEGER");
      db.command("sql", "CREATE INDEX ON Big (t, id) UNIQUE");
    }

    static int lenOf(final long t, final int id, final long ver) {
      final int lo = 100 * 1024, hi = 3 * 1024 * 1024;
      return lo + (int) Math.floorMod(Hunt.h(t, id, ver, 5), (long) (hi - lo));
    }

    static byte[] data(final long t, final int id, final long ver) {
      final int n = lenOf(t, id, ver);
      final byte[] b = new byte[n];
      long x = Hunt.h(t, id, ver, 6);
      for (int i = 0; i + 8 <= n; i += 8) {
        x = Hunt.mix(x + i);
        for (int k = 0; k < 8; k++)
          b[i + k] = (byte) (x >>> (8 * k));
      }
      for (int k = 0; k < 8; k++) {
        b[k] = (byte) (ver >>> (8 * k));
        b[n - 1 - k] = (byte) (ver >>> (8 * k));
      }
      return b;
    }

    static long crc(final byte[] b) {
      final CRC32 c = new CRC32();
      c.update(b);
      return c.getValue();
    }

    static void write(final Database db) throws Exception {
      Workloads.runThreads(Math.min(Hunt.threads, 3), (tid, t, ack) -> {
        final RID[] rids = new RID[RECS];
        tx(db, () -> {
          for (int id = 0; id < RECS; id++) {
            final byte[] b = data(t, id, 0);
            rids[id] = db.newDocument("Big").set("t", t).set("id", id).set("ver", 0L).set("crc", crc(b)).set("len", b.length).set("data", b).save().getIdentity();
          }
        });
        ack.line("S", true);
        // unit s: record id = s % RECS gets version s / RECS + 1
        for (long s = 0; Hunt.go(s); s++) {
          ack.intent(s);
          final int id = (int) (s % RECS);
          final long ver = s / RECS + 1;
          final byte[] b = data(t, id, ver);
          final long fcrc = crc(b);
          tx(db, () -> db.lookupByRID(rids[id], true).asDocument().modify().set("ver", ver).set("crc", fcrc).set("len", b.length).set("data", b).save());
          ack.acked(s);
        }
      });
    }

    static void verify(final Database db, final Map<Integer, Hunt.TA> acks) {
      final Map<String, Document> M = new HashMap<>();
      for (final com.arcadedb.database.Record r : scan(db, "Big")) {
        final Document d = (Document) r;
        M.put(d.getInteger("t") + ":" + d.getInteger("id"), d);
      }
      long vsum = 0;
      for (final Hunt.TA ta : acks.values()) {
        final int t = ta.t;
        for (int id = 0; id < RECS; id++) {
          final Document d = M.get(t + ":" + id);
          if (d == null) {
            if (ta.setupAcked)
              Hunt.viol("record " + t + ":" + id + " missing after its creation was acknowledged");
            continue;
          }
          final long ver = d.getLong("ver");
          // versions this record can legitimately hold: acknowledged unit s covers id = s % RECS, version s / RECS + 1
          long minVer = 0, maxVer = 0;
          for (long s = ta.maxAck; s >= 0; s--)
            if (s % RECS == id) {
              minVer = s / RECS + 1;
              break;
            }
          for (long s = ta.maxIntent; s >= 0; s--)
            if (s % RECS == id) {
              maxVer = s / RECS + 1;
              break;
            }
          if (ver < minVer)
            Hunt.viol("record " + t + ":" + id + " is at version " + ver + " but version " + minVer + " was acknowledged");
          if (ver > maxVer)
            Hunt.viol("record " + t + ":" + id + " is at version " + ver + " but the writer started at most version " + maxVer);
          vsum += ver;
          final byte[] got = d.getBinary("data");
          final byte[] exp = data(t, id, ver);
          if (got == null)
            Hunt.viol("record " + t + ":" + id + " v" + ver + " has no data");
          else if (got.length != exp.length || !Arrays.equals(got, exp)) {
            int first = -1;
            for (int i = 0; i < Math.min(got.length, exp.length); i++)
              if (got[i] != exp[i]) {
                first = i;
                break;
              }
            Hunt.viol("record " + t + ":" + id + " v" + ver + " has damaged data: length " + got.length + " expected " + exp.length + ", first differing byte " + first + " (page " + (first / 65536) + ")");
          }
          if (got != null && (d.getLong("crc") != crc(got) || d.getInteger("len") != got.length))
            Hunt.viol("record " + t + ":" + id + " v" + ver + " crc/len properties disagree with its data");
        }
      }
      Hunt.checkIndexes(db, "Big");
      System.out.println("W7 summary: records=" + M.size() + " version sum=" + vsum);
    }
  }

  // ======================================================================== W8: schemaless documents, a new property name in every transaction
  static class W8 {
    static void schema(final Database db) {
      db.command("sql", "CREATE DOCUMENT TYPE Dc");
      db.command("sql", "CREATE DOCUMENT TYPE Cn");
      db.command("sql", "CREATE PROPERTY Cn.t INTEGER");
      db.command("sql", "CREATE PROPERTY Cn.n LONG");
      db.command("sql", "CREATE INDEX ON Cn (t) UNIQUE");
    }

    static void write(final Database db) throws Exception {
      Workloads.runThreads(Hunt.threads, (tid, t, ack) -> {
        final RID[] cn = new RID[1];
        tx(db, () -> cn[0] = db.newDocument("Cn").set("t", t).set("n", 0L).save().getIdentity());
        ack.line("S", true);
        for (long s = 0; Hunt.go(s); s++) {
          ack.intent(s);
          final long fs = s;
          tx(db, () -> {
            db.newDocument("Dc").set("t", t).set("s", fs).set("n_" + t + "_" + fs, fs * 3).set("tag_" + t + "_" + (fs % 7), "v" + fs).set(Hunt.tagName(t, fs), (double) fs).save();
            final MutableDocument c = db.lookupByRID(cn[0], true).asDocument().modify();
            c.set("n", c.getLong("n") + 1).save();
          });
          ack.acked(s);
        }
      });
    }

    static void verify(final Database db, final Map<Integer, Hunt.TA> acks) {
      final Map<String, Document> D = new HashMap<>();
      final Map<Integer, Document> Cn = new HashMap<>();
      for (final com.arcadedb.database.Record r : scan(db, "Dc"))
        D.put(((Document) r).getInteger("t") + ":" + ((Document) r).getLong("s"), (Document) r);
      for (final com.arcadedb.database.Record r : scan(db, "Cn"))
        Cn.put(((Document) r).getInteger("t"), (Document) r);
      long total = 0;
      final Set<String> exp = new HashSet<>();
      for (final Hunt.TA ta : acks.values()) {
        final Document cn = Cn.get(ta.t);
        if (cn == null) {
          if (ta.setupAcked || ta.maxAck >= 0)
            Hunt.viol("thread " + ta.t + ": counter missing");
          continue;
        }
        final long p = cn.getLong("n") - 1;
        if (p < ta.maxAck)
          Hunt.viol("thread " + ta.t + ": acknowledged commit " + ta.maxAck + " lost, counter " + (p + 1));
        if (p > ta.maxIntent)
          Hunt.viol("thread " + ta.t + ": commit " + p + " survived but was never started");
        total += p + 1;
        for (long s = 0; s <= p; s++) {
          final Document d = D.get(ta.t + ":" + s);
          if (d == null) {
            Hunt.viol("Dc " + ta.t + ":" + s + " missing");
            continue;
          }
          exp.add(ta.t + ":" + s);
          final Set<String> names = new TreeSet<>(d.getPropertyNames());
          final Set<String> want = new TreeSet<>(Arrays.asList("t", "s", "n_" + ta.t + "_" + s, "tag_" + ta.t + "_" + (s % 7), Hunt.tagName(ta.t, s)));
          if (!names.equals(want))
            Hunt.viol("Dc " + ta.t + ":" + s + " has properties " + names + ", expected " + want);
          else if (d.getLong("n_" + ta.t + "_" + s) != s * 3 || !("v" + s).equals(d.getString("tag_" + ta.t + "_" + (s % 7))) || d.getDouble(Hunt.tagName(ta.t, s)) != (double) s)
            Hunt.viol("Dc " + ta.t + ":" + s + " has wrong values " + d.toJSON());
        }
      }
      for (final String k : D.keySet())
        if (!exp.contains(k))
          Hunt.viol("Dc " + k + " exists but no surviving commit wrote it");
      System.out.println("W8 summary: commits=" + total + " Dc=" + D.size() + " dictionary entries=" + ((com.arcadedb.database.DatabaseInternal) db).getSchema().getDictionary().getDictionaryMap().size());
    }
  }

  // ======================================================================== W9: churn (inserts, size-changing updates, deletes, 3 per transaction)
  static class W9 {
    static final int K = 200, OPS = 3;
    static final boolean EXT = Boolean.getBoolean("hunt.external");

    static void schema(final Database db) {
      db.command("sql", "CREATE DOCUMENT TYPE Ch");
      db.command("sql", "CREATE PROPERTY Ch.t INTEGER");
      db.command("sql", "CREATE PROPERTY Ch.id INTEGER");
      db.command("sql", "CREATE PROPERTY Ch.ver LONG");
      if (EXT) {
        db.command("sql", "CREATE PROPERTY Ch.payload STRING (EXTERNAL true, COMPRESSION 'auto')");
        db.command("sql", "CREATE PROPERTY Ch.payload2 STRING (EXTERNAL true, COMPRESSION 'none')");
      } else
        db.command("sql", "CREATE PROPERTY Ch.payload STRING");
      db.command("sql", "CREATE INDEX ON Ch (t, id) UNIQUE");
      db.command("sql", "CREATE INDEX ON Ch (ver) NOTUNIQUE");
      db.command("sql", "CREATE DOCUMENT TYPE Cn");
      db.command("sql", "CREATE PROPERTY Cn.t INTEGER");
      db.command("sql", "CREATE PROPERTY Cn.n LONG");
      db.command("sql", "CREATE INDEX ON Cn (t) UNIQUE");
    }

    static int lenOf(final long t, final long ver) {
      final long r = Hunt.h(t, ver, 2, 8);
      final int big = (int) Math.floorMod(r >>> 20, 40L);
      return big == 0 ? 20_000 + (int) Math.floorMod(r, 150_000L) : 1 + (int) Math.floorMod(r, 3000L);
    }

    static String payload(final long t, final long ver) {
      final int n = lenOf(t, ver);
      final StringBuilder sb = new StringBuilder(n);
      long x = Hunt.h(t, ver, 3, 8);
      for (int i = 0; i < n; i++) {
        if ((i & 7) == 0)
          x = Hunt.mix(x + i);
        sb.append((char) ('a' + (int) ((x >>> ((i & 7) * 5)) & 15)));
      }
      return sb.toString();
    }

    /** Deterministic decision for operation j of commit s given whether the id is currently present: 0 insert, 1 update, 2 delete. */
    static int op(final long t, final long s, final int j, final boolean present) {
      if (!present)
        return 0;
      return Hunt.h(t, s, j, 9) % 3 == 0 ? 2 : 1;
    }

    static int idOf(final long t, final long s, final int j) {
      return (int) Math.floorMod(Hunt.h(t, s, j, 10), (long) K);
    }

    static void write(final Database db) throws Exception {
      Workloads.runThreads(Hunt.threads, (tid, t, ack) -> {
        final RID[] cn = new RID[1];
        tx(db, () -> cn[0] = db.newDocument("Cn").set("t", t).set("n", 0L).save().getIdentity());
        ack.line("S", true);
        final Map<Integer, RID> rid = new HashMap<>(); // committed state of this thread's records
        for (long s = 0; Hunt.go(s); s++) {
          ack.intent(s);
          final long fs = s;
          final Map<Integer, RID> next = new HashMap<>(rid);
          tx(db, () -> {
            next.clear();
            next.putAll(rid);
            final Set<Integer> touched = new HashSet<>();
            for (int j = 0; j < OPS; j++) {
              final int id = idOf(t, fs, j);
              if (!touched.add(id))
                continue; // an id is touched once per commit, the model skips repeats the same way
              final int o = op(t, fs, j, next.containsKey(id));
              if (o == 0) {
                {
                  final MutableDocument nd = db.newDocument("Ch").set("t", t).set("id", id).set("ver", fs).set("payload", payload(t, fs));
                  if (EXT)
                    nd.set("payload2", payload(t, fs));
                  next.put(id, nd.save().getIdentity());
                }
              } else if (o == 1) {
                {
                  final MutableDocument ud = db.lookupByRID(next.get(id), true).asDocument().modify().set("ver", fs).set("payload", payload(t, fs));
                  if (EXT)
                    ud.set("payload2", payload(t, fs));
                  ud.save();
                }
              } else {
                db.lookupByRID(next.get(id), true).delete();
                next.remove(id);
              }
            }
            final MutableDocument c = db.lookupByRID(cn[0], true).asDocument().modify();
            c.set("n", c.getLong("n") + 1).save();
          });
          rid.clear();
          rid.putAll(next);
          ack.acked(s);
        }
      });
    }

    static void verify(final Database db, final Map<Integer, Hunt.TA> acks) {
      final Map<String, Document> D = new HashMap<>();
      final Map<Integer, Document> Cn = new HashMap<>();
      for (final com.arcadedb.database.Record r : scan(db, "Ch")) {
        final Document d = (Document) r;
        if (D.put(d.getInteger("t") + ":" + d.getInteger("id"), d) != null)
          Hunt.viol("duplicate Ch " + d.getInteger("t") + ":" + d.getInteger("id"));
      }
      for (final com.arcadedb.database.Record r : scan(db, "Cn"))
        Cn.put(((Document) r).getInteger("t"), (Document) r);
      long total = 0, recs = 0;
      final Set<String> exp = new HashSet<>();
      for (final Hunt.TA ta : acks.values()) {
        final int t = ta.t;
        final Document cn = Cn.get(t);
        if (cn == null) {
          if (ta.setupAcked || ta.maxAck >= 0)
            Hunt.viol("thread " + t + ": counter missing");
          continue;
        }
        final long p = cn.getLong("n") - 1;
        if (p < ta.maxAck)
          Hunt.viol("thread " + t + ": acknowledged commit " + ta.maxAck + " lost, counter " + (p + 1) + " (intent " + ta.maxIntent + ")");
        if (p > ta.maxIntent)
          Hunt.viol("thread " + t + ": commit " + p + " survived but was never started");
        total += p + 1;
        // replay the deterministic model
        final Map<Integer, Long> ver = new HashMap<>();
        for (long s = 0; s <= p; s++) {
          final Set<Integer> touched = new HashSet<>();
          for (int j = 0; j < OPS; j++) {
            final int id = idOf(t, s, j);
            if (!touched.add(id))
              continue;
            final int o = op(t, s, j, ver.containsKey(id));
            if (o == 2)
              ver.remove(id);
            else
              ver.put(id, s);
          }
        }
        for (int id = 0; id < K; id++) {
          final Document d = D.get(t + ":" + id);
          final Long v = ver.get(id);
          if (v == null) {
            if (d != null)
              Hunt.viol("Ch " + t + ":" + id + " should not exist after " + (p + 1) + " commits but does (ver " + d.get("ver") + ")");
            continue;
          }
          if (d == null) {
            Hunt.viol("Ch " + t + ":" + id + " is missing, it should be at version " + v);
            continue;
          }
          exp.add(t + ":" + id);
          recs++;
          final String want = payload(t, v);
          if (d.getLong("ver").longValue() != v.longValue())
            Hunt.viol("Ch " + t + ":" + id + " is at version " + d.get("ver") + ", expected " + v);
          else if (EXT && !want.equals(d.getString("payload2")))
            Hunt.viol("Ch " + t + ":" + id + " v" + v + " has a damaged payload2 (external, no compression)");
          if (d.getLong("ver").longValue() == v.longValue() && !want.equals(d.getString("payload"))) {
            final String got = d.getString("payload");
            int first = -1;
            if (got != null)
              for (int i = 0; i < Math.min(got.length(), want.length()); i++)
                if (got.charAt(i) != want.charAt(i)) {
                  first = i;
                  break;
                }
            Hunt.viol("Ch " + t + ":" + id + " v" + v + " has a damaged payload: length " + (got == null ? -1 : got.length()) + " expected " + want.length() + ", first differing char " + first);
          }
        }
      }
      for (final String k : D.keySet())
        if (!exp.contains(k))
          Hunt.viol("Ch " + k + " exists but no surviving commit leaves it");
      Hunt.checkIndexes(db, "Ch");
      System.out.println("W9 summary: commits=" + total + " records=" + recs);
    }
  }

  // ======================================================================== W10: big transactions (all or nothing, thousands of records each)
  static class W10 {
    static final int N = Integer.getInteger("hunt.bigTx", 3000);

    static void schema(final Database db) {
      db.command("sql", "CREATE DOCUMENT TYPE Bg");
      db.command("sql", "CREATE PROPERTY Bg.t INTEGER");
      db.command("sql", "CREATE PROPERTY Bg.s LONG");
      db.command("sql", "CREATE PROPERTY Bg.j INTEGER");
      db.command("sql", "CREATE PROPERTY Bg.v LONG");
      db.command("sql", "CREATE INDEX ON Bg (t, s, j) UNIQUE");
      db.command("sql", "CREATE INDEX ON Bg (v) NOTUNIQUE");
    }

    static void write(final Database db) throws Exception {
      Workloads.runThreads(Math.min(Hunt.threads, 3), (tid, t, ack) -> {
        for (long s = 0; Hunt.go(s); s++) {
          ack.intent(s);
          final long fs = s;
          tx(db, () -> {
            for (int j = 0; j < N; j++)
              db.newDocument("Bg").set("t", t).set("s", fs).set("j", j).set("v", Hunt.h(t, fs, j, 11) % 500).save();
          });
          ack.acked(s);
        }
      });
    }

    static void verify(final Database db, final Map<Integer, Hunt.TA> acks) {
      final Map<String, Integer> cnt = new HashMap<>();
      long sumV = 0;
      final Map<String, long[]> vsum = new HashMap<>();
      for (final com.arcadedb.database.Record r : scan(db, "Bg")) {
        final Document d = (Document) r;
        final String k = d.getInteger("t") + ":" + d.getLong("s");
        cnt.merge(k, 1, Integer::sum);
        final long want = Hunt.h(d.getInteger("t"), d.getLong("s"), d.getInteger("j"), 11) % 500;
        if (d.getLong("v") != want)
          Hunt.viol("Bg " + k + ":" + d.getInteger("j") + " has v=" + d.get("v") + ", expected " + want);
      }
      long total = 0;
      for (final Hunt.TA ta : acks.values()) {
        long present = 0;
        for (long s = 0; s <= ta.maxIntent; s++) {
          final int c = cnt.getOrDefault(ta.t + ":" + s, 0);
          if (c != 0 && c != N)
            Hunt.viol("commit " + ta.t + ":" + s + " of " + N + " records is partly applied: " + c + " records present");
          if (c == N)
            present++;
          if (s <= ta.maxAck && c != N)
            Hunt.viol("acknowledged commit " + ta.t + ":" + s + " has " + c + " of " + N + " records");
        }
        for (final String k : cnt.keySet())
          if (k.startsWith(ta.t + ":") && Long.parseLong(k.substring(k.indexOf(':') + 1)) > ta.maxIntent)
            Hunt.viol("commit " + k + " exists but was never started");
        total += present;
      }
      Hunt.checkIndexes(db, "Bg");
      System.out.println("W10 summary: commits present=" + total + " records=" + total * N);
    }
  }

  // ======================================================================== W11: bulk SQL statements in flight (UPDATE of an indexed key, DELETE, TRUNCATE, REBUILD INDEX)
  static class W11 {
    static final int N = Integer.getInteger("hunt.bulkRows", 15000);

    static void schema(final Database db) {
      db.command("sql", "CREATE DOCUMENT TYPE Bu");
      db.command("sql", "CREATE PROPERTY Bu.r INTEGER");
      db.command("sql", "CREATE PROPERTY Bu.g INTEGER");
      db.command("sql", "CREATE PROPERTY Bu.h STRING");
      db.command("sql", "CREATE INDEX ON Bu (r) UNIQUE");
      db.command("sql", "CREATE INDEX ON Bu (g) NOTUNIQUE");
      db.command("sql", "CREATE INDEX ON Bu (h) NOTUNIQUE_HASH");
    }

    static void write(final Database db) throws Exception {
      Workloads.runThreads(1, (tid, t, ack) -> {
        for (long s = 0; Hunt.go(s); s++) {
          // round s: fill, bump the indexed key of every row, delete a third, truncate, rebuild an index; every statement is one unit
          ack.intent(s);
          final int phase = (int) (s % 5);
          switch (phase) {
          case 0 -> {
            // a fresh fill in a few transactions
            bulk(db, "DELETE FROM Bu BATCH 4000");
            for (int from = 0; from < N; from += 5000) {
              final int f = from;
              tx(db, () -> {
                for (int r = f; r < Math.min(N, f + 5000); r++)
                  db.newDocument("Bu").set("r", r).set("g", r % 50).set("h", "k" + (r % 70)).save();
              });
            }
          }
          case 1 -> bulk(db, "UPDATE Bu SET g = g + 1000 BATCH 3000");
          case 2 -> bulk(db, "DELETE FROM Bu WHERE r % 3 = 0 BATCH 2000");
          case 3 -> db.command("sql", "REBUILD INDEX `Bu[g]`").close();
          default -> db.command("sql", "TRUNCATE TYPE Bu UNSAFE").close();
          }
          ack.acked(s);
        }
      });
    }

    static void bulk(final Database db, final String sql) {
      db.begin();
      try {
        db.command("sql", sql).close();
        if (db.isTransactionActive())
          db.commit();
      } catch (final RuntimeException e) {
        if (db.isTransactionActive())
          db.rollback();
        throw e;
      }
    }

    static void verify(final Database db, final Map<Integer, Hunt.TA> acks) {
      int bad = 0, rows = 0;
      final Set<Integer> seen = new HashSet<>();
      for (final com.arcadedb.database.Record rec : scan(db, "Bu")) {
        final Document d = (Document) rec;
        rows++;
        final int r = d.getInteger("r"), g = d.getInteger("g");
        if (!seen.add(r))
          Hunt.viol("Bu row r=" + r + " appears twice");
        if (!(g == r % 50 || g == r % 50 + 1000) || !("k" + (r % 70)).equals(d.getString("h")))
          if (bad++ < 5)
            Hunt.viol("Bu row r=" + r + " has g=" + g + " h=" + d.get("h") + ", which no statement writes");
      }
      Hunt.checkIndexes(db, "Bu");
      System.out.println("W11 summary: rows=" + rows + " acknowledged rounds=" + acks.values().stream().mapToLong(a -> a.maxAck + 1).sum());
    }
  }
}
