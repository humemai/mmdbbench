// REMOVE WHEN: the fulltext-measure-20261107 study is reported or dropped. WRITTEN 2026-11-07, NOT COMPILED, NOT RUN.
// Group g (dialect equivalence): the same text query on the same corpus through ArcadeDB SQL (SEARCH_INDEX ordered by $score) and through Cypher (CALL db.index.fulltext.queryNodes), embedded. The PostgreSQL-wire surfaces are run by pg_client.py against a server on the same database (run_all.sh g).
//   Dialect build <workDir> <dsDir> <dsName> <docLimit>            builds <workDir>/dialect-<ds> (VERTEX type Doc: Cypher needs nodes), std analyzer
//   Dialect run   <workDir> <dsDir> <dsName> <outDir> <nQueries>   writes <outDir>/queries-<ds>.tsv (the exact query strings, also read by pg_client.py), <outDir>/runs/sql-<ds>.tsv and cypher-<ds>.tsv, probe rows
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class Dialect {
  static final String SQL = "SELECT did, $score AS s FROM Doc WHERE SEARCH_INDEX('Doc[contents]', ?) = true ORDER BY $score DESC LIMIT 10";
  static final String CYPHER = "CALL db.index.fulltext.queryNodes($idx, $q) YIELD node, score RETURN node.did AS did, score ORDER BY score DESC LIMIT 10";

  static void exec(final Database db, final String sql) {
    try (ResultSet ignored = db.command("sql", sql)) {
      // summary row not needed
    }
  }

  static void build(final String[] a) throws Exception {
    final Path work = Path.of(a[1]), dsDir = Path.of(a[2]);
    final String ds = a[3];
    final int docLimit = Integer.parseInt(a[4]);
    final Path dbp = work.resolve("dialect-" + ds);
    Common.deleteTree(dbp);
    final List<String[]> docs = Common.corpus(dsDir, docLimit);
    try (DatabaseFactory f = new DatabaseFactory(dbp.toString())) {
      final Database db = f.create();
      exec(db, "CREATE VERTEX TYPE Doc");
      exec(db, "CREATE PROPERTY Doc.did STRING");
      exec(db, "CREATE PROPERTY Doc.contents STRING");
      exec(db, "CREATE INDEX ON Doc (contents) FULL_TEXT METADATA {\"analyzer\": \"" + Common.arcadeAnalyzerClass("std") + "\"}");
      for (int s = 0; s < docs.size(); s += 1000) {
        db.begin();
        for (int i = s; i < Math.min(docs.size(), s + 1000); i++) {
          final MutableVertex v = db.newVertex("Doc");
          v.set("did", docs.get(i)[0]);
          v.set("contents", docs.get(i)[1]);
          v.save();
        }
        db.commit();
      }
      db.close();
    }
    System.out.println("built " + dbp + " docs=" + docs.size());
  }

  static String probe(final Database db, final String lang, final String q, final Map<String, Object> params) {
    try (ResultSet rs = db.query(lang, q, params)) {
      int n = 0;
      String cols = "";
      while (rs.hasNext()) {
        final Result r = rs.next();
        if (n++ == 0)
          cols = String.valueOf(r.getPropertyNames());
      }
      return "OK rows=" + n + " columns=" + cols;
    } catch (final RuntimeException e) {
      final String m = String.valueOf(e.getMessage()).replace('\n', ' ');
      return "ERROR " + e.getClass().getSimpleName() + ": " + m.substring(0, Math.min(300, m.length()));
    }
  }

  static void run(final String[] a) throws Exception {
    final Path work = Path.of(a[1]), dsDir = Path.of(a[2]), out = Path.of(a[4]);
    final String ds = a[3];
    final int nq = Integer.parseInt(a[5]);
    Files.createDirectories(out.resolve("runs"));
    final Path rows = out.resolve("rows.jsonl");
    final Map<String, Map<String, Integer>> qrels = Common.qrels(dsDir);
    final Map<String, String> queries = Common.queries(dsDir, qrels, nq);
    try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(out.resolve("queries-" + ds + ".tsv"), StandardCharsets.UTF_8))) {
      for (final Map.Entry<String, String> e : queries.entrySet())
        w.println(e.getKey() + "\t" + Common.queryString(e.getValue()).replace('\t', ' ').replace('\n', ' '));
    }
    try (DatabaseFactory f = new DatabaseFactory(work.resolve("dialect-" + ds).toString())) {
      final Database db = f.open();
      final Map<String, List<String[]>> sqlRun = new LinkedHashMap<>(), cyRun = new LinkedHashMap<>();
      int sqlErr = 0, cyErr = 0;
      String cyCols = "";
      for (final String qid : queries.keySet()) {
        final String qs = Common.queryString(queries.get(qid)).replace('\t', ' ').replace('\n', ' ');
        final List<String[]> s = new ArrayList<>(), c = new ArrayList<>();
        try (ResultSet rs = db.query("sql", SQL, qs)) {
          while (rs.hasNext()) {
            final Result r = rs.next();
            final String id = r.getProperty("did");
            final Number sc = r.getProperty("s");
            s.add(new String[] { id, Double.toString(sc.doubleValue()) });
          }
        } catch (final RuntimeException e) {
          sqlErr++;
        }
        try (ResultSet rs = db.query("opencypher", CYPHER, Map.of("idx", Common.INDEX, "q", qs))) {
          while (rs.hasNext()) {
            final Result r = rs.next();
            if (cyCols.isEmpty())
              cyCols = String.valueOf(r.getPropertyNames());
            final String id = r.getProperty("did");
            final Number sc = r.getProperty("score");
            c.add(new String[] { id, Double.toString(sc.doubleValue()) });
          }
        } catch (final RuntimeException e) {
          cyErr++;
          if (cyErr == 1)
            System.out.println("cypher error on " + qid + ": " + e);
        }
        sqlRun.put(qid, s);
        cyRun.put(qid, c);
      }
      Common.writeRun(out.resolve("runs").resolve("sql-" + ds + ".tsv"), sqlRun);
      Common.writeRun(out.resolve("runs").resolve("cypher-" + ds + ".tsv"), cyRun);
      Common.emit(rows, Common.row("part", "g-embedded", "dataset", ds, "queries", queries.size(), "sql_errors", sqlErr, "cypher_errors", cyErr, "cypher_columns", cyCols));
      // the procedure signature probes: what the 3-argument form accepts and what it refuses (compare with Neo4j, README section 7)
      final String base = "CALL db.index.fulltext.queryNodes($idx, $q";
      final String tail = ") YIELD node, score RETURN node.did AS did, score";
      final Map<String, Object> p = Map.of("idx", Common.INDEX, "q", "alpha");
      final String[][] probes = {
          { "two-arg", base + tail },
          { "options-limit", base + ", {limit: 5}" + tail },
          { "options-skip-limit", base + ", {skip: 1, limit: 5}" + tail },
          { "options-analyzer", base + ", {analyzer: 'standard'}" + tail },
          { "options-eventually_consistent", base + ", {eventually_consistent: true}" + tail },
          { "options-where", base + ", {limit: 5, where: {did: 'x'}}" + tail },
          { "yield-node-only", base + ") YIELD node RETURN node.did AS did" },
          { "lower-case-name", "CALL db.index.fulltext.querynodes($idx, $q) YIELD node, score RETURN node.did AS did, score" },
          { "neo4j-style-index-name", "CALL db.index.fulltext.queryNodes('Doc', $q) YIELD node, score RETURN node.did AS did, score" },
          { "cypher25-SEARCH-clause", "MATCH (n:Doc) SEARCH n IN (FULLTEXT INDEX `Doc[contents]` FOR $q LIMIT 5) SCORE AS s RETURN n.did AS did, s" } };
      for (final String[] pr : probes)
        Common.emit(rows, Common.row("part", "g-probe", "dataset", ds, "probe", pr[0], "statement", pr[1], "result", probe(db, "opencypher", pr[1], p)));
      db.close();
    }
  }

  public static void main(final String[] a) throws Exception {
    switch (a.length == 0 ? "" : a[0]) {
      case "build" -> build(a);
      case "run" -> run(a);
      default -> {
        System.err.println("usage: Dialect build|run ... (see the header of Dialect.java)");
        System.exit(2);
      }
    }
    System.exit(0);
  }
}
