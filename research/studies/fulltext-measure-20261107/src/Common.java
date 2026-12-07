// REMOVE WHEN: the fulltext-measure-20261107 study (README.md in the parent folder) is reported or dropped. WRITTEN 2026-11-07, NOT COMPILED, NOT RUN (the designing agent was barred from running Java).
// Shared helpers: BEIR loader (corpus.jsonl, queries.jsonl, qrels/test.tsv), the metrics (nDCG@k and recall@k as pytrec_eval / trec_eval define them), their self test,
// percentiles, jsonl rows, analyzer factory, query-string rule, directory helpers. `java Common selftest` runs the metric unit check (exit 1 on a failure).
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.lucene.analysis.Analyzer;
import org.apache.lucene.analysis.en.EnglishAnalyzer;
import org.apache.lucene.analysis.standard.StandardAnalyzer;
import org.apache.lucene.queryparser.classic.QueryParser;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Stream;

public final class Common {
  static final ObjectMapper MAPPER = new ObjectMapper();
  static final String TYPE = "Doc";
  static final String INDEX = "Doc[contents]";

  private Common() {
  }

  // ---------------------------------------------------------------- BEIR loader

  /** Documents in file order: {id, title + " " + text} (one field for every engine; an empty title adds nothing). limit <= 0 = all. */
  static List<String[]> corpus(final Path dsDir, final int limit) throws IOException {
    final List<String[]> out = new ArrayList<>();
    try (BufferedReader br = Files.newBufferedReader(dsDir.resolve("corpus.jsonl"), StandardCharsets.UTF_8)) {
      String line;
      while ((line = br.readLine()) != null && (limit <= 0 || out.size() < limit)) {
        if (line.isBlank())
          continue;
        final JsonNode n = MAPPER.readTree(line);
        final String title = n.path("title").asText("");
        final String text = n.path("text").asText("");
        out.add(new String[] { n.get("_id").asText(), title.isEmpty() ? text : title + " " + text });
      }
    }
    return out;
  }

  /** qrels/test.tsv: header line, then query-id, corpus-id, score (tab separated). Returns query-id -> doc-id -> graded relevance (0 kept: a judged non-relevant doc). */
  static Map<String, Map<String, Integer>> qrels(final Path dsDir) throws IOException {
    final Map<String, Map<String, Integer>> q = new LinkedHashMap<>();
    try (BufferedReader br = Files.newBufferedReader(dsDir.resolve("qrels").resolve("test.tsv"), StandardCharsets.UTF_8)) {
      String line = br.readLine(); // header
      if (line != null && !line.startsWith("query-id"))
        throw new IOException("qrels/test.tsv: unexpected header " + line);
      while ((line = br.readLine()) != null) {
        if (line.isBlank())
          continue;
        final String[] p = line.split("\t");
        q.computeIfAbsent(p[0], k -> new LinkedHashMap<>()).put(p[1], Integer.parseInt(p[2].trim()));
      }
    }
    return q;
  }

  /** The test queries: those of queries.jsonl that have qrels in the test split, in queries.jsonl order. maxQ <= 0 = all. */
  static LinkedHashMap<String, String> queries(final Path dsDir, final Map<String, Map<String, Integer>> qrels, final int maxQ) throws IOException {
    final LinkedHashMap<String, String> out = new LinkedHashMap<>();
    try (BufferedReader br = Files.newBufferedReader(dsDir.resolve("queries.jsonl"), StandardCharsets.UTF_8)) {
      String line;
      while ((line = br.readLine()) != null && (maxQ <= 0 || out.size() < maxQ)) {
        if (line.isBlank())
          continue;
        final JsonNode n = MAPPER.readTree(line);
        final String id = n.get("_id").asText();
        if (qrels.containsKey(id))
          out.put(id, n.get("text").asText());
      }
    }
    return out;
  }

  // ---------------------------------------------------------------- metrics (trec_eval / pytrec_eval definitions, README section 3)

  /** trec_eval order: score descending, ties broken by document id DESCENDING (string compare). */
  static List<String> trecOrder(final Map<String, Double> scores) {
    final List<Map.Entry<String, Double>> es = new ArrayList<>(scores.entrySet());
    es.sort(Comparator.<Map.Entry<String, Double>, Double>comparing(Map.Entry::getValue).reversed().thenComparing(Map.Entry::getKey, Comparator.reverseOrder()));
    final List<String> out = new ArrayList<>(es.size());
    for (final Map.Entry<String, Double> e : es)
      out.add(e.getKey());
    return out;
  }

  /** nDCG@k: gain = the graded label itself (linear, not 2^g - 1), discount 1 / log2(rank + 1) with rank from 1, only labels > 0 count, ideal = positive labels sorted descending. */
  static double ndcgAt(final List<String> order, final Map<String, Integer> rel, final int k) {
    double dcg = 0;
    for (int i = 0; i < Math.min(k, order.size()); i++) {
      final int g = rel.getOrDefault(order.get(i), 0);
      if (g > 0)
        dcg += g / log2(i + 2);
    }
    final List<Integer> ideal = new ArrayList<>();
    for (final int g : rel.values())
      if (g > 0)
        ideal.add(g);
    ideal.sort(Collections.reverseOrder());
    double idcg = 0;
    for (int i = 0; i < Math.min(k, ideal.size()); i++)
      idcg += ideal.get(i) / log2(i + 2);
    return idcg == 0 ? 0 : dcg / idcg;
  }

  /** recall@k = (relevant retrieved in the first k) / (all docs with label > 0). */
  static double recallAt(final List<String> order, final Map<String, Integer> rel, final int k) {
    int total = 0;
    for (final int g : rel.values())
      if (g > 0)
        total++;
    if (total == 0)
      return 0;
    int hit = 0;
    for (int i = 0; i < Math.min(k, order.size()); i++)
      if (rel.getOrDefault(order.get(i), 0) > 0)
        hit++;
    return (double) hit / total;
  }

  static double log2(final double x) {
    return Math.log(x) / Math.log(2);
  }

  /** Mean over the queries that have at least one positive label (trec_eval skips the others). Returns {ndcg10, recall100, nEvaluated}. */
  static double[] evaluate(final Map<String, Map<String, Double>> run, final Map<String, Map<String, Integer>> qrels, final java.util.Set<String> qids) {
    double n = 0, r = 0;
    int cnt = 0;
    for (final String q : qids) {
      final Map<String, Integer> rel = qrels.get(q);
      if (rel == null || rel.values().stream().noneMatch(g -> g > 0))
        continue;
      final List<String> order = trecOrder(run.getOrDefault(q, Map.of()));
      n += ndcgAt(order, rel, 10);
      r += recallAt(order, rel, 100);
      cnt++;
    }
    return new double[] { cnt == 0 ? 0 : n / cnt, cnt == 0 ? 0 : r / cnt, cnt };
  }

  /** The unit check of the metric code on hand-made examples (expected values computed independently, README section 3). Returns the number of failures. */
  static int selfTest() {
    int bad = 0;
    // example 1: labels d1=1, d3=2; ranking d3, d4, d1, d5 -> DCG = 2/log2(2) + 0 + 1/log2(4) = 2.5; ideal = 2 + 1/log2(3); nDCG = 0.9502344167898356
    final Map<String, Integer> rel1 = new HashMap<>(Map.of("d1", 1, "d3", 2, "d9", 0));
    final Map<String, Double> run1 = new HashMap<>(Map.of("d3", 9.0, "d4", 8.0, "d1", 7.0, "d5", 6.0));
    bad += check("ndcg@10 example 1", ndcgAt(trecOrder(run1), rel1, 10), 0.9502344167898356, 1e-12);
    bad += check("recall@100 example 1", recallAt(trecOrder(run1), rel1, 100), 1.0, 1e-12);
    bad += check("ndcg@2 example 1 (cut works)", ndcgAt(trecOrder(run1), rel1, 2), 2.0 / (2 + 1 / log2(3)), 1e-12);
    // example 2: three relevant a, b, c; ranking x, a, y, b -> DCG = 1/log2(3) + 1/log2(5); ideal = 1 + 1/log2(3) + 1/log2(4); nDCG = 0.49818925746641285
    final Map<String, Integer> rel2 = new HashMap<>(Map.of("a", 1, "b", 1, "c", 1));
    final Map<String, Double> run2 = new HashMap<>(Map.of("x", 4.0, "a", 3.0, "y", 2.0, "b", 1.0));
    bad += check("ndcg@10 example 2", ndcgAt(trecOrder(run2), rel2, 10), 0.49818925746641285, 1e-12);
    bad += check("recall@3 example 2", recallAt(trecOrder(run2), rel2, 3), 1.0 / 3, 1e-12);
    bad += check("recall@4 example 2", recallAt(trecOrder(run2), rel2, 4), 2.0 / 3, 1e-12);
    // example 3: ties. scores a=1, b=1, c=0.5 -> trec_eval order b, a, c (equal scores: document id descending)
    final List<String> t = trecOrder(new HashMap<>(Map.of("a", 1.0, "b", 1.0, "c", 0.5)));
    if (!t.equals(List.of("b", "a", "c"))) {
      System.out.println("SELFTEST FAIL tie order " + t);
      bad++;
    }
    // example 4: no positive label -> the query is skipped by evaluate()
    final Map<String, Map<String, Integer>> q4 = new HashMap<>();
    q4.put("q1", rel1);
    q4.put("q2", new HashMap<>(Map.of("z", 0)));
    final Map<String, Map<String, Double>> r4 = new HashMap<>();
    r4.put("q1", run1);
    r4.put("q2", run2);
    final double[] ev = evaluate(r4, q4, q4.keySet());
    bad += check("evaluate skips unlabelled query (n)", ev[2], 1, 0);
    bad += check("evaluate mean ndcg", ev[0], 0.9502344167898356, 1e-12);
    // percentile rule (nearest rank): p50 of 1..10 = 5, p99 of 1..100 = 99
    final double[] s = new double[10];
    for (int i = 0; i < 10; i++)
      s[i] = i + 1;
    bad += check("p50 nearest rank", percentile(s, 0.50), 5, 0);
    final double[] h = new double[100];
    for (int i = 0; i < 100; i++)
      h[i] = i + 1;
    bad += check("p99 nearest rank", percentile(h, 0.99), 99, 0);
    System.out.println("SELFTEST " + (bad == 0 ? "OK" : "FAILED " + bad));
    return bad;
  }

  private static int check(final String what, final double got, final double want, final double tol) {
    if (Math.abs(got - want) <= tol)
      return 0;
    System.out.println("SELFTEST FAIL " + what + ": got " + got + " want " + want);
    return 1;
  }

  // ---------------------------------------------------------------- statistics, rows, files

  /** Nearest rank on a sorted array: index ceil(p * n) - 1. */
  static double percentile(final double[] sorted, final double p) {
    if (sorted.length == 0)
      return Double.NaN;
    final int i = (int) Math.ceil(p * sorted.length) - 1;
    return sorted[Math.max(0, Math.min(sorted.length - 1, i))];
  }

  static double[] sortedCopy(final double[] a) {
    final double[] c = Arrays.copyOf(a, a.length);
    Arrays.sort(c);
    return c;
  }

  static double mean(final double[] a) {
    double s = 0;
    for (final double v : a)
      s += v;
    return a.length == 0 ? Double.NaN : s / a.length;
  }

  /** One jsonl row from key, value pairs (insertion order kept). */
  static String row(final Object... kv) {
    final Map<String, Object> m = new LinkedHashMap<>();
    for (int i = 0; i < kv.length; i += 2)
      m.put((String) kv[i], kv[i + 1]);
    try {
      return MAPPER.writeValueAsString(m);
    } catch (final IOException e) {
      throw new IllegalStateException(e);
    }
  }

  static synchronized void emit(final Path file, final String jsonLine) throws IOException {
    System.out.println(jsonLine);
    Files.writeString(file, jsonLine + "\n", StandardOpenOption.CREATE, StandardOpenOption.APPEND);
  }

  static void writeRun(final Path file, final Map<String, List<String[]>> run) throws IOException {
    try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(file, StandardCharsets.UTF_8))) {
      for (final Map.Entry<String, List<String[]>> e : run.entrySet()) {
        int rank = 1;
        for (final String[] d : e.getValue())
          w.println(e.getKey() + "\t" + d[0] + "\t" + (rank++) + "\t" + d[1]);
      }
    }
  }

  static long dirBytes(final Path p) throws IOException {
    try (Stream<Path> s = Files.walk(p)) {
      long t = 0;
      for (final Path x : (Iterable<Path>) s::iterator)
        if (Files.isRegularFile(x))
          t += Files.size(x);
      return t;
    }
  }

  static void deleteTree(final Path p) throws IOException {
    if (!Files.exists(p))
      return;
    try (Stream<Path> s = Files.walk(p)) {
      final List<Path> all = new ArrayList<>();
      s.forEach(all::add);
      all.sort(Comparator.reverseOrder());
      for (final Path x : all)
        Files.delete(x);
    }
  }

  static long usedHeapAfterGc() {
    final Runtime rt = Runtime.getRuntime();
    for (int i = 0; i < 3; i++) {
      System.gc();
      try {
        Thread.sleep(150);
      } catch (final InterruptedException e) {
        Thread.currentThread().interrupt();
      }
    }
    return rt.totalMemory() - rt.freeMemory();
  }

  /** VmRSS or VmHWM of this process in kB from /proc/self/status, -1 when unavailable. */
  static long procKb(final String key) {
    try {
      for (final String l : Files.readAllLines(Path.of("/proc/self/status")))
        if (l.startsWith(key + ":"))
          return Long.parseLong(l.replaceAll("[^0-9]", ""));
    } catch (final IOException | RuntimeException e) {
      // fall through
    }
    return -1;
  }

  // ---------------------------------------------------------------- analyzers and query strings

  /** Analyzer names used by every arm. std = StandardAnalyzer, no stop words, no stemming. stop = the same with Lucene's 33 English stop words. en = EnglishAnalyzer (possessive, stop words, Porter stemmer). */
  static Analyzer luceneAnalyzer(final String name) {
    return switch (name) {
      case "std" -> new StandardAnalyzer();
      case "stop" -> new StandardAnalyzer(EnglishAnalyzer.ENGLISH_STOP_WORDS_SET);
      case "en" -> new EnglishAnalyzer();
      default -> throw new IllegalArgumentException("analyzer " + name);
    };
  }

  /** The class name written into the ArcadeDB index METADATA for the same analyzer. */
  static String arcadeAnalyzerClass(final String name) {
    return switch (name) {
      case "std" -> "org.apache.lucene.analysis.standard.StandardAnalyzer";
      case "stop" -> "com.arcadedb.index.fulltext.StandardEnglishStopWordsAnalyzer";
      case "en" -> "org.apache.lucene.analysis.en.EnglishAnalyzer";
      default -> throw new IllegalArgumentException("analyzer " + name);
    };
  }

  /** The query text handed to ArcadeDB SEARCH_INDEX and to the Lucene QueryParser: lower case, Lucene special characters escaped, default operator OR. The same string on both sides. */
  static String queryString(final String raw) {
    return QueryParser.escape(raw.toLowerCase(Locale.ROOT));
  }

  public static void main(final String[] a) {
    if (a.length > 0 && a[0].equals("selftest"))
      System.exit(selfTest() == 0 ? 0 : 1);
    System.err.println("usage: Common selftest");
    System.exit(2);
  }
}
