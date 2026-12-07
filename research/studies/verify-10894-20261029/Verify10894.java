// Verification of ArcadeData/arcadedb PR #10894 (lvca, Cypher CREATE VECTOR INDEX options; follow-up of Discussion #10893), 2026-10-29.
// PR head pinned: 1b516cd6475a0b81f0169431d1259ab3ea3893e7. The same program runs on the PR head and on main (control: the CHECKs of claims 1 to 5 are expected to FAIL on main).
// Claims (PR body): 1 vector.quantization.type none/scalar/binary -> NONE/INT8/BINARY; 2 deprecated vector.quantization.enabled accepted, refused when it disagrees with the type;
// 3 no quantization setting -> NONE and SHOW INDEXES createStatement names it; 4 ArcadeDB-only keys inside indexConfig under their SQL METADATA names (efSearch, quantization 'PRODUCT' + pqSubspaces),
// the same setting named both ways refused; 5 vector.default_search_expansion_factor refused with an explanation; 6 a search on the created index returns k rows.
// 500 random dim-16 vectors (seed 7) per type, one type + one index per case. Every engine error is printed (root cause class + first line), nothing is thrown out of main. No timings.
import com.arcadedb.database.*;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.LSMVectorIndexMetadata;
import java.util.*;

public class Verify10894 {
  static int fails = 0;
  static Database db;
  static final int N = 500, DIM = 16;
  static final String VD = "`vector.dimensions`: 16";
  static float[] q;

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

  static void check(String what, boolean ok, String detail) {
    if (!ok) fails++;
    System.out.println("CHECK " + (ok ? "ok  " : "FAIL") + " " + what + ": " + detail);
  }

  static void section(String name, Section s) {
    try { s.run(); } catch (Throwable t) { fails++; System.out.println("CHECK FAIL " + name + " aborted: " + err(t)); }
  }

  static void cy(String cypher) {
    try (ResultSet rs = db.command("opencypher", cypher)) { while (rs.hasNext()) rs.next(); }
  }

  /** Root cause the statement is refused with, or null when it was accepted. */
  static Throwable refusal(String cypher) {
    try { cy(cypher); } catch (Throwable t) { return root(t); }
    return null;
  }

  static void mk(String t) {
    db.command("sql", "CREATE VERTEX TYPE " + t + " BUCKETS 1");
    db.command("sql", "CREATE PROPERTY " + t + ".embedding ARRAY_OF_FLOATS");
    final Random r = new Random(7);
    db.transaction(() -> {
      for (int i = 0; i < N; i++) {
        final float[] v = new float[DIM];
        for (int j = 0; j < DIM; j++) v[j] = (float) r.nextGaussian();
        db.newVertex(t).set("embedding", v).save();
      }
    });
  }

  static String create(String t, String cfg) {
    return "CREATE VECTOR INDEX i_" + t + " FOR (n:" + t + ") ON n.embedding OPTIONS {indexConfig: {" + cfg + "}}";
  }

  static LSMVectorIndex vindex(String name) {
    final TypeIndex ti = (TypeIndex) db.getSchema().getIndexByName(name);
    for (final IndexInternal b : ti.getIndexesOnBuckets()) if (b instanceof LSMVectorIndex v) return v;
    throw new IllegalStateException("no LSM_VECTOR bucket index behind " + name);
  }

  static LSMVectorIndexMetadata meta(String name) { return vindex(name).getMetadata(); }

  /** Creates the type with data, then the index; returns its metadata read back, or null (printed as FAIL) when the statement was refused. */
  static LSMVectorIndexMetadata build(String what, String t, String cfg) {
    try {
      mk(t);
      cy(create(t, cfg));
      return meta("i_" + t);
    } catch (Throwable e) {
      fails++;
      System.out.println("CHECK FAIL " + what + ": CREATE THREW " + err(e));
      return null;
    }
  }

  /** The statement must be refused with a message containing every fragment, and no index of that name may be left. */
  static void refused(String what, String t, String cfg, String... must) {
    mk(t);
    final Throwable r = refusal(create(t, cfg));
    if (r == null) { check(what, false, "NOT refused (statement accepted)"); return; }
    final String msg = String.valueOf(r.getMessage());
    boolean all = true;
    for (final String s : must) if (!msg.contains(s)) all = false;
    final boolean clean = !db.getSchema().existsIndex("i_" + t);
    System.out.println("INFO " + what + " full message: " + r.getClass().getName() + ": " + msg.replace('\n', ' ').replace("\r", ""));
    check(what, all && clean, "refused with " + r.getClass().getSimpleName() + ": " + first(msg) + (all ? "" : " (message lacks " + Arrays.toString(must) + ")") + (clean ? "" : " (index left behind)"));
  }

  static String show(String name, String col) {
    try (ResultSet rs = db.query("opencypher", "SHOW INDEXES YIELD * WHERE name = $name", "name", name)) {
      final Object o = rs.next().getProperty(col);
      return String.valueOf(o);
    }
  }

  static long sqlSearch(String idx) {
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM (SELECT expand(vector.neighbors('" + idx + "', " + Arrays.toString(q) + ", 5)))")) {
      return ((Number) rs.next().getProperty("c")).longValue();
    }
  }

  static void search(String what, String idx) {
    try {
      final long c = sqlSearch(idx);
      check(what + " SQL vector.neighbors k=5", c == 5, c + " rows");
    } catch (Throwable e) { fails++; System.out.println("CHECK FAIL " + what + " SQL vector.neighbors k=5: THREW " + err(e)); }
  }

  public static void main(String[] a) {
    final String dir = a[0];
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database d = f.create()) {
        db = d;
        q = new float[DIM];
        final Random rq = new Random(11);
        for (int j = 0; j < DIM; j++) q[j] = (float) rq.nextGaussian();

        // ---------- claim 1 (+ 6): vector.quantization.type -> NONE / INT8 / BINARY, and the index answers ----------
        section("claim 1", () -> {
          final String[][] cases = {{"C1a", "none", "NONE"}, {"C1b", "scalar", "INT8"}, {"C1c", "BINARY", "BINARY"}};
          for (final String[] c : cases) {
            final LSMVectorIndexMetadata m = build("1 type='" + c[1] + "'", c[0], VD + ", `vector.quantization.type`: '" + c[1] + "'");
            if (m == null) continue;
            check("1 vector.quantization.type '" + c[1] + "' -> LSM_VECTOR " + c[2], c[2].equals(String.valueOf(m.quantizationType)), "quantization read back " + m.quantizationType);
            search("6 after creation, type '" + c[1] + "'", "i_" + c[0]);
          }
        });

        // ---------- claim 6, other access paths on the 'none' index ----------
        section("claim 6 direct and Cypher", () -> {
          try {
            final LSMVectorIndex v = vindex("i_C1a");
            v.buildVectorGraphIfPending(null);
            final int k = v.findNeighborsFromVector(q, 5).size();
            check("6 direct findNeighborsFromVector k=5 on i_C1a", k == 5, k + " rows");
          } catch (Throwable e) { fails++; System.out.println("CHECK FAIL 6 direct findNeighborsFromVector: THREW " + err(e)); }
          final List<Float> ql = new ArrayList<>();
          for (final float x : q) ql.add(x);
          try (ResultSet rs = db.command("opencypher", "CALL db.index.vector.queryNodes('i_C1a', 5, $q) YIELD node, score RETURN count(*) AS c", Map.<String, Object>of("q", ql))) {
            final long c = ((Number) rs.next().getProperty("c")).longValue();
            check("6 Cypher CALL db.index.vector.queryNodes k=5 on i_C1a", c == 5, c + " rows");
          } catch (Throwable e) { System.out.println("INFO 6 Cypher CALL db.index.vector.queryNodes on i_C1a: THREW " + err(e) + " (not counted: the procedure is not part of the PR)"); }
        });

        // ---------- claim 2: deprecated vector.quantization.enabled ----------
        section("claim 2", () -> {
          final LSMVectorIndexMetadata a2 = build("2a enabled=true + type='binary'", "C2a", VD + ", `vector.quantization.enabled`: true, `vector.quantization.type`: 'binary'");
          if (a2 != null) check("2 enabled=true agrees with type 'binary'", "BINARY".equals(String.valueOf(a2.quantizationType)), "quantization read back " + a2.quantizationType);
          final LSMVectorIndexMetadata b2 = build("2b enabled=true alone (still accepted)", "C2b", VD + ", `vector.quantization.enabled`: true");
          if (b2 != null) check("2 enabled=true alone is accepted", true, "quantization read back " + b2.quantizationType);
          final LSMVectorIndexMetadata c2 = build("2c enabled=false alone (still accepted)", "C2c", VD + ", `vector.quantization.enabled`: false");
          if (c2 != null) check("2 enabled=false alone is accepted", true, "quantization read back " + c2.quantizationType);
          refused("2 enabled=false + type='scalar' refused", "C2d", VD + ", `vector.quantization.enabled`: false, `vector.quantization.type`: 'scalar'", "vector.quantization.enabled", "vector.quantization.type");
          refused("2 type='product' refused", "C2e", VD + ", `vector.quantization.type`: 'product'", "'none', 'scalar' or 'binary'");
        });

        // ---------- claim 3: no quantization setting ----------
        section("claim 3", () -> {
          final LSMVectorIndexMetadata m = build("3 no quantization setting", "C3", VD);
          if (m == null) return;
          check("3 no quantization setting -> NONE", "NONE".equals(String.valueOf(m.quantizationType)), "quantization read back " + m.quantizationType);
          final String stmt = show("i_C3", "createStatement");
          System.out.println("INFO 3 SHOW INDEXES createStatement: " + stmt);
          check("3 createStatement names the quantization", stmt.contains("`vector.quantization.type`: 'none'"), "contains `vector.quantization.type`: 'none' = " + stmt.contains("`vector.quantization.type`: 'none'"));
        });

        // ---------- claim 4: ArcadeDB-only keys inside indexConfig ----------
        section("claim 4", () -> {
          final LSMVectorIndexMetadata m = build("4a efSearch and friends", "C4a", VD + ", efSearch: 64, neighborOverflowFactor: 1.5, addHierarchy: true, idPropertyName: 'uid'");
          if (m != null) {
            check("4 efSearch: 64", "64".equals(String.valueOf(m.efSearch)), "efSearch read back " + m.efSearch);
            check("4 neighborOverflowFactor: 1.5", "1.5".equals(String.valueOf(m.neighborOverflowFactor)), "read back " + m.neighborOverflowFactor);
            check("4 addHierarchy: true", "true".equals(String.valueOf(m.addHierarchy)), "read back " + m.addHierarchy);
            check("4 idPropertyName: 'uid'", "uid".equals(String.valueOf(m.idPropertyName)), "read back " + m.idPropertyName);
            // SHOW INDEXES round trip (PR: the statement it lists re-creates the same index)
            final String s1 = show("i_C4a", "createStatement");
            System.out.println("INFO 4 SHOW INDEXES createStatement of i_C4a: " + s1);
            System.out.println("INFO 4 SHOW INDEXES options of i_C4a: " + show("i_C4a", "options"));
            cy("DROP INDEX i_C4a");
            cy(s1);
            final String s2 = show("i_C4a", "createStatement");
            check("4 createStatement round trip (DROP, run it, SHOW again)", s1.equals(s2), s1.equals(s2) ? "identical" : "second: " + s2);
          }
          final LSMVectorIndexMetadata p = build("4b quantization PRODUCT + pqSubspaces", "C4b", "dimensions: 16, similarity: 'EUCLIDEAN', quantization: 'PRODUCT', pqSubspaces: 4");
          if (p != null) {
            check("4 quantization: 'PRODUCT' (native names only)", "PRODUCT".equals(String.valueOf(p.quantizationType)), "quantization read back " + p.quantizationType);
            check("4 pqSubspaces: 4", "4".equals(String.valueOf(p.pqSubspaces)), "read back " + p.pqSubspaces);
            try { System.out.println("INFO 4b PRODUCT search k=5: " + sqlSearch("i_C4b") + " rows"); }
            catch (Throwable e) { System.out.println("INFO 4b PRODUCT search k=5: THREW " + err(e)); }
          }
          refused("4 vector.hnsw.m + maxConnections (same setting twice) refused", "C4c", VD + ", `vector.hnsw.m`: 8, maxConnections: 16", "maxConnections");
          refused("4 vector.dimensions + dimensions (same setting twice) refused", "C4d", VD + ", dimensions: 16", "vector.dimensions", "dimensions");
          refused("4 efSerch (typo) refused, names efSearch", "C4e", VD + ", efSerch: 64", "efSerch", "efSearch");
        });

        // ---------- claim 5: vector.default_search_expansion_factor ----------
        section("claim 5", () -> refused("5 vector.default_search_expansion_factor refused with an explanation", "C5", VD + ", `vector.default_search_expansion_factor`: 2.0",
            "vector.default_search_expansion_factor", "efSearch"));
      }
    } catch (Throwable t) { fails++; System.out.println("CHECK FAIL setup: " + err(t)); }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
  }
}
