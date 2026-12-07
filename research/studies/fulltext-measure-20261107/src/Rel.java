// REMOVE WHEN: the fulltext-measure-20261107 study is reported or dropped. WRITTEN 2026-11-07, NOT COMPILED, NOT RUN.
// Group a (relevance, latency) and group e (memory, disk, load rate) for two engines on the same BEIR corpus: arcade (FULL_TEXT index, SQL SEARCH_INDEX ordered by $score) and lucene (Lucene 10.5.2 in process, BM25 k1 1.2 b 0.75).
//   Rel a   <arcade|lucene> <std|stop|en> <dsDir> <dsName> <outDir> <sizes csv: e.g. 10000,50000,full> <passes> <maxQ> <docLimit> <workDir>
//   Rel mem <arcade|lucene> <std|stop|en> <dsDir> <dsName> <outDir> <variant: noindex|before|after|index> <docLimit> <workDir>
// Rows go to <outDir>/rows.jsonl (and stdout); run files (qid, docid, rank, score; k = 100) to <outDir>/runs/.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import org.apache.lucene.analysis.Analyzer;
import org.apache.lucene.document.Document;
import org.apache.lucene.document.Field;
import org.apache.lucene.document.StringField;
import org.apache.lucene.document.TextField;
import org.apache.lucene.index.DirectoryReader;
import org.apache.lucene.index.IndexWriter;
import org.apache.lucene.index.IndexWriterConfig;
import org.apache.lucene.index.StoredFields;
import org.apache.lucene.queryparser.classic.QueryParser;
import org.apache.lucene.search.IndexSearcher;
import org.apache.lucene.search.Query;
import org.apache.lucene.search.ScoreDoc;
import org.apache.lucene.search.TopDocs;
import org.apache.lucene.search.similarities.BM25Similarity;
import org.apache.lucene.store.Directory;
import org.apache.lucene.store.FSDirectory;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class Rel {
  record Hit(String id, double score) {
  }

  interface Eng extends AutoCloseable {
    void load(List<String[]> docs) throws Exception;

    /** variant 1 = ORDER BY $score DESC LIMIT k (ArcadeDB) / TopDocs (Lucene); variant 2 = LIMIT k without ORDER BY (ArcadeDB only). */
    List<Hit> search(String qstr, int k, int variant) throws Exception;

    long bytes() throws Exception;

    @Override
    void close() throws Exception;
  }

  // ------------------------------------------------------------------ ArcadeDB

  static final class Arcade implements Eng {
    final Path dir;
    final String analyzerClass;
    final DatabaseFactory factory;
    final Database db;

    Arcade(final Path dir, final String analyzer, final boolean indexBefore) throws Exception {
      this.dir = dir;
      this.analyzerClass = Common.arcadeAnalyzerClass(analyzer);
      Common.deleteTree(dir);
      factory = new DatabaseFactory(dir.toString());
      db = factory.create();
      exec("CREATE DOCUMENT TYPE " + Common.TYPE);
      exec("CREATE PROPERTY " + Common.TYPE + ".did STRING");
      exec("CREATE PROPERTY " + Common.TYPE + ".contents STRING");
      if (indexBefore)
        createIndex();
    }

    void exec(final String sql) {
      try (ResultSet ignored = db.command("sql", sql)) {
        // one summary row, not needed
      }
    }

    void createIndex() {
      exec("CREATE INDEX ON " + Common.TYPE + " (contents) FULL_TEXT METADATA {\"analyzer\": \"" + analyzerClass + "\"}");
    }

    String engineVersion() {
      try (ResultSet rs = db.query("sql", "SELECT version() AS v")) {
        return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("v")) : "n/a";
      } catch (final RuntimeException e) {
        return "n/a (" + e.getClass().getSimpleName() + ")";
      }
    }

    String indexMeta() {
      try (ResultSet rs = db.query("sql", "SELECT FROM schema:indexes")) {
        final StringBuilder b = new StringBuilder();
        while (rs.hasNext())
          b.append(rs.next()).append(' ');
        return b.toString();
      } catch (final RuntimeException e) {
        return "n/a (" + e.getClass().getSimpleName() + ")";
      }
    }

    @Override
    public void load(final List<String[]> docs) {
      for (int s = 0; s < docs.size(); s += 1000) {
        db.begin();
        for (int i = s; i < Math.min(docs.size(), s + 1000); i++)
          db.newDocument(Common.TYPE).set("did", docs.get(i)[0]).set("contents", docs.get(i)[1]).save();
        db.commit();
      }
    }

    @Override
    public List<Hit> search(final String qstr, final int k, final int variant) {
      final String sql = "SELECT did, $score AS s FROM " + Common.TYPE + " WHERE SEARCH_INDEX('" + Common.INDEX + "', ?) = true"
          + (variant == 1 ? " ORDER BY $score DESC" : "") + " LIMIT " + k;
      final List<Hit> out = new ArrayList<>(k);
      try (ResultSet rs = db.query("sql", sql, qstr)) {
        while (rs.hasNext()) {
          final Result r = rs.next();
          final String id = r.getProperty("did");
          final Number s = r.getProperty("s");
          out.add(new Hit(id, s.doubleValue()));
        }
      }
      return out;
    }

    @Override
    public long bytes() throws Exception {
      return Common.dirBytes(dir);
    }

    @Override
    public void close() {
      db.close();
      factory.close();
    }
  }

  // ------------------------------------------------------------------ Lucene

  static final class Lucene implements Eng {
    final Path dir;
    final Analyzer analyzer;
    Directory fsDir;
    IndexSearcher searcher;
    DirectoryReader reader;
    QueryParser parser;
    StoredFields stored;

    Lucene(final Path dir, final String analyzerName) throws Exception {
      this.dir = dir;
      this.analyzer = Common.luceneAnalyzer(analyzerName);
      Common.deleteTree(dir);
      Files.createDirectories(dir);
    }

    @Override
    public void load(final List<String[]> docs) throws Exception {
      fsDir = FSDirectory.open(dir);
      final IndexWriterConfig cfg = new IndexWriterConfig(analyzer);
      cfg.setSimilarity(new BM25Similarity(1.2f, 0.75f));
      cfg.setRAMBufferSizeMB(64);
      try (IndexWriter w = new IndexWriter(fsDir, cfg)) {
        for (final String[] d : docs) {
          final Document doc = new Document();
          doc.add(new StringField("did", d[0], Field.Store.YES));
          doc.add(new TextField("contents", d[1], Field.Store.NO));
          w.addDocument(doc);
        }
        w.commit();
        w.forceMerge(1); // one segment: the layout a long-lived index converges to; stated in the README
        w.commit();
      }
      reader = DirectoryReader.open(fsDir);
      searcher = new IndexSearcher(reader);
      searcher.setSimilarity(new BM25Similarity(1.2f, 0.75f));
      parser = new QueryParser("contents", analyzer);
      stored = searcher.storedFields();
    }

    @Override
    public List<Hit> search(final String qstr, final int k, final int variant) throws Exception {
      final Query q = parser.parse(qstr);
      final TopDocs td = searcher.search(q, k);
      final List<Hit> out = new ArrayList<>(td.scoreDocs.length);
      for (final ScoreDoc sd : td.scoreDocs)
        out.add(new Hit(stored.document(sd.doc).get("did"), sd.score));
      return out;
    }

    @Override
    public long bytes() throws Exception {
      return Common.dirBytes(dir);
    }

    @Override
    public void close() throws Exception {
      if (reader != null)
        reader.close();
      if (fsDir != null)
        fsDir.close();
      analyzer.close();
    }
  }

  // ------------------------------------------------------------------ group a

  static void runA(final String[] a) throws Exception {
    final String engine = a[1], an = a[2], ds = a[4];
    final Path dsDir = Path.of(a[3]), out = Path.of(a[5]), work = Path.of(a[10]);
    final String[] sizes = a[6].split(",");
    final int passes = Integer.parseInt(a[7]), maxQ = Integer.parseInt(a[8]), docLimit = Integer.parseInt(a[9]);
    Files.createDirectories(out.resolve("runs"));
    final Path rows = out.resolve("rows.jsonl");
    final List<String[]> corpus = Common.corpus(dsDir, docLimit);
    final Map<String, Map<String, Integer>> qrels = Common.qrels(dsDir);
    final LinkedHashMap<String, String> queries = Common.queries(dsDir, qrels, maxQ);
    final String tag = docLimit > 0 ? "dry" : "full";
    final List<String> qkeys = new ArrayList<>(queries.keySet());
    boolean doneFull = false;
    for (final String sz : sizes) {
      final int n = sz.equals("full") ? corpus.size() : Integer.parseInt(sz);
      if (n > corpus.size()) {
        Common.emit(rows, Common.row("part", "a-skip", "engine", engine, "analyzer", an, "dataset", ds, "n_docs_asked", n, "corpus_size", corpus.size(), "reason", "subsample larger than corpus"));
        continue;
      }
      final boolean full = n == corpus.size();
      if (full && doneFull)
        continue;
      doneFull |= full;
      final List<String[]> docs = corpus.subList(0, n);
      final Path wd = work.resolve(engine + "-" + an + "-" + ds + "-" + n);
      final Eng e = engine.equals("arcade") ? new Arcade(wd, an, true) : new Lucene(wd, an);
      try {
        final long t0 = System.nanoTime();
        e.load(docs);
        final double buildMs = (System.nanoTime() - t0) / 1e6;
        final String ver = e instanceof Arcade ar ? ar.engineVersion() : "lucene-10.5.2";
        if (e instanceof Arcade ar) {
          final String want = System.getProperty("ftm.engine.build", "");
          if (!want.isEmpty() && !ver.contains(want)) {
            System.out.println("CHECK FAIL ENGINE: version() = " + ver + " does not contain " + want);
            System.exit(4);
          }
          Common.emit(rows, Common.row("part", "a-meta", "engine", engine, "analyzer", an, "dataset", ds, "engine_version", ver, "index_meta", ar.indexMeta(), "java", System.getProperty("java.version")));
        }
        Common.emit(rows, Common.row("part", "a-build", "engine", engine, "analyzer", an, "dataset", ds, "n_docs", n, "build_ms", buildMs, "disk_bytes", e.bytes()));
        if (full) {
          final Map<String, Map<String, Double>> run = new HashMap<>();
          final Map<String, List<String[]>> runOut = new LinkedHashMap<>();
          int variantMismatch = 0;
          for (final String qid : qkeys) {
            final String qs = Common.queryString(queries.get(qid));
            final List<Hit> hits = e.search(qs, 100, 1);
            final Map<String, Double> m = new HashMap<>();
            final List<String[]> o = new ArrayList<>();
            for (final Hit h : hits) {
              m.put(h.id(), h.score());
              o.add(new String[] { h.id(), Double.toString(h.score()) });
            }
            run.put(qid, m);
            runOut.put(qid, o);
            if (e instanceof Arcade) {
              final List<Hit> h2 = e.search(qs, 100, 2);
              boolean same = h2.size() == hits.size();
              for (int i = 0; same && i < h2.size(); i++)
                same = h2.get(i).id().equals(hits.get(i).id());
              if (!same)
                variantMismatch++;
            }
          }
          Common.writeRun(out.resolve("runs").resolve(engine + "-" + an + "-" + ds + "-" + tag + ".tsv"), runOut);
          final double[] ev = Common.evaluate(run, qrels, run.keySet());
          Common.emit(rows, Common.row("part", "a-rel", "engine", engine, "analyzer", an, "dataset", ds, "tag", tag, "n_docs", n, "n_queries", qkeys.size(), "n_evaluated", (int) ev[2], "ndcg10", ev[0], "recall100", ev[1]));
          if (e instanceof Arcade)
            Common.emit(rows, Common.row("part", "a-variant", "engine", engine, "analyzer", an, "dataset", ds, "tag", tag, "queries_where_S1_and_S2_differ", variantMismatch, "n_queries", qkeys.size()));
        }
        for (final int variant : engine.equals("arcade") ? new int[] { 1, 2 } : new int[] { 1 }) {
          for (int w = 0; w < 2; w++) // warm-up passes, not recorded
            for (final String qid : qkeys)
              e.search(Common.queryString(queries.get(qid)), 10, variant);
          final double[] ms = new double[passes * qkeys.size()];
          int j = 0;
          for (int p = 0; p < passes; p++)
            for (final String qid : qkeys) {
              final String qs = Common.queryString(queries.get(qid));
              final long s = System.nanoTime();
              e.search(qs, 10, variant);
              ms[j++] = (System.nanoTime() - s) / 1e6;
            }
          final double[] so = Common.sortedCopy(ms);
          Common.emit(rows, Common.row("part", "a-lat", "engine", engine, "analyzer", an, "dataset", ds, "tag", tag, "n_docs", n, "k", 10, "variant", variant, "threads", 1, "samples", ms.length,
              "p50_ms", Common.percentile(so, 0.50), "p99_ms", Common.percentile(so, 0.99), "mean_ms", Common.mean(ms), "max_ms", so.length == 0 ? Double.NaN : so[so.length - 1]));
        }
      } finally {
        e.close();
        Common.deleteTree(wd);
      }
    }
  }

  // ------------------------------------------------------------------ group e

  static void runMem(final String[] a) throws Exception {
    final String engine = a[1], an = a[2], ds = a[4], variant = a[6];
    final Path dsDir = Path.of(a[3]), out = Path.of(a[5]), work = Path.of(a[8]);
    final int docLimit = Integer.parseInt(a[7]);
    Files.createDirectories(out);
    final List<String[]> docs = Common.corpus(dsDir, docLimit);
    final Path wd = work.resolve("mem-" + engine + "-" + an + "-" + ds + "-" + variant);
    final long heap0 = Common.usedHeapAfterGc();
    final Eng e = engine.equals("arcade") ? new Arcade(wd, an, variant.equals("before")) : new Lucene(wd, an);
    try {
      final long t0 = System.nanoTime();
      e.load(docs);
      final double loadMs = (System.nanoTime() - t0) / 1e6;
      double indexMs = 0;
      if (e instanceof Arcade ar && variant.equals("after")) {
        final long t1 = System.nanoTime();
        ar.createIndex();
        indexMs = (System.nanoTime() - t1) / 1e6;
      }
      final long heap = Common.usedHeapAfterGc();
      final long rss = Common.procKb("VmRSS"), hwm = Common.procKb("VmHWM");
      e.close();
      final long bytes = e.bytes();
      Common.emit(out.resolve("rows.jsonl"), Common.row("part", "e-mem", "engine", engine, "analyzer", an, "dataset", ds, "variant", variant, "n_docs", docs.size(), "load_ms", loadMs, "index_after_ms", indexMs,
          "docs_per_s_load", docs.size() / (loadMs / 1000.0), "heap_before_mb", heap0 / 1048576.0, "heap_after_load_mb", heap / 1048576.0, "vmrss_mb", rss / 1024.0, "vmhwm_mb", hwm / 1024.0, "disk_bytes", bytes));
    } finally {
      Common.deleteTree(wd);
    }
  }

  public static void main(final String[] a) throws Exception {
    switch (a.length == 0 ? "" : a[0]) {
      case "a" -> runA(a);
      case "mem" -> runMem(a);
      default -> {
        System.err.println("usage: Rel a|mem ... (see the header of Rel.java)");
        System.exit(2);
      }
    }
  }
}
