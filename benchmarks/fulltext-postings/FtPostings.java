// How many postings does one ArcadeDB BM25 top-10 query read, and does its time follow them?
//
// On the engine API alone (DatabaseFactory, Database.query) and the Lucene jars the engine already depends on, no other code.
// For the FiQA-2018 BEIR corpus (first N documents in file order, N = 10,000, 50,000 and all 57,638) and two analyzers
// (std: StandardAnalyzer, no stop words; stop: the engine's StandardEnglishStopWordsAnalyzer), it:
//
//   1. loads the documents into a document type with a FULL_TEXT index created before the load (1,000 per transaction), and
//      the same documents into a Lucene index with the same analyzer (BM25 k1 1.2, b 0.75, one segment);
//   2. counts, per test query, the postings of its distinct terms: the sum of their document frequencies, read from the
//      Lucene index and checked against SEARCH_INDEX count(*) of the engine for the 40 most frequent terms and 40 others;
//   3. times SELECT did, $score AS s FROM Doc WHERE SEARCH_INDEX('Doc[contents]', ?) = true ORDER BY $score DESC LIMIT 10
//      and Lucene's IndexSearcher.search(query, 10) on the same query string (lower case, QueryParser.escape, OR), one warm-up
//      pass and three measured passes over all 648 test queries, one thread, the two engines alternating per query;
//   4. prints p50 and p99 of both, the postings per query, and a least-squares line of the engine's per-query median time
//      against its postings (slope in ns per posting, Pearson r).
//
// The postings a query "reads" are counted from the index contents, not by a counter inside the engine. What the engine does
// with them is the code path: on 26.11.1 FullTextQueryExecutor and LSMTreeFullTextIndex.computeBM25Scores read every posting of
// every term twice; on main (after ArcadeData/arcadedb#12467) FullTextTopKSearch reads every posting once into arrays and scores
// with MaxScore. Usage:
//
//   java -Xmx3g -cp 'classes:lib/*' FtPostings <fiqa dir with corpus.jsonl, queries.jsonl, qrels/test.tsv> <label> [work dir]
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.index.fulltext.StandardEnglishStopWordsAnalyzer;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.serializer.json.JSONObject;
import org.apache.lucene.analysis.Analyzer;
import org.apache.lucene.analysis.TokenStream;
import org.apache.lucene.analysis.standard.StandardAnalyzer;
import org.apache.lucene.analysis.tokenattributes.CharTermAttribute;
import org.apache.lucene.document.Document;
import org.apache.lucene.document.Field;
import org.apache.lucene.document.StringField;
import org.apache.lucene.document.TextField;
import org.apache.lucene.index.DirectoryReader;
import org.apache.lucene.index.IndexWriter;
import org.apache.lucene.index.IndexWriterConfig;
import org.apache.lucene.index.StoredFields;
import org.apache.lucene.index.Term;
import org.apache.lucene.queryparser.classic.QueryParser;
import org.apache.lucene.search.IndexSearcher;
import org.apache.lucene.search.ScoreDoc;
import org.apache.lucene.search.TopDocs;
import org.apache.lucene.search.similarities.BM25Similarity;
import org.apache.lucene.store.FSDirectory;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.stream.Stream;

public class FtPostings {
  static final int[] SIZES = { 10_000, 50_000, 0 }; // 0 = the whole corpus
  static final String[] ANALYZERS = { "std", "stop" };
  static final int WARM = 1, PASSES = 3, K = 10;
  static final String SQL = "SELECT did, $score AS s FROM Doc WHERE SEARCH_INDEX('Doc[contents]', ?) = true ORDER BY $score DESC LIMIT " + K;

  record Cell(String analyzer, int docs, int buckets, int queries, double termsMean, long postingsP50, double postingsMean,
              double arcadeP50, double arcadeP99, double luceneP50, double luceneP99, double slopeNs, double interceptMs, double r,
              double overlap, int dfChecked, int dfMismatches) {
  }

  public static void main(final String[] args) throws Exception {
    final Path ds = Path.of(args[0]);
    final String label = args[1];
    final Path work = Path.of(args.length > 2 ? args[2] : "work");
    final List<String[]> corpus = corpus(ds);
    final Map<String, String> queries = testQueries(ds);
    String engineVersion = "?";
    final List<Cell> cells = new ArrayList<>();
    try (PrintWriter tsv = new PrintWriter(Files.newBufferedWriter(Path.of("perquery-" + label + ".tsv"), StandardCharsets.UTF_8))) {
      tsv.println("analyzer\tdocs\tqid\tterms\tpostings\tmax_df\tarcade_ms\tlucene_ms\toverlap10");
      for (final String an : ANALYZERS)
        for (final int size : SIZES) {
          final List<String[]> docs = size == 0 || size >= corpus.size() ? corpus : corpus.subList(0, size);
          final String[] v = new String[1];
          cells.add(cell(an, docs, queries, work, tsv, v));
          engineVersion = v[0];
        }
    }
    System.out.println();
    System.out.println("label " + label + ", engine " + engineVersion + ", Lucene " + org.apache.lucene.util.Version.LATEST + ", java "
        + System.getProperty("java.version") + ", " + Runtime.getRuntime().availableProcessors() + " CPUs, -Xmx"
        + Runtime.getRuntime().maxMemory() / (1 << 20) + "m");
    System.out.println("FiQA-2018 test queries, top " + K + ", " + WARM + " warm-up and " + PASSES
        + " measured passes, one thread; postings = sum of the document frequencies of a query's distinct terms");
    System.out.println();
    System.out.println("| analyzer | documents | buckets | postings/query p50 | postings/query mean | ArcadeDB p50 ms | ArcadeDB p99 ms | Lucene p50 ms | Lucene p99 ms | ns/posting (fit) | r | top-10 overlap | df check |");
    System.out.println("|---|---|---|---|---|---|---|---|---|---|---|---|---|");
    for (final Cell c : cells)
      System.out.printf(Locale.ROOT, "| %s | %,d | %d | %,d | %,.0f | %.2f | %.2f | %.3f | %.3f | %.0f | %.3f | %.3f | %d/%d |%n", c.analyzer, c.docs,
          c.buckets, c.postingsP50, c.postingsMean, c.arcadeP50, c.arcadeP99, c.luceneP50, c.luceneP99, c.slopeNs, c.r, c.overlap,
          c.dfChecked - c.dfMismatches, c.dfChecked);
    System.out.println();
    System.out.println("| analyzer | growth from the first to the last size | documents | postings/query p50 | ArcadeDB p50 | Lucene p50 |");
    System.out.println("|---|---|---|---|---|---|");
    for (final String an : ANALYZERS) {
      final List<Cell> mine = cells.stream().filter(c -> c.analyzer.equals(an)).toList();
      final Cell a = mine.getFirst(), b = mine.getLast();
      System.out.printf(Locale.ROOT, "| %s | %,d to %,d | %.2fx | %.2fx | %.2fx | %.2fx |%n", an, a.docs, b.docs, (double) b.docs / a.docs,
          (double) b.postingsP50 / a.postingsP50, b.arcadeP50 / a.arcadeP50, b.luceneP50 / a.luceneP50);
    }
  }

  static Cell cell(final String an, final List<String[]> docs, final Map<String, String> queries, final Path work, final PrintWriter tsv,
      final String[] engineVersion) throws Exception {
    final Path dir = work.resolve("arcade-" + an + "-" + docs.size());
    final Path ldir = work.resolve("lucene-" + an + "-" + docs.size());
    deleteTree(dir);
    deleteTree(ldir);
    final Analyzer analyzer = an.equals("std") ? new StandardAnalyzer() : new StandardEnglishStopWordsAnalyzer();
    final String analyzerClass = an.equals("std") ? StandardAnalyzer.class.getName() : StandardEnglishStopWordsAnalyzer.class.getName();
    try (DatabaseFactory factory = new DatabaseFactory(dir.toString()); Database db = factory.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE Doc").close();
      db.command("sql", "CREATE PROPERTY Doc.did STRING").close();
      db.command("sql", "CREATE PROPERTY Doc.contents STRING").close();
      db.command("sql", "CREATE INDEX ON Doc (contents) FULL_TEXT METADATA {\"analyzer\": \"" + analyzerClass + "\"}").close();
      for (int s = 0; s < docs.size(); s += 1000) {
        db.begin();
        for (int i = s; i < Math.min(docs.size(), s + 1000); i++)
          db.newDocument("Doc").set("did", docs.get(i)[0]).set("contents", docs.get(i)[1]).save();
        db.commit();
      }
      try (ResultSet rs = db.query("sql", "SELECT version() AS v")) {
        engineVersion[0] = String.valueOf(rs.next().<Object>getProperty("v"));
      }
      int buckets;
      try (ResultSet rs = db.query("sql", "SELECT buckets FROM schema:types WHERE name = 'Doc'")) {
        final Object b = rs.next().getProperty("buckets");
        buckets = b instanceof java.util.Collection<?> c ? c.size() : -1;
      }

      final FSDirectory fsDir = FSDirectory.open(Files.createDirectories(ldir));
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
        w.forceMerge(1);
        w.commit();
      }
      try (DirectoryReader reader = DirectoryReader.open(fsDir)) {
        final IndexSearcher searcher = new IndexSearcher(reader);
        searcher.setSimilarity(new BM25Similarity(1.2f, 0.75f));
        final QueryParser parser = new QueryParser("contents", analyzer);
        final StoredFields stored = searcher.storedFields();

        // the postings of each query: its distinct analyzed terms and their document frequencies
        final List<String> qids = new ArrayList<>(queries.keySet());
        final int n = qids.size();
        final String[] qs = new String[n];
        final int[] terms = new int[n];
        final long[] postings = new long[n];
        final long[] maxDf = new long[n];
        final Map<String, Integer> df = new LinkedHashMap<>();
        for (int i = 0; i < n; i++) {
          final String raw = queries.get(qids.get(i)).toLowerCase(Locale.ROOT);
          qs[i] = QueryParser.escape(raw);
          final Set<String> ts = tokens(analyzer, raw);
          terms[i] = ts.size();
          for (final String t : ts) {
            final int f = df.computeIfAbsent(t, x -> {
              try {
                return reader.docFreq(new Term("contents", x));
              } catch (final IOException e) {
                throw new RuntimeException(e);
              }
            });
            postings[i] += f;
            maxDf[i] = Math.max(maxDf[i], f);
          }
        }
        // check the counts against the engine: the 40 most frequent query terms and 40 others
        final List<String> byDf = new ArrayList<>(df.keySet());
        byDf.sort(Comparator.comparingInt((String t) -> -df.get(t)).thenComparing(t -> t));
        final List<String> sample = new ArrayList<>(byDf.subList(0, Math.min(40, byDf.size())));
        final List<String> rest = new ArrayList<>(byDf.subList(sample.size(), byDf.size()));
        java.util.Collections.shuffle(rest, new Random(7));
        sample.addAll(rest.subList(0, Math.min(40, rest.size())));
        int mismatches = 0;
        for (final String t : sample)
          try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM Doc WHERE SEARCH_INDEX('Doc[contents]', ?) = true", QueryParser.escape(t))) {
            final long got = ((Number) rs.next().getProperty("n")).longValue();
            if (got != df.get(t)) {
              mismatches++;
              System.out.println("df mismatch " + an + " " + docs.size() + " '" + t + "': engine " + got + ", Lucene " + df.get(t));
            }
          }

        final double[][] am = new double[n][PASSES], lm = new double[n][PASSES];
        final double[] overlap = new double[n];
        for (int p = -WARM; p < PASSES; p++)
          for (int i = 0; i < n; i++) {
            long t0 = System.nanoTime();
            final List<String> a = new ArrayList<>(K);
            try (ResultSet rs = db.query("sql", SQL, qs[i])) {
              while (rs.hasNext()) {
                final Result r = rs.next();
                a.add(r.getProperty("did"));
              }
            }
            final long t1 = System.nanoTime();
            final TopDocs td = searcher.search(parser.parse(qs[i]), K);
            final List<String> l = new ArrayList<>(K);
            for (final ScoreDoc sd : td.scoreDocs)
              l.add(stored.document(sd.doc).get("did"));
            final long t2 = System.nanoTime();
            if (p >= 0) {
              am[i][p] = (t1 - t0) / 1e6;
              lm[i][p] = (t2 - t1) / 1e6;
            }
            if (p == 0) {
              final Set<String> both = new HashSet<>(a);
              both.retainAll(l);
              overlap[i] = l.isEmpty() ? 1.0 : (double) both.size() / Math.max(a.size(), l.size());
            }
          }

        final double[] aAll = Arrays.stream(am).flatMapToDouble(Arrays::stream).sorted().toArray();
        final double[] lAll = Arrays.stream(lm).flatMapToDouble(Arrays::stream).sorted().toArray();
        final double[] aMed = new double[n], lMed = new double[n];
        for (int i = 0; i < n; i++) {
          aMed[i] = median(am[i]);
          lMed[i] = median(lm[i]);
          tsv.printf(Locale.ROOT, "%s\t%d\t%s\t%d\t%d\t%d\t%.4f\t%.4f\t%.2f%n", an, docs.size(), qids.get(i), terms[i], postings[i], maxDf[i], aMed[i],
              lMed[i], overlap[i]);
        }
        // least squares of the engine's per-query median time against the postings
        final double mx = Arrays.stream(postings).average().orElse(0), my = Arrays.stream(aMed).average().orElse(0);
        double sxy = 0, sxx = 0, syy = 0;
        for (int i = 0; i < n; i++) {
          sxy += (postings[i] - mx) * (aMed[i] - my);
          sxx += (postings[i] - mx) * (postings[i] - mx);
          syy += (aMed[i] - my) * (aMed[i] - my);
        }
        final double slope = sxy / sxx;
        final long[] ps = postings.clone();
        Arrays.sort(ps);
        final Cell c = new Cell(an, docs.size(), buckets, n, Arrays.stream(terms).average().orElse(0), ps[(int) Math.ceil(0.5 * n) - 1], mx,
            pct(aAll, 0.50), pct(aAll, 0.99), pct(lAll, 0.50), pct(lAll, 0.99), slope * 1e6, my - slope * mx, sxy / Math.sqrt(sxx * syy),
            Arrays.stream(overlap).average().orElse(0), sample.size(), mismatches);
        System.out.printf(Locale.ROOT, "done %s %d docs: arcade p50 %.2f ms, lucene p50 %.3f ms, postings p50 %d, terms mean %.1f%n", an, docs.size(),
            c.arcadeP50, c.luceneP50, c.postingsP50, c.termsMean);
        System.out.flush();
        return c;
      } finally {
        fsDir.close();
        analyzer.close();
      }
    } finally {
      deleteTree(dir);
      deleteTree(ldir);
    }
  }

  static Set<String> tokens(final Analyzer analyzer, final String text) throws IOException {
    final Set<String> out = new LinkedHashSet<>();
    try (TokenStream ts = analyzer.tokenStream("contents", text)) {
      final CharTermAttribute term = ts.addAttribute(CharTermAttribute.class);
      ts.reset();
      while (ts.incrementToken())
        out.add(term.toString());
      ts.end();
    }
    return out;
  }

  /** corpus.jsonl: one text per document, title and text joined by a space. */
  static List<String[]> corpus(final Path ds) throws IOException {
    final List<String[]> out = new ArrayList<>();
    try (BufferedReader br = Files.newBufferedReader(ds.resolve("corpus.jsonl"), StandardCharsets.UTF_8)) {
      for (String line; (line = br.readLine()) != null; ) {
        if (line.isBlank())
          continue;
        final JSONObject o = new JSONObject(line);
        final String title = o.getString("title", ""), text = o.getString("text", "");
        out.add(new String[] { o.getString("_id"), title.isEmpty() ? text : title + " " + text });
      }
    }
    return out;
  }

  /** The queries named in qrels/test.tsv, in the order they first appear there. */
  static Map<String, String> testQueries(final Path ds) throws IOException {
    final Map<String, String> all = new LinkedHashMap<>();
    try (BufferedReader br = Files.newBufferedReader(ds.resolve("queries.jsonl"), StandardCharsets.UTF_8)) {
      for (String line; (line = br.readLine()) != null; )
        if (!line.isBlank()) {
          final JSONObject o = new JSONObject(line);
          all.put(o.getString("_id"), o.getString("text"));
        }
    }
    final Map<String, String> out = new LinkedHashMap<>();
    try (BufferedReader br = Files.newBufferedReader(ds.resolve("qrels").resolve("test.tsv"), StandardCharsets.UTF_8)) {
      br.readLine(); // header
      for (String line; (line = br.readLine()) != null; )
        if (!line.isBlank()) {
          final String q = line.split("\t")[0];
          out.putIfAbsent(q, all.get(q));
        }
    }
    return out;
  }

  static double median(final double[] v) {
    final double[] s = v.clone();
    Arrays.sort(s);
    return s.length % 2 == 1 ? s[s.length / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
  }

  /** Nearest rank: index ceil(p n) - 1 of the sorted samples. */
  static double pct(final double[] sorted, final double p) {
    return sorted[Math.max(0, (int) Math.ceil(p * sorted.length) - 1)];
  }

  static void deleteTree(final Path p) throws IOException {
    if (!Files.exists(p))
      return;
    try (Stream<Path> s = Files.walk(p)) {
      for (final Path f : s.sorted(Comparator.reverseOrder()).toList())
        Files.delete(f);
    }
  }
}
