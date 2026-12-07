// REMOVE WHEN: the fulltext-measure-20261107 study is reported or dropped. WRITTEN 2026-11-07, NOT COMPILED, NOT RUN.
// Group c (freshness, read-your-writes) and group d (churn correctness against a brute-force token oracle, plus the score drift check) on the ArcadeDB engine API.
//   Correct fresh <workDir> <outDir> <reps> <fillerDocs>
//   Correct churn <workDir> <outDir> <seed> <n>
// The churn part is the Ft.java of repros/fulltext-20261017 (written for the 2026-10-17 hunt and compiled and run then), reduced to counting. Rows go to <outDir>/rows.jsonl.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import org.apache.lucene.analysis.TokenStream;
import org.apache.lucene.analysis.standard.StandardAnalyzer;
import org.apache.lucene.analysis.tokenattributes.CharTermAttribute;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class Correct {

  // ====================================================================== group c: freshness

  static final class Fresh {
    static Database db;
    static ExecutorService other;
    static final String IX = "Doc[contents]";

    static Set<String> ids(final String token) {
      final Set<String> s = new TreeSet<>();
      try (ResultSet rs = db.query("sql", "SELECT did FROM Doc WHERE SEARCH_INDEX('" + IX + "', ?) = true", token)) {
        while (rs.hasNext()) {
          final String id = rs.next().getProperty("did");
          s.add(id);
        }
      }
      return s;
    }

    static Set<String> idsOther(final String token) throws Exception {
      return other.submit(() -> ids(token)).get();
    }

    static void sql(final String q, final Object... p) {
      try (ResultSet ignored = db.command("sql", q, p)) {
        // summary row not needed
      }
    }

    static void insert(final String did, final String text) {
      sql("INSERT INTO Doc SET did = ?, contents = ?", did, text);
    }

    static String filler(final Random r, final int words) {
      final StringBuilder b = new StringBuilder();
      for (int i = 0; i < words; i++)
        b.append(i > 0 ? " " : "").append("w").append(r.nextInt(3000));
      return b.toString();
    }

    static void row(final Path rows, final String mode, final int reps, final int firstCallMisses, final int otherViolations, final long[] visUs, final double maxPollMs) throws Exception {
      final double[] v = new double[visUs.length];
      for (int i = 0; i < v.length; i++)
        v[i] = visUs[i];
      final double[] so = Common.sortedCopy(v);
      Common.emit(rows, Common.row("part", "c-fresh", "mode", mode, "reps", reps, "first_call_misses", firstCallMisses, "other_violations", otherViolations,
          "commit_to_first_hit_us_p50", Common.percentile(so, 0.5), "p99", Common.percentile(so, 0.99), "max", so.length == 0 ? Double.NaN : so[so.length - 1], "max_poll_ms_after_a_miss", maxPollMs));
    }

    /** Poll up to 2 s at 1 ms for the expected ids; returns the ms waited (0 when the first call was right is NOT passed here). */
    static double poll(final String token, final Set<String> want, final boolean otherThread) throws Exception {
      final long t0 = System.nanoTime();
      while ((System.nanoTime() - t0) < 2_000_000_000L) {
        Thread.sleep(1);
        if ((otherThread ? idsOther(token) : ids(token)).equals(want))
          return (System.nanoTime() - t0) / 1e6;
      }
      return 2000;
    }

    static void run(final String[] a) throws Exception {
      final Path work = Path.of(a[1]), out = Path.of(a[2]);
      final int reps = Integer.parseInt(a[3]), filler = Integer.parseInt(a[4]);
      Files.createDirectories(out);
      final Path rows = out.resolve("rows.jsonl");
      Common.deleteTree(work.resolve("fresh-db"));
      other = Executors.newSingleThreadExecutor();
      try (DatabaseFactory f = new DatabaseFactory(work.resolve("fresh-db").toString())) {
        db = f.create();
        sql("CREATE DOCUMENT TYPE Doc");
        sql("CREATE PROPERTY Doc.did STRING");
        sql("CREATE PROPERTY Doc.contents STRING");
        sql("CREATE INDEX ON Doc (did) UNIQUE");
        sql("CREATE INDEX ON Doc (contents) FULL_TEXT");
        final Random r = new Random(7);
        for (int s = 0; s < filler; s += 1000) {
          db.begin();
          for (int i = s; i < Math.min(filler, s + 1000); i++)
            insert("f" + i, filler(r, 30));
          db.commit();
        }
        // 1 same thread: commit, then search in the next call
        int miss = 0;
        double maxPoll = 0;
        long[] vis = new long[reps];
        for (int i = 0; i < reps; i++) {
          final String tok = "zqsame" + i + "x", did = "s" + i;
          db.begin();
          insert(did, "alpha " + tok + " beta");
          db.commit();
          final long t0 = System.nanoTime();
          final boolean ok = ids(tok).equals(Set.of(did));
          vis[i] = (System.nanoTime() - t0) / 1000;
          if (!ok) {
            miss++;
            maxPoll = Math.max(maxPoll, poll(tok, Set.of(did), false));
          }
        }
        row(rows, "same-thread", reps, miss, 0, vis, maxPoll);
        // 2 other thread: the commit has returned, the doc id is handed over (happens-before), the reader's first call must see it
        miss = 0;
        maxPoll = 0;
        vis = new long[reps];
        for (int i = 0; i < reps; i++) {
          final String tok = "zqother" + i + "x", did = "o" + i;
          db.begin();
          insert(did, "alpha " + tok + " beta");
          db.commit();
          final long t0 = System.nanoTime();
          final boolean ok = idsOther(tok).equals(Set.of(did));
          vis[i] = (System.nanoTime() - t0) / 1000;
          if (!ok) {
            miss++;
            maxPoll = Math.max(maxPoll, poll(tok, Set.of(did), true));
          }
        }
        row(rows, "other-thread", reps, miss, 0, vis, maxPoll);
        // 3 uncommitted: own transaction sees its row (first_call_misses counts a miss), another thread must not see it (other_violations), after rollback nobody sees it (other_violations too)
        miss = 0;
        int viol = 0;
        vis = new long[reps];
        for (int i = 0; i < reps; i++) {
          final String tok = "zqtx" + i + "x", did = "t" + i;
          db.begin();
          insert(did, "alpha " + tok + " beta");
          final long t0 = System.nanoTime();
          if (!ids(tok).equals(Set.of(did)))
            miss++;
          vis[i] = (System.nanoTime() - t0) / 1000;
          if (!idsOther(tok).isEmpty())
            viol++;
          db.rollback();
          if (!ids(tok).isEmpty() || !idsOther(tok).isEmpty())
            viol++;
        }
        row(rows, "uncommitted-in-tx", reps, miss, viol, vis, 0);
        // 4 update: after the commit the old token finds nothing and the new token finds the row, from both threads
        miss = 0;
        viol = 0;
        vis = new long[reps];
        for (int i = 0; i < reps; i++) {
          final String oldT = "zqold" + i + "x", newT = "zqnew" + i + "x", did = "u" + i;
          db.begin();
          insert(did, "alpha " + oldT + " beta");
          db.commit();
          db.begin();
          sql("UPDATE Doc SET contents = ? WHERE did = ?", "alpha " + newT + " beta", did);
          db.commit();
          final long t0 = System.nanoTime();
          final boolean okNew = ids(newT).equals(Set.of(did));
          vis[i] = (System.nanoTime() - t0) / 1000;
          if (!okNew || !idsOther(newT).equals(Set.of(did)))
            miss++;
          if (!ids(oldT).isEmpty() || !idsOther(oldT).isEmpty())
            viol++;
        }
        row(rows, "update", reps, miss, viol, vis, 0);
        // 5 delete: after the commit the token finds nothing from both threads
        miss = 0;
        viol = 0;
        vis = new long[reps];
        for (int i = 0; i < reps; i++) {
          final String tok = "zqdel" + i + "x", did = "d" + i;
          db.begin();
          insert(did, "alpha " + tok + " beta");
          db.commit();
          if (!ids(tok).equals(Set.of(did)))
            miss++; // the insert itself was not visible: counted as a miss
          db.begin();
          sql("DELETE FROM Doc WHERE did = ?", did);
          db.commit();
          final long t0 = System.nanoTime();
          final boolean gone = ids(tok).isEmpty();
          vis[i] = (System.nanoTime() - t0) / 1000;
          if (!gone || !idsOther(tok).isEmpty())
            viol++;
        }
        row(rows, "delete", reps, miss, viol, vis, 0);
        db.close();
      } finally {
        other.shutdownNow();
      }
    }
  }

  // ====================================================================== group d: churn (Ft.java, reduced to counting)

  static final class Churn {
    static final String[] VOC = { "alpha", "beta", "gamma", "delta", "Alpha", "BETA", "Gamma", "café", "cafe", "NAÏVE", "naive", "foo-bar", "x_y", "it's", "e-mail", "the", "a", "42", "3.14", "日本", "", "Delta,", "(beta)", "alpha.beta", "GAMMA!" };
    static final String[] QW = { "alpha", "beta", "gamma", "delta", "café", "cafe", "naïve", "naive", "foo", "bar", "e", "mail", "42", "the", "x_y", "it's" };
    static Database db;
    static Random r;
    static String phase;
    static StandardAnalyzer an = new StandardAnalyzer();
    static final Map<String, Integer> bad = new TreeMap<>(); // type -> mismatches
    static final List<String> detail = new ArrayList<>();

    static Set<String> toks(final Object v) throws Exception {
      final Set<String> s = new HashSet<>();
      if (v == null)
        return s;
      final Collection<?> c = v instanceof Collection<?> cc ? cc : List.of(v);
      for (final Object o : c) {
        if (o == null)
          continue;
        try (TokenStream ts = an.tokenStream("contents", o.toString())) {
          ts.reset();
          final CharTermAttribute a = ts.getAttribute(CharTermAttribute.class);
          while (ts.incrementToken())
            s.add(a.toString());
          ts.end();
        }
      }
      return s;
    }

    static String text(final int max) {
      final int n = r.nextInt(max + 1);
      if (r.nextInt(12) == 0)
        return r.nextInt(2) == 0 ? null : "";
      final StringBuilder b = new StringBuilder();
      for (int i = 0; i < n; i++) {
        if (i > 0)
          b.append(r.nextInt(5) == 0 ? "  " : " ");
        b.append(VOC[r.nextInt(VOC.length)]);
      }
      return b.toString();
    }

    static Set<String> rids(final String sql, final Object... p) {
      final Set<String> s = new TreeSet<>();
      try (ResultSet rs = db.query("sql", sql, p)) {
        while (rs.hasNext()) {
          final Result x = rs.next();
          s.add(x.getIdentity().get().toString());
        }
      }
      return s;
    }

    static String arr(final String[] p) {
      final StringBuilder b = new StringBuilder("[");
      for (int i = 0; i < p.length; i++)
        b.append(i > 0 ? "," : "").append("'").append(p[i]).append("'");
      return b.append("]").toString();
    }

    static void report(final String type, final String form, final String msg) {
      bad.merge(type, 1, Integer::sum);
      detail.add("MISMATCH phase=" + phase + " type=" + type + " " + form + " " + msg);
      System.out.println(detail.get(detail.size() - 1));
    }

    static String head(final Set<String> s) {
      return s.stream().limit(4).toList().toString();
    }

    static void cmp(final String type, final String form, final Set<String> exp, final Set<String> got) {
      if (exp.equals(got))
        return;
      final Set<String> extra = new TreeSet<>(got);
      extra.removeAll(exp);
      final Set<String> miss = new TreeSet<>(exp);
      miss.removeAll(got);
      report(type, form, "extra=" + extra.size() + " " + head(extra) + " missing=" + miss.size() + " " + head(miss) + " expected=" + exp.size() + " got=" + got.size());
    }

    static void check(final String type, final String[] props) throws Exception {
      final List<Document> all = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "select from " + type)) {
        while (rs.hasNext())
          all.add(rs.next().toElement());
      }
      final Map<String, Set<String>> oracleAny = new HashMap<>();
      final Map<String, Map<String, Set<String>>> oracleF = new HashMap<>();
      for (final Document d : all)
        for (final String p : props)
          for (final String t : toks(d.get(p))) {
            oracleAny.computeIfAbsent(t, k -> new TreeSet<>()).add(d.getIdentity().toString());
            oracleF.computeIfAbsent(p, k -> new HashMap<>()).computeIfAbsent(t, k -> new TreeSet<>()).add(d.getIdentity().toString());
          }
      String ix = null;
      for (final Index i : db.getSchema().getIndexes())
        if (i instanceof TypeIndex && i.getTypeName().equals(type) && i.getType() == Schema.INDEX_TYPE.FULL_TEXT)
          ix = i.getName();
      if (ix == null) {
        System.out.println("no FT index on " + type);
        bad.merge(type, 1, Integer::sum); // a missing index is a failure, not a skip
        return;
      }
      for (final String w : QW) {
        final Set<String> qt = toks(w);
        if (qt.size() != 1)
          continue;
        final String t = qt.iterator().next();
        final Set<String> exp = oracleAny.getOrDefault(t, Set.of());
        cmp(type, "SEARCH_INDEX(" + ix + ", " + w + ")", exp, rids("select from " + type + " where SEARCH_INDEX('" + ix + "', ?) = true", w));
        cmp(type, "SEARCH_FIELDS([" + String.join(",", props) + "], " + w + ")", exp, rids("select from " + type + " where SEARCH_FIELDS(" + arr(props) + ", ?) = true", w));
        long cnt;
        try (ResultSet rs = db.query("sql", "select count(*) as c from " + type + " where SEARCH_INDEX('" + ix + "', ?) = true", w)) {
          cnt = ((Number) rs.next().getProperty("c")).longValue();
        }
        if (cnt != exp.size())
          report(type, "COUNT " + w, "count=" + cnt + " expected=" + exp.size());
        if (props.length > 1)
          for (final String p : props)
            cmp(type, "SEARCH_INDEX(" + ix + ", " + p + ":" + w + ")", oracleF.getOrDefault(p, Map.of()).getOrDefault(t, Set.of()),
                rids("select from " + type + " where SEARCH_INDEX('" + ix + "', ?) = true", p + ":" + w));
      }
      try (ResultSet rs = db.query("sql", "select $score as s from " + type + " where SEARCH_INDEX('" + ix + "', 'alpha') = true")) {
        while (rs.hasNext()) {
          final Object s = rs.next().getProperty("s");
          if (s == null || ((Number) s).floatValue() <= 0) {
            report(type, "SCORE alpha", "score=" + s);
            break;
          }
        }
      }
    }

    static void all(final String ph) throws Exception {
      phase = ph;
      check("D1", new String[] { "txt" });
      check("D2", new String[] { "a", "b" });
      check("D3", new String[] { "tags" });
      System.out.println("phase " + ph + " docs=" + db.countType("D1", true) + "/" + db.countType("D2", true) + "/" + db.countType("D3", true) + " mismatches so far " + bad);
    }

    static List<String> tagList() {
      if (r.nextInt(8) == 0)
        return null;
      final List<String> l = new ArrayList<>();
      final int n = r.nextInt(4);
      for (int i = 0; i < n; i++)
        l.add(r.nextInt(10) == 0 ? null : VOC[r.nextInt(VOC.length)]);
      return l;
    }

    static void ins(final int id) {
      db.newDocument("D1").set("id", id).set("txt", text(8)).save();
      db.newDocument("D2").set("id", id).set("a", text(5)).set("b", text(5)).save();
      db.newDocument("D3").set("id", id).set("tags", tagList()).save();
    }

    static List<Document> sample(final String t, final int n) {
      final List<Document> l = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "select from " + t + " order by id")) {
        while (rs.hasNext())
          l.add(rs.next().toElement());
      }
      Collections.shuffle(l, r);
      return l.subList(0, Math.min(n, l.size()));
    }

    static void mutate(final boolean upd, final boolean del, final int n) {
      for (final String t : new String[] { "D1", "D2", "D3" })
        for (final Document d : sample(t, n)) {
          final MutableDocument m = d.modify();
          if (del && r.nextInt(3) == 0) {
            m.delete();
            continue;
          }
          if (upd) {
            if (t.equals("D1"))
              m.set("txt", text(8));
            else if (t.equals("D2")) {
              if (r.nextBoolean())
                m.set("a", text(5));
              else
                m.set("b", text(5));
            } else
              m.set("tags", tagList());
            m.save();
          }
        }
    }

    static void compactAll() {
      for (final Index i : db.getSchema().getIndexes())
        if (i instanceof TypeIndex ti)
          for (final Index s : ti.getIndexesOnBuckets())
            if (s instanceof IndexInternal ii && ii.getName().contains("D")) {
              try {
                ii.compact();
              } catch (final Throwable e) {
                System.out.println("compact " + s.getName() + " " + e);
              }
            }
    }

    /** Score of every D1 document for fixed single-word queries, keyed by "word|id". */
    static Map<String, Double> scores(final Database d) {
      final Map<String, Double> m = new TreeMap<>();
      for (final String w : new String[] { "alpha", "beta", "gamma", "delta", "cafe", "naive", "42", "the" }) {
        try (ResultSet rs = d.query("sql", "SELECT id, $score AS s FROM D1 WHERE SEARCH_INDEX('D1[txt]', ?) = true", w)) {
          while (rs.hasNext()) {
            final Result x = rs.next();
            final Number id = x.getProperty("id"), s = x.getProperty("s");
            m.put(w + "|" + id.intValue(), s.doubleValue());
          }
        }
      }
      return m;
    }

    /** Drift check: the same surviving D1 rows in a fresh database with a fresh index must score the fixed queries like the churned index (rule D2: max relative difference <= 1e-4, same keys). */
    static void drift(final Path work, final Path rows, final long seed, final DatabaseFactory churned) throws Exception {
      final Map<String, Double> live = scores(db);
      final List<Object[]> docs = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT id, txt FROM D1")) {
        while (rs.hasNext()) {
          final Result x = rs.next();
          final Number id = x.getProperty("id");
          docs.add(new Object[] { id.intValue(), x.getProperty("txt") });
        }
      }
      final Path p2 = work.resolve("churn-rebuilt-" + seed);
      Common.deleteTree(p2);
      Map<String, Double> fresh;
      try (DatabaseFactory f2 = new DatabaseFactory(p2.toString())) {
        final Database d2 = f2.create();
        d2.transaction(() -> {
          final DocumentType ty = d2.getSchema().createDocumentType("D1");
          ty.createProperty("id", Type.INTEGER);
          ty.createProperty("txt", Type.STRING);
        });
        d2.command("sql", "CREATE INDEX ON D1 (txt) FULL_TEXT").close();
        d2.transaction(() -> {
          for (final Object[] o : docs)
            d2.newDocument("D1").set("id", o[0]).set("txt", o[1]).save();
        });
        fresh = scores(d2);
        d2.close();
      }
      Common.deleteTree(p2);
      int missingKeys = 0;
      double maxRel = 0;
      final Set<String> keys = new TreeSet<>(live.keySet());
      keys.addAll(fresh.keySet());
      for (final String k : keys) {
        final Double x = live.get(k), y = fresh.get(k);
        if (x == null || y == null) {
          missingKeys++;
          continue;
        }
        maxRel = Math.max(maxRel, Math.abs(x - y) / Math.max(1e-12, Math.abs(y)));
      }
      Common.emit(rows, Common.row("part", "d-drift", "seed", seed, "keys", keys.size(), "keys_in_only_one", missingKeys, "max_rel_score_diff", maxRel));
    }

    static void run(final String[] a) throws Exception {
      final Path work = Path.of(a[1]), out = Path.of(a[2]);
      final long seed = Long.parseLong(a[3]);
      final int n = Integer.parseInt(a[4]);
      Files.createDirectories(out);
      r = new Random(seed);
      GlobalConfiguration.INDEX_COMPACTION_MIN_PAGES_SCHEDULE.setValue(1);
      GlobalConfiguration.INDEX_COMPACTION_RAM_MB.setValue(2);
      final Path dbp = work.resolve("churn-db-" + seed);
      Common.deleteTree(dbp);
      try (DatabaseFactory f = new DatabaseFactory(dbp.toString())) {
        db = f.create();
        db.transaction(() -> {
          for (final String t : new String[] { "D1", "D2", "D3" }) {
            final DocumentType ty = db.getSchema().createDocumentType(t);
            ty.createProperty("id", Type.INTEGER);
            db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, true, t, "id");
          }
          db.getSchema().getType("D1").createProperty("txt", Type.STRING);
          db.getSchema().getType("D2").createProperty("a", Type.STRING);
          db.getSchema().getType("D2").createProperty("b", Type.STRING);
          db.getSchema().getType("D3").createProperty("tags", Type.LIST);
        });
        db.command("sql", "CREATE INDEX ON D1 (txt) FULL_TEXT").close();
        db.command("sql", "CREATE INDEX ON D2 (a, b) FULL_TEXT").close();
        try {
          db.command("sql", "CREATE INDEX ON D3 (tags BY ITEM) FULL_TEXT").close();
        } catch (final Throwable e) {
          System.out.println("D3 index: " + e);
        }
        int id = 0;
        for (int b = 0; b < 4; b++) {
          final int base = id;
          db.transaction(() -> {
            for (int i = 0; i < n / 4; i++)
              ins(base + i);
          });
          id += n / 4;
        }
        all("load");
        db.transaction(() -> mutate(true, false, n / 3));
        all("update");
        db.transaction(() -> mutate(false, true, n / 3));
        all("delete");
        db.begin();
        mutate(true, true, n / 3);
        for (int i = 0; i < 20; i++)
          ins(100000 + i);
        db.rollback();
        all("rollback");
        db.begin();
        try {
          for (int i = 0; i < 20; i++)
            ins(200000 + i);
          mutate(true, false, 20);
          ins(200000);
          db.commit();
          System.out.println("failed tx did NOT fail");
        } catch (final Throwable e) {
          System.out.println("failed tx: " + e.getClass().getSimpleName());
          if (db.isTransactionActive())
            db.rollback();
        }
        all("failedtx");
        db.close();
        db = f.open();
        all("reopen");
        int nid = 300000;
        for (int k = 0; k < 400; k++) {
          final int base = nid, kk = k;
          db.transaction(() -> {
            ins(base);
            ins(base + 1);
            if (r.nextInt(3) == 0)
              mutate(true, false, 3);
          });
          nid += 2;
          if (kk % 100 == 99) {
            Thread.sleep(1500);
            all("smalltx" + k);
          }
        }
        db.transaction(() -> mutate(true, true, n / 3));
        Thread.sleep(3000);
        all("bgcompact");
        compactAll();
        all("explicit-compact");
        drift(work, out.resolve("rows.jsonl"), seed, f);
        db.close();
        db = f.open();
        all("reopen2");
        db.close();
      }
      Common.deleteTree(dbp);
      for (final String t : new String[] { "D1", "D2", "D3" })
        Common.emit(out.resolve("rows.jsonl"), Common.row("part", "d-churn", "seed", seed, "n", n, "type", t, "mismatches", bad.getOrDefault(t, 0)));
    }
  }

  public static void main(final String[] a) throws Exception {
    switch (a.length == 0 ? "" : a[0]) {
      case "fresh" -> Fresh.run(a);
      case "churn" -> Churn.run(a);
      default -> {
        System.err.println("usage: Correct fresh|churn ... (see the header of Correct.java)");
        System.exit(2);
      }
    }
    System.exit(0);
  }
}
