// Verification of ArcadeData/arcadedb#10863 (follow-up of #10678) closed by lvca's PR #10916 (merge b0d894056755380867a0ef0c580b36d20e59c7b7, 2026-10-29), written 2026-11-01.
// Built from repros/verify-10894-20261029/Verify10894.java (same helpers) and the cases of the PR's own test Issue10863CypherIndexDdlFollowUpsTest, driven through the embedded engine API.
// Claims (PR body ledger): W  CREATE VECTOR INDEX ... WITH [n.a, n.b] is accepted and builds the same index (node and relationship patterns), SEARCH ... WHERE filters on the declared properties (and on undeclared ones);
//   D  a vector index without vector.dimensions takes the dimension from the first vector the property already holds (non-vector values skipped, other-length vectors left out, SHOW INDEXES lists the dimension, its statement recreates the index);
//   N  with no vector in the data the statement is refused naming that the property holds no vector, nothing left behind (mode parent/merge); on a later main #10992 (#10915) creates the index unsized instead (mode main: INFO only);
//   A  fulltext.analyzer: 'standard' maps to the English-stop-word analyzer (drops 'the', the default analyzer keeps it, SHOW INDEXES round trip).
// Usage: Verify10863 DBDIR MODE   (MODE = parent | merge | main). Every engine error is printed (root cause class + first line); nothing is thrown out of main. No timings.
// Output lines: "CHECK ok|FAIL [ID] text: detail", "NOTE [ID] ...", "RESULT fails=N java=... engine=...". The ID is what make_comment.py groups on.
import com.arcadedb.database.*;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

public class Verify10863 {
  static int fails = 0;
  static Database db;
  static String mode;

  interface Section { void run() throws Exception; }

  static String first(String m) { return String.valueOf(m).split("\n")[0]; }

  static Throwable root(Throwable t) {
    while (t.getCause() != null && t.getCause() != t) t = t.getCause();
    return t;
  }

  static String err(Throwable e) {
    final Throwable r = root(e);
    return r.getClass().getSimpleName() + ": " + first(r.getMessage()) + (r == e ? "" : " [top " + e.getClass().getSimpleName() + "]");
  }

  static void check(String id, String what, boolean ok, String detail) {
    if (!ok) fails++;
    System.out.println("CHECK " + (ok ? "ok  " : "FAIL") + " [" + id + "] " + what + ": " + detail);
  }

  static void info(String id, String text) { System.out.println("NOTE [" + id + "] " + text); }

  static void section(String name, Section s) {
    try { s.run(); } catch (Throwable t) { fails++; System.out.println("CHECK FAIL [" + name + "] section aborted: " + err(t)); }
  }

  static void cy(String cypher) {
    try (ResultSet rs = db.command("opencypher", cypher)) { while (rs.hasNext()) rs.next(); }
  }

  /** Root cause the statement is refused with, or null when it was accepted. */
  static Throwable refusal(String cypher) {
    try { cy(cypher); } catch (Throwable t) { return root(t); }
    return null;
  }

  static List<String> ids(String cypher, Object... params) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", cypher, params)) {
      while (rs.hasNext()) {
        final Object o = rs.next().getProperty("id");
        out.add(String.valueOf(o));
      }
    }
    return out;
  }

  static List<String> nearest(String index, int k, List<Double> vector) {
    return ids("CALL db.index.vector.queryNodes($index, $k, $vector) YIELD node, score RETURN node.id AS id ORDER BY score DESC", "index", index, "k", k, "vector", vector);
  }

  static List<String> fulltext(String index, String query) {
    return ids("CALL db.index.fulltext.queryNodes($index, $query) YIELD node RETURN node.id AS id", "index", index, "query", query);
  }

  static LSMVectorIndex vindex(String name) {
    final TypeIndex ti = (TypeIndex) db.getSchema().getIndexByName(name);
    for (final IndexInternal b : ti.getIndexesOnBuckets()) if (b instanceof LSMVectorIndex v) return v;
    throw new IllegalStateException("no LSM_VECTOR bucket index behind " + name);
  }

  static String show(String name, String col) {
    try (ResultSet rs = db.query("opencypher", "SHOW INDEXES YIELD * WHERE name = $name", "name", name)) {
      final Object o = rs.next().getProperty(col);
      return String.valueOf(o);
    }
  }

  /** Runs the DDL; on a refusal prints the full message (the "before" evidence on the parent) and returns false. */
  static boolean create(String id, String what, String ddl) {
    final Throwable r = refusal(ddl);
    if (r == null) return true;
    check(id, what + " accepted", false, "REFUSED with " + root(r).getClass().getSimpleName() + ": " + first(r.getMessage()));
    info(id, "statement was: " + ddl);
    return false;
  }

  /** The check cannot run because the index it needs was refused above; counted as a FAIL so that every ID is always reported. */
  static void skipped(String id, String what) { check(id, what, false, "not run, the index was not created"); }

  static final List<Double> V100 = List.of(1.0, 0.0, 0.0), V010 = List.of(0.0, 1.0, 0.0);

  public static void main(String[] a) {
    final String dir = a[0];
    mode = a.length > 1 ? a[1] : "merge";
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database d = f.create()) {
        db = d;

        // ---------- W: WITH [...] filtering properties ----------
        section("W", () -> {
          cy("CREATE (:WDoc {id: 'a', lang: 'en', year: 2020, e: [1.0, 0.0]})");
          cy("CREATE (:WDoc {id: 'b', lang: 'fr', year: 2021, e: [0.99, 0.01]})");
          cy("CREATE (:WDoc {id: 'c', lang: 'en', year: 2022, e: [0.0, 1.0]})");
          final boolean made = create("W1", "node index WITH [n.lang, n.year]", "CREATE VECTOR INDEX w1 FOR (n:WDoc) ON n.e WITH [n.lang, n.year] OPTIONS {indexConfig: {`vector.dimensions`: 2}}");
          if (made) {
            final TypeIndex ti = (TypeIndex) db.getSchema().getIndexByName("w1");
            final List<String> props = new ArrayList<>(ti.getPropertyNames());
            final int dims = vindex("w1").getDimensions();
            check("W1", "node index WITH [n.lang, n.year] accepted, the index is on the vector property alone", props.equals(List.of("e")) && dims == 2, "properties " + props + ", dimensions " + dims);
          }
          try {
            final List<String> en = ids("MATCH (d:WDoc) SEARCH d IN (VECTOR INDEX w1 FOR [1.0, 0.0] WHERE d.lang = 'en' LIMIT 2) SCORE AS s RETURN d.id AS id ORDER BY s DESC");
            check("W2", "SEARCH ... WHERE d.lang = 'en' on the WITH index", en.equals(List.of("a", "c")), "rows " + en + " (want [a, c])");
            final List<String> yr = ids("MATCH (d:WDoc) SEARCH d IN (VECTOR INDEX w1 FOR [1.0, 0.0] WHERE d.year > 2020 LIMIT 1) RETURN d.id AS id");
            check("W3", "SEARCH ... WHERE d.year > 2020 LIMIT 1 on the WITH index", yr.equals(List.of("b")), "rows " + yr + " (want [b])");
          } catch (Throwable e) {
            check("W2", "SEARCH ... WHERE on the WITH index", false, "THREW " + err(e));
            check("W3", "SEARCH ... WHERE on the WITH index", false, "THREW " + err(e));
          }
          // control that does not depend on the fix: the same SEARCH on an index declared WITHOUT the properties (the PR: SEARCH filters on the record, so any property works)
          cy("CREATE (:WDoc2 {id: 'a', lang: 'en', year: 2020, e: [1.0, 0.0]})");
          cy("CREATE (:WDoc2 {id: 'b', lang: 'fr', year: 2021, e: [0.99, 0.01]})");
          cy("CREATE (:WDoc2 {id: 'c', lang: 'en', year: 2022, e: [0.0, 1.0]})");
          if (create("W4", "control: index without WITH", "CREATE VECTOR INDEX w4 FOR (n:WDoc2) ON n.e OPTIONS {indexConfig: {`vector.dimensions`: 2}}")) {
            try {
              final List<String> en = ids("MATCH (d:WDoc2) SEARCH d IN (VECTOR INDEX w4 FOR [1.0, 0.0] WHERE d.lang = 'en' LIMIT 2) SCORE AS s RETURN d.id AS id ORDER BY s DESC");
              check("W4", "control: SEARCH ... WHERE d.lang = 'en' on an index declared without WITH", en.equals(List.of("a", "c")), "rows " + en + " (want [a, c])");
            } catch (Throwable e) { check("W4", "control: SEARCH ... WHERE on an index without WITH", false, "THREW " + err(e)); }
          }
          if (create("W5", "relationship index WITH [r.kind]", "CREATE VECTOR INDEX rv FOR ()-[r:REL]-() ON r.e WITH [r.kind] OPTIONS {indexConfig: {`vector.dimensions`: 2}}")) {
            final String n = db.getSchema().getType("REL").getPolymorphicIndexByProperties("e").getName();
            check("W5", "relationship index WITH [r.kind] accepted, REL carries it", "rv".equals(n), "index on REL.e is " + n);
          }
        });

        // ---------- D: dimensions from the data ----------
        section("D", () -> {
          cy("CREATE (:DL {id: 'none'})");
          cy("CREATE (:DL {id: 'a', e: [1.0, 0.0, 0.0]})");
          cy("CREATE (:DL {id: 'b', e: [0.0, 1.0, 0.0]})");
          if (create("D1", "no OPTIONS, no dimensions", "CREATE VECTOR INDEX d1 FOR (n:DL) ON n.e")) {
            final int dims = vindex("d1").getDimensions();
            final String sim = String.valueOf(vindex("d1").getSimilarityFunction());
            check("D1", "dimension taken from the first vector, similarity COSINE", dims == 3 && sim.contains("COSINE"), "dimensions " + dims + ", similarity " + sim);
            try {
              final List<String> n = nearest("d1", 1, V010);
              check("D2", "queryNodes on the inferred index finds the nearest vector", n.equals(List.of("b")), "rows " + n + " (want [b])");
            } catch (Throwable e) { check("D2", "queryNodes on the inferred index", false, "THREW " + err(e)); }
            try {
              final String s1 = show("d1", "createStatement");
              info("D3", "SHOW INDEXES createStatement of d1: " + s1);
              final boolean named = s1.contains("`vector.dimensions`: 3");
              cy("DROP INDEX d1");
              cy(s1);
              final String s2 = show("d1", "createStatement");
              check("D3", "createStatement names the dimension and round-trips (DROP, run it, SHOW again)", named && s1.equals(s2), "names dimension " + named + ", " + (s1.equals(s2) ? "identical" : "second: " + s2));
            } catch (Throwable e) { check("D3", "createStatement round trip", false, "THREW " + err(e)); }
          } else {
            skipped("D2", "queryNodes on the inferred index finds the nearest vector");
            skipped("D3", "createStatement names the dimension and round-trips (DROP, run it, SHOW again)");
          }
          // values that are no vector come before the first vector: a scalar, a string, a list of strings, an empty list
          cy("CREATE (:DS {id: 'n', e: 5})");
          cy("CREATE (:DS {id: 's', e: '[1.0, 2.0]'})");
          cy("CREATE (:DS {id: 'l', e: ['x', 'y']})");
          cy("CREATE (:DS {id: 'z', e: []})");
          cy("CREATE (:DS {id: 'a', e: [1.0, 0.0, 0.0, 0.0]})");
          if (create("D4", "non-vector values before the first vector", "CREATE VECTOR INDEX d4 FOR (n:DS) ON n.e")) {
            final int dims = vindex("d4").getDimensions();
            check("D4", "scalar, string, list of strings and empty list are skipped, dimension 4", dims == 4, "dimensions " + dims);
          }
          cy("CREATE (:DO {id: 'a', e: [1.0, 0.0]})");
          if (create("D5", "OPTIONS without dimensions", "CREATE VECTOR INDEX d5 FOR (n:DO) ON n.e OPTIONS {indexConfig: {`vector.similarity_function`: 'euclidean'}}")) {
            final int dims = vindex("d5").getDimensions();
            final String sim = String.valueOf(vindex("d5").getSimilarityFunction());
            check("D5", "OPTIONS (similarity euclidean) without dimensions: dimension from the data", dims == 2 && sim.contains("EUCLIDEAN"), "dimensions " + dims + ", similarity " + sim);
          }
          cy("CREATE (:DM {id: 'a', e: [1.0, 0.0, 0.0]})");
          cy("CREATE (:DM {id: 'b', e: [0.0, 1.0]})");
          if (create("D6", "records of mixed vector length", "CREATE VECTOR INDEX d6 FOR (n:DM) ON n.e")) {
            final int dims = vindex("d6").getDimensions();
            try {
              final List<String> n = nearest("d6", 2, V100);
              check("D6", "first vector decides (3), the 2-d record is left out of the index", dims == 3 && n.equals(List.of("a")), "dimensions " + dims + ", rows " + n + " (want [a])");
            } catch (Throwable e) { check("D6", "mixed length search", false, "dimensions " + dims + ", THREW " + err(e)); }
          }
          // not a pass/fail claim of ours: the PR says the scan is polymorphic
          try {
            db.command("sql", "CREATE VERTEX TYPE DPP");
            db.command("sql", "CREATE VERTEX TYPE DPQ EXTENDS DPP");
            cy("CREATE (:DPQ {id: 'q', e: [1.0, 0.0]})");
            final Throwable r = refusal("CREATE VECTOR INDEX dp FOR (n:DPP) ON n.e");
            info("D7", "index on the parent type DPP, vector held by its subtype DPQ: " + (r == null ? "accepted, dimensions " + vindex("dp").getDimensions() : "REFUSED " + root(r).getClass().getSimpleName() + ": " + first(root(r).getMessage())));
          } catch (Throwable e) { info("D7", "polymorphic probe THREW " + err(e)); }
        });

        // ---------- N: no vector in the data ----------
        section("N", () -> {
          cy("CREATE (:DN {id: 'a', other: 1})");
          final Throwable r = refusal("CREATE VECTOR INDEX dn FOR (n:DN) ON n.e");
          if (mode.equals("main")) {
            // main carries #10992 (#10915): schema before data is accepted, the index fixes its size on the first vector
            String after = "";
            if (r == null) {
              try { cy("CREATE (:DN {id: 'b', e: [1.0, 0.0]})"); after = "; after writing a 2-d vector: dimensions " + vindex("dn").getDimensions(); } catch (Throwable e) { after = "; writing a vector THREW " + err(e); }
            }
            info("N1", "no vector yet (main, after #10992/#10915): " + (r == null ? "accepted" + after : "REFUSED " + root(r).getClass().getSimpleName() + ": " + first(root(r).getMessage())));
            return;
          }
          final String msg = r == null ? "" : String.valueOf(r.getMessage());
          final boolean clean = !db.getSchema().existsIndex("dn") && !(db.getSchema().existsType("DN") && db.getSchema().getType("DN").existsProperty("e"));
          if (r != null) info("N1", "full message: " + r.getClass().getName() + ": " + msg.replace('\n', ' ').replace("\r", ""));
          check("N1", "label holding no vector: refused naming vector.dimensions and 'no vector', nothing left behind",
              r != null && msg.contains("vector.dimensions") && msg.contains("no vector") && clean,
              r == null ? "NOT refused (statement accepted)" : "refused with " + r.getClass().getSimpleName() + ": " + first(msg) + (clean ? "" : " (index or property left behind)"));
        });

        // ---------- A: fulltext.analyzer 'standard' ----------
        section("A", () -> {
          final boolean made = create("A1", "FULLTEXT INDEX with fulltext.analyzer 'standard'", "CREATE FULLTEXT INDEX f FOR (n:ADoc) ON EACH [n.text] OPTIONS {indexConfig: {`fulltext.analyzer`: 'standard'}}");
          cy("CREATE FULLTEXT INDEX g FOR (n:ANote) ON EACH [n.text]");
          cy("CREATE (:ADoc {id: 'a', text: 'The Quick fox'}), (:ANote {id: 'a', text: 'The Quick fox'})");
          if (!made) {
            skipped("A2", "'the' is a stop word for 'standard' and a term for the default analyzer");
            skipped("A3", "the listed statement runs as it is, same statement, 'the' still dropped");
            return;
          }
          final String stmt = show("f", "createStatement");
          info("A1", "SHOW INDEXES createStatement of f: " + stmt);
          check("A1", "'standard' accepted and listed back by SHOW INDEXES", stmt.contains("`fulltext.analyzer`: 'standard'"), "createStatement contains `fulltext.analyzer`: 'standard' = " + stmt.contains("`fulltext.analyzer`: 'standard'"));
          try {
            final List<String> the = fulltext("f", "the"), quick = fulltext("f", "quick"), dflt = fulltext("g", "the");
            check("A2", "'the' is a stop word for 'standard' and a term for the default analyzer", the.isEmpty() && quick.equals(List.of("a")) && dflt.equals(List.of("a")),
                "standard: 'the' -> " + the + ", 'quick' -> " + quick + "; default analyzer: 'the' -> " + dflt);
          } catch (Throwable e) { check("A2", "fulltext queries", false, "THREW " + err(e)); }
          try {
            cy("DROP INDEX f");
            cy(stmt);
            final String s2 = show("f", "createStatement");
            final List<String> the = fulltext("f", "the");
            check("A3", "the listed statement runs as it is, same statement, 'the' still dropped", stmt.equals(s2) && the.isEmpty(), (stmt.equals(s2) ? "identical" : "second: " + s2) + ", 'the' -> " + the);
          } catch (Throwable e) { check("A3", "createStatement round trip", false, "THREW " + err(e)); }
        });
      }
    } catch (Throwable t) { fails++; System.out.println("CHECK FAIL [setup] " + err(t)); }
    System.out.println("RESULT fails=" + fails + " mode=" + mode + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
  }
}
