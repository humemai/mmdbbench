// REMOVE WHEN: the fulltext-measure-20261107 study is reported or dropped. WRITTEN 2026-11-07, NOT COMPILED, NOT RUN.
// Group f (Step 0b): the synthetic joint corpus. Each document has a topic (the label), a text field of background words plus 4 topic words, a vector near the topic centroid, and a timestamp that is independent of the topic.
// With probability P_TEXT_BAD the 4 topic words come from another topic; with probability P_VEC_BAD the vector comes from another topic's centroid (the two corruptions are independent), so the right answer is known by construction.
// Family F1: relevant = same topic. Family F2: relevant = same topic AND ts in the newest 20 percent. Systems: text, vector, RRF, DBSF, LINEAR (text + vector) and, with a third rank-only or scored recency leg, RRF3 w=[1,1,0.3], RRF3 w=[1,1,1], DBSF3, LINEAR3.
//   Hybrid <workDir> <outDir> <docs> <topics> <queries> <seed>
// SQL forms follow the tested statements of SQLFunctionVectorFuseTest, Issue10129FuseRerankRecordLoadTest and Issue10217HeldRowsAfterWriteTest at a3a5d12457 (read, not executed): UNVERIFIED until the dry run.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;

public final class Hybrid {
  static final int DIM = 64, BG = 2000, TOPIC_WORDS = 6;
  static final double P_TEXT_BAD = 0.35, P_VEC_BAD = 0.35, VEC_SIGMA = 0.12, QVEC_SIGMA = 0.05;
  static final double RECENT_FRACTION = 0.20;
  static Database db;

  static float[][] centroids(final int t, final Random r) {
    final float[][] c = new float[t][DIM];
    for (int i = 0; i < t; i++) {
      double n = 0;
      for (int d = 0; d < DIM; d++) {
        c[i][d] = (float) r.nextGaussian();
        n += c[i][d] * c[i][d];
      }
      final float s = (float) Math.sqrt(n);
      for (int d = 0; d < DIM; d++)
        c[i][d] /= s;
    }
    return c;
  }

  static float[] noisy(final float[] c, final double sigma, final Random r) {
    final float[] v = new float[DIM];
    for (int d = 0; d < DIM; d++)
      v[d] = c[d] + (float) (sigma * r.nextGaussian());
    return v;
  }

  static String topicWord(final int t, final int j) {
    return "tw" + t + "x" + j; // one StandardAnalyzer token (letters and digits), no stemming involved
  }

  static String text(final int topic, final int topics, final Random r) {
    final StringBuilder b = new StringBuilder();
    for (int i = 0; i < 10; i++) {
      final double u = r.nextDouble();
      b.append("bg").append((int) (BG * u * u)).append(' '); // skewed, Zipf-like background
    }
    int src = topic;
    if (r.nextDouble() < P_TEXT_BAD)
      src = (topic + 1 + r.nextInt(topics - 1)) % topics;
    for (int i = 0; i < 4; i++)
      b.append(topicWord(src, r.nextInt(TOPIC_WORDS))).append(' ');
    return b.toString().trim();
  }

  static void exec(final String sql, final Object... p) {
    try (ResultSet ignored = db.command("sql", sql, p)) {
      // summary row not needed
    }
  }

  static final String TEXT_LEG = "(SELECT @rid, $score FROM Mem WHERE SEARCH_INDEX('Mem[text]', ?) = true LIMIT 100)";
  static final String VEC_LEG = "`vector.neighbors`('Mem[embedding]', ?, 100)";
  static final String REC_RANK = "(SELECT @rid FROM Mem ORDER BY ts DESC LIMIT 100)";
  static final String REC_SCORE = "(SELECT @rid, ts AS score FROM Mem ORDER BY ts DESC LIMIT 100)";

  static String fused(final String legs, final String opts) {
    return "SELECT did, topic, ts FROM (SELECT expand(`vector.fuse`(" + legs + ", {" + opts + ", limit: 10})))";
  }

  public static void main(final String[] a) throws Exception {
    final Path work = Path.of(a[0]), out = Path.of(a[1]);
    final int docs = Integer.parseInt(a[2]), topics = Integer.parseInt(a[3]), nq = Integer.parseInt(a[4]);
    final long seed = Long.parseLong(a[5]);
    Files.createDirectories(out);
    final Path rows = out.resolve("rows.jsonl");
    final Random r = new Random(seed);
    final float[][] cen = centroids(topics, r);
    final Path dbp = work.resolve("hybrid-db");
    Common.deleteTree(dbp);
    try (DatabaseFactory f = new DatabaseFactory(dbp.toString())) {
      db = f.create();
      exec("CREATE DOCUMENT TYPE Mem");
      exec("CREATE PROPERTY Mem.did STRING");
      exec("CREATE PROPERTY Mem.topic INTEGER");
      exec("CREATE PROPERTY Mem.ts LONG");
      exec("CREATE PROPERTY Mem.text STRING");
      exec("CREATE PROPERTY Mem.embedding ARRAY_OF_FLOATS");
      exec("CREATE INDEX ON Mem (text) FULL_TEXT");
      for (int s = 0; s < docs; s += 1000) {
        db.begin();
        for (int i = s; i < Math.min(docs, s + 1000); i++) {
          final int t = r.nextInt(topics);
          int vt = t;
          if (r.nextDouble() < P_VEC_BAD)
            vt = (t + 1 + r.nextInt(topics - 1)) % topics;
          exec("INSERT INTO Mem SET did = ?, topic = ?, ts = ?, text = ?, embedding = ?", "m" + i, t, (long) i, text(t, topics, r), noisy(cen[vt], VEC_SIGMA, r));
        }
        db.commit();
      }
      exec("CREATE INDEX ON Mem (embedding) LSM_VECTOR METADATA {\"dimensions\": " + DIM + ", \"similarity\": \"COSINE\"}");

      final long cutoff = (long) (docs * (1 - RECENT_FRACTION));
      final Map<String, String> systems = new LinkedHashMap<>();
      systems.put("text", "SELECT did, topic, ts FROM Mem WHERE SEARCH_INDEX('Mem[text]', ?) = true ORDER BY $score DESC LIMIT 10");
      systems.put("vector", "SELECT did, topic, ts FROM (SELECT expand(`vector.neighbors`('Mem[embedding]', ?, 10)))"); // takes ONE parameter: the vector (the text query is not bound)
      systems.put("RRF", fused(TEXT_LEG + ", " + VEC_LEG, "fusion: 'RRF', k: 60"));
      systems.put("DBSF", fused(TEXT_LEG + ", " + VEC_LEG, "fusion: 'DBSF'"));
      systems.put("LINEAR", fused(TEXT_LEG + ", " + VEC_LEG, "fusion: 'LINEAR'"));
      systems.put("RRF3-w0.3", fused(TEXT_LEG + ", " + VEC_LEG + ", " + REC_RANK, "fusion: 'RRF', k: 60, weights: [1.0, 1.0, 0.3]"));
      systems.put("RRF3-w1.0", fused(TEXT_LEG + ", " + VEC_LEG + ", " + REC_RANK, "fusion: 'RRF', k: 60, weights: [1.0, 1.0, 1.0]"));
      systems.put("DBSF3", fused(TEXT_LEG + ", " + VEC_LEG + ", " + REC_SCORE, "fusion: 'DBSF'"));
      systems.put("LINEAR3", fused(TEXT_LEG + ", " + VEC_LEG + ", " + REC_SCORE, "fusion: 'LINEAR', weights: [1.0, 1.0, 0.3]"));

      final Map<String, double[]> sumP = new LinkedHashMap<>(); // system -> {F1 sum, F2 sum}
      final Map<String, int[]> chk = new LinkedHashMap<>(); // system -> {errors, short results, duplicate ids}
      for (final String k : systems.keySet()) {
        sumP.put(k, new double[2]);
        chk.put(k, new int[3]);
      }
      for (int q = 0; q < nq; q++) {
        final int t = r.nextInt(topics);
        final StringBuilder qs = new StringBuilder();
        final List<Integer> js = new ArrayList<>(List.of(0, 1, 2, 3, 4, 5));
        java.util.Collections.shuffle(js, r);
        for (int i = 0; i < 3; i++)
          qs.append(topicWord(t, js.get(i))).append(' ');
        final String qtext = Common.queryString(qs.toString().trim());
        final float[] qv = noisy(cen[t], QVEC_SIGMA, r);
        for (final Map.Entry<String, String> e : systems.entrySet()) {
          final String sys = e.getKey();
          final Object[] params = sys.equals("vector") ? new Object[] { qv } : sys.equals("text") ? new Object[] { qtext } : new Object[] { qtext, qv };
          int rel1 = 0, rel2 = 0, n = 0;
          final Set<String> seen = new HashSet<>();
          try (ResultSet rs = db.query("sql", e.getValue(), params)) {
            while (rs.hasNext()) {
              final Result x = rs.next();
              final String did = x.getProperty("did");
              final Number topic = x.getProperty("topic"), ts = x.getProperty("ts");
              n++;
              if (!seen.add(did))
                chk.get(sys)[2]++;
              if (topic.intValue() == t) {
                rel1++;
                if (ts.longValue() >= cutoff)
                  rel2++;
              }
            }
          } catch (final RuntimeException ex) {
            chk.get(sys)[0]++;
            if (chk.get(sys)[0] == 1)
              System.out.println("ERROR system " + sys + ": " + ex);
          }
          if (n < 10)
            chk.get(sys)[1]++;
          sumP.get(sys)[0] += rel1 / 10.0;
          sumP.get(sys)[1] += rel2 / 10.0;
        }
      }
      for (final String sys : systems.keySet())
        Common.emit(rows, Common.row("part", "f-hybrid", "system", sys, "docs", docs, "topics", topics, "queries", nq, "seed", seed, "p_text_bad", P_TEXT_BAD, "p_vec_bad", P_VEC_BAD,
            "p10_F1_topic", sumP.get(sys)[0] / nq, "p10_F2_topic_recent", sumP.get(sys)[1] / nq, "errors", chk.get(sys)[0], "short_results", chk.get(sys)[1], "duplicate_ids", chk.get(sys)[2]));
      db.close();
    }
    Common.deleteTree(dbp);
    System.exit(0);
  }
}
