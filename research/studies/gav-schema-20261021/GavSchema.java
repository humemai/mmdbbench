// REMOVE WHEN: the schema-change guards for Graph Analytical View source types (#10368 / #10432 and what this hunt finds beyond them, 2026-10-21)
// are filed and verified, or this ran clean on the 26.11.1 candidate.
// GavSchema DBDIR MODE (SYNCHRONOUS|ASYNCHRONOUS): a small graph (Root; Base with subtypes A and B; U with no supertype; edge types E1, its subtype E1S,
// LIGHTWEIGHT E2, E3; properties id, w, s, schemaless x; edge property ep; an index on Base[id]) and a view over some of it, in two shapes:
//   sub    VERTEX TYPES (A, B) EDGE TYPES (E1S, E2)  - the view lists the subtypes; Base and E1 are the supertypes of listed types
//   super  VERTEX TYPES (Base) EDGE TYPES (E1, E2)   - the view lists the supertypes; A, B, E1S are subtypes of listed types
// both with PROPERTIES (id, w, x) EDGE PROPERTIES (ep). For every schema change, on a FRESH database each time: apply it to a target playing a role
// (LV listed vertex type, LV2 second listed one, LE listed edge type, LE2 listed lightweight edge type, RV / RE related (super/sub) of a listed one,
// UV / UE unlisted; PW listed property, PS unlisted property, PX listed schemaless property, PE listed edge property), record refused or accepted, then a fixed
// write batch (inserts, edges, a delete, an update, on the current names), wait for the view, run the fixed reads (openCypher, SQL, algo.*) with the view
// live (R1), close and reopen, wait for the view, read again (R2), DROP GRAPH ANALYTICAL VIEW and read again (R3, the oracle). Prints one RESULT line per
// (change, target, cfg, mode): live = R1 vs R3, reopen = R2 vs R3, status of the view after the change and after the reopen, WARNING/SEVERE log lines.
import com.arcadedb.database.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.logging.*;
import java.util.regex.*;

public class GavSchema {
  static String mode, dir;
  static final List<String> LOGS = Collections.synchronizedList(new ArrayList<>());
  // role -> concrete type per cfg
  static final Map<String, Map<String, String>> CFG = new LinkedHashMap<>();
  static final Map<String, String> VIEW = new LinkedHashMap<>();
  static {
    CFG.put("sub", Map.of("LV", "A", "LV2", "B", "LE", "E1S", "LE2", "E2", "RV", "Base", "RE", "E1", "UV", "U", "UE", "E3"));
    CFG.put("super", Map.of("LV", "Base", "LV2", "Base", "LE", "E1", "LE2", "E2", "RV", "A", "RE", "E1S", "UV", "U", "UE", "E3"));
    VIEW.put("sub", "VERTEX TYPES (A, B) EDGE TYPES (E1S, E2)");
    VIEW.put("super", "VERTEX TYPES (Base) EDGE TYPES (E1, E2)");
  }
  record Case(String change, String role, List<String> setup, List<String> stmts, List<String> post, String[] ren) {}
  static Case C(String change, String role, String stmt) { return new Case(change, role, List.of(), List.of(stmt), List.of(), null); }
  static Case C(String change, String role, List<String> setup, String stmt) { return new Case(change, role, setup, List.of(stmt), List.of(), null); }
  static Case C(String change, String role, List<String> setup, List<String> stmts, List<String> post) { return new Case(change, role, setup, stmts, post, null); }

  static List<Case> cases(String cfg) {
    final List<Case> l = new ArrayList<>();
    l.add(C("NOOP", "-", "SELECT 1"));
    for (String r : new String[] { "LV", "LV2", "LE", "LE2", "RV", "RE", "UV", "UE" }) {
      if (r.equals("LV2") && cfg.equals("super")) continue;
      l.add(C("DROP TYPE", r, "DROP TYPE %" + r + "% UNSAFE"));
      l.add(new Case("ALTER TYPE NAME", r, List.of(), List.of("ALTER TYPE %" + r + "% NAME N" + r), List.of(), new String[] { r, "N" + r }));
      l.add(C("TRUNCATE TYPE", r, "TRUNCATE TYPE %" + r + "% UNSAFE"));
      l.add(C("ALTER TYPE CUSTOM", r, "ALTER TYPE %" + r + "% CUSTOM k = 'v'"));
      l.add(C("ALTER TYPE ALIASES", r, "ALTER TYPE %" + r + "% ALIASES al" + r));
      l.add(C("ALTER TYPE BUCKETSELECTIONSTRATEGY", r, "ALTER TYPE %" + r + "% BUCKETSELECTIONSTRATEGY `round-robin`"));
      l.add(C("ALTER TYPE BUCKET +", r, List.of("CREATE BUCKET nb_" + r), "ALTER TYPE %" + r + "% BUCKET +nb_" + r));
      l.add(C("ALTER TYPE BUCKET + (round-robin)", r, List.of("CREATE BUCKET nb_" + r, "ALTER TYPE %" + r + "% BUCKETSELECTIONSTRATEGY `round-robin`"), "ALTER TYPE %" + r + "% BUCKET +nb_" + r));
      l.add(C("ALTER TYPE BUCKET - (full)", r, "ALTER TYPE %" + r + "% BUCKET -%BK0_" + r + "%"));
      l.add(C("ALTER TYPE BUCKET - (empty)", r, "ALTER TYPE %" + r + "% BUCKET -%BK1_" + r + "%"));
      l.add(C("DROP BUCKET (full)", r, "DROP BUCKET %BK0_" + r + "%"));
      l.add(C("DROP BUCKET (empty)", r, "DROP BUCKET %BK1_" + r + "%"));
      l.add(C("TRUNCATE BUCKET (full)", r, "TRUNCATE BUCKET %BK0_" + r + "%"));
      if (r.endsWith("E") || r.equals("LE2")) { l.add(C("ALTER TYPE WITH lightweight=true", r, "ALTER TYPE %" + r + "% WITH lightweight = true")); l.add(C("ALTER TYPE WITH lightweight=false", r, "ALTER TYPE %" + r + "% WITH lightweight = false")); }
    }
    // supertype changes
    for (String r : new String[] { "UV", "LV", "RV" }) l.add(C("ALTER TYPE SUPERTYPE +Root", r, "ALTER TYPE %" + r + "% SUPERTYPE +Root"));
    l.add(C("ALTER TYPE SUPERTYPE +Base", "UV", "ALTER TYPE %UV% SUPERTYPE +Base"));
    l.add(C("ALTER TYPE SUPERTYPE +E1", "UE", "ALTER TYPE %UE% SUPERTYPE +E1"));
    l.add(C("ALTER TYPE SUPERTYPE +E1", "LE2", "ALTER TYPE %LE2% SUPERTYPE +E1"));
    l.add(C("ALTER TYPE SUPERTYPE -Base", "A", "ALTER TYPE A SUPERTYPE -Base"));
    l.add(C("ALTER TYPE SUPERTYPE -Base", "B", "ALTER TYPE B SUPERTYPE -Base"));
    l.add(C("ALTER TYPE SUPERTYPE -E1", "E1S", "ALTER TYPE E1S SUPERTYPE -E1"));
    l.add(C("ALTER TYPE SUPERTYPE -Base +Base", "A", List.of(), List.of("ALTER TYPE A SUPERTYPE -Base", "ALTER TYPE A SUPERTYPE +Base"), List.of()));
    l.add(C("ALTER TYPE SUPERTYPE -E1 +E1", "E1S", List.of(), List.of("ALTER TYPE E1S SUPERTYPE -E1", "ALTER TYPE E1S SUPERTYPE +E1"), List.of()));
    // new types
    l.add(C("CREATE VERTEX TYPE EXTENDS", "LV", List.of(), List.of("CREATE VERTEX TYPE N EXTENDS %LV%"), List.of("INSERT INTO N SET id = 200, w = 2.5, s = 'n', x = 3", "INSERT INTO N SET id = 201, w = 0.5, s = 'n', x = 4",
        "CREATE EDGE %E1% FROM (SELECT FROM N WHERE id = 200) TO (SELECT FROM %B% WHERE id = 10) SET ep = 5", "CREATE EDGE %E1% FROM (SELECT FROM %B% WHERE id = 11) TO (SELECT FROM N WHERE id = 201) SET ep = 6")));
    l.add(C("CREATE VERTEX TYPE EXTENDS", "RV", List.of(), List.of("CREATE VERTEX TYPE N EXTENDS %RV%"), List.of("INSERT INTO N SET id = 200, w = 2.5, s = 'n', x = 3", "INSERT INTO N SET id = 201, w = 0.5, s = 'n', x = 4",
        "CREATE EDGE %E1% FROM (SELECT FROM N WHERE id = 200) TO (SELECT FROM %B% WHERE id = 10) SET ep = 5", "CREATE EDGE %E1% FROM (SELECT FROM %B% WHERE id = 11) TO (SELECT FROM N WHERE id = 201) SET ep = 6")));
    l.add(C("CREATE VERTEX TYPE (unrelated)", "UV", List.of(), List.of("CREATE VERTEX TYPE N"), List.of("INSERT INTO N SET id = 200, w = 2.5", "CREATE EDGE %E1% FROM (SELECT FROM N WHERE id = 200) TO (SELECT FROM %B% WHERE id = 10) SET ep = 5")));
    l.add(C("CREATE EDGE TYPE EXTENDS", "LE", List.of(), List.of("CREATE EDGE TYPE NE EXTENDS %LE%"), List.of("CREATE EDGE NE FROM (SELECT FROM %A% WHERE id = 1) TO (SELECT FROM %B% WHERE id = 11) SET ep = 8",
        "CREATE EDGE NE FROM (SELECT FROM %B% WHERE id = 12) TO (SELECT FROM %A% WHERE id = 2) SET ep = 9")));
    l.add(C("CREATE EDGE TYPE EXTENDS", "RE", List.of(), List.of("CREATE EDGE TYPE NE EXTENDS %RE%"), List.of("CREATE EDGE NE FROM (SELECT FROM %A% WHERE id = 1) TO (SELECT FROM %B% WHERE id = 11) SET ep = 8",
        "CREATE EDGE NE FROM (SELECT FROM %B% WHERE id = 12) TO (SELECT FROM %A% WHERE id = 2) SET ep = 9")));
    // properties
    l.add(C("CREATE PROPERTY (schemaless listed)", "PX", "CREATE PROPERTY Base.x INTEGER"));
    l.add(C("CREATE PROPERTY (schemaless listed, STRING)", "PX", "CREATE PROPERTY Base.x STRING"));
    l.add(C("CREATE PROPERTY (new)", "PS", "CREATE PROPERTY Base.nw STRING"));
    l.add(C("CREATE PROPERTY (on listed sub)", "PS", "CREATE PROPERTY %LV%.nw STRING"));
    l.add(C("CREATE PROPERTY (edge)", "PE", "CREATE PROPERTY E1.ep2 INTEGER"));
    l.add(C("CREATE PROPERTY (redeclare w on sub)", "PW", "CREATE PROPERTY %LV%.w FLOAT"));
    for (String[] p : new String[][] { { "PW", "Base.w" }, { "PS", "Base.s" }, { "PI", "Base.id" }, { "PE", "E1.ep" }, { "PU", "U.w" } }) {
      l.add(C("DROP PROPERTY", p[0], "DROP PROPERTY " + p[1]));
      l.add(C("DROP PROPERTY FORCE", p[0], "DROP PROPERTY " + p[1] + " FORCE"));
      l.add(C("ALTER PROPERTY NAME", p[0], "ALTER PROPERTY " + p[1] + " NAME " + p[1].substring(p[1].indexOf('.') + 1) + "2"));
    }
    l.add(C("ALTER PROPERTY TYPE", "PW", "ALTER PROPERTY Base.w TYPE 'FLOAT'"));
    l.add(C("ALTER PROPERTY TYPE", "PW", "ALTER PROPERTY Base.w TYPE 'STRING'"));
    l.add(C("ALTER PROPERTY TYPE", "PI", "ALTER PROPERTY Base.id TYPE 'LONG'"));
    l.add(C("ALTER PROPERTY TYPE", "PU", "ALTER PROPERTY U.w TYPE 'FLOAT'"));
    l.add(C("ALTER PROPERTY TYPE", "PE", "ALTER PROPERTY E1.ep TYPE 'LONG'"));
    l.add(C("ALTER PROPERTY TYPE", "PE", "ALTER PROPERTY E1.ep TYPE 'STRING'"));
    l.add(C("ALTER PROPERTY MIN", "PW", "ALTER PROPERTY Base.w MIN 0"));
    l.add(C("ALTER PROPERTY MANDATORY", "PW", "ALTER PROPERTY Base.w MANDATORY true"));
    // indexes
    l.add(C("CREATE INDEX", "PW", "CREATE INDEX ON Base (w) NOTUNIQUE"));
    l.add(C("CREATE INDEX", "PW", "CREATE INDEX ON %LV% (w) NOTUNIQUE"));
    l.add(C("CREATE INDEX", "PS", "CREATE INDEX ON Base (s) NOTUNIQUE"));
    l.add(C("CREATE INDEX", "PE", "CREATE INDEX ON E1 (ep) NOTUNIQUE"));
    l.add(C("CREATE INDEX", "PU", "CREATE INDEX ON U (w) NOTUNIQUE"));
    l.add(C("DROP INDEX", "PI", "DROP INDEX `Base[id]`"));
    l.add(C("REBUILD INDEX", "PI", "REBUILD INDEX `Base[id]`"));
    return l;
  }

  static final String[][] READS = {
    { "cy", "cntA", "MATCH (n:%A%) RETURN count(n) AS c" }, { "cy", "cntB", "MATCH (n:%B%) RETURN count(n) AS c" }, { "cy", "cntBase", "MATCH (n:%Base%) RETURN count(n) AS c" },
    { "cy", "cntU", "MATCH (n:%U%) RETURN count(n) AS c" }, { "cy", "cntN", "MATCH (n:N) RETURN count(n) AS c" }, { "cy", "cntAll", "MATCH (n) RETURN count(n) AS c" },
    { "cy", "cE1", "MATCH ()-[r:%E1%]->() RETURN count(r) AS c" }, { "cy", "cE1S", "MATCH ()-[r:%E1S%]->() RETURN count(r) AS c" }, { "cy", "cE2", "MATCH ()-[r:%E2%]->() RETURN count(r) AS c" },
    { "cy", "cE3", "MATCH ()-[r:%E3%]->() RETURN count(r) AS c" }, { "cy", "cNE", "MATCH ()-[r:NE]->() RETURN count(r) AS c" },
    { "cy", "h1AB", "MATCH (x:%A%)-[:%E1%]->(y:%B%) RETURN count(*) AS c" }, { "cy", "h1w", "MATCH (x:%Base%)-[:%E1%]->(y) WHERE y.w > 1.0 RETURN count(*) AS c" },
    { "cy", "h2", "MATCH (x:%Base%)-[:%E1%]->(y)-[:%E1%]->(z) RETURN count(*) AS c" }, { "cy", "h2E1S", "MATCH (x:%A%)-[:%E1S%]->(y)-[:%E1%]->(z) RETURN count(*) AS c" },
    { "cy", "h2L", "MATCH (x)-[:%E2%]->(y)-[:%E2%]->(z) RETURN count(*) AS c" }, { "cy", "h1U", "MATCH (x:%A%)-[:%E3%]->(y:%U%) RETURN count(*) AS c" },
    { "cy", "sumw", "MATCH (n:%Base%) RETURN count(n.w) AS c, sum(n.w) AS s, sum(n.x) AS sx, count(n.s) AS cs" }, { "cy", "sumwA", "MATCH (n:%A%) RETURN count(n.w) AS c, sum(n.w) AS s, sum(n.x) AS sx" },
    { "cy", "ep", "MATCH ()-[e:%E1%]->() RETURN count(e.ep) AS c, sum(e.ep) AS s" }, { "cy", "epS", "MATCH ()-[e:%E1S%]->() RETURN count(e.ep) AS c, sum(e.ep) AS s" },
    { "cy", "rows", "MATCH (x:%Base%)-[:%E1%]->(y) RETURN x.id AS xi, y.id AS yi, y.w AS w, y.x AS x" },
    { "cy", "deg", "MATCH (x:%Base%) RETURN x.id AS i, size([(x)-[:%E1%]->() | 1]) AS d, size([(x)<-[:%E1%]-() | 1]) AS din, size([(x)-[:%E2%]->() | 1]) AS d2" },
    { "sql", "sA", "SELECT count(*) AS c FROM %A%" }, { "sql", "sBase", "SELECT count(*) AS c FROM %Base%" }, { "sql", "sE1", "SELECT count(*) AS c FROM %E1%" },
    { "sql", "sE1S", "SELECT count(*) AS c FROM %E1S%" }, { "sql", "sE2", "SELECT count(*) AS c FROM %E2%" }, { "sql", "ssum", "SELECT sum(w) AS s, sum(x) AS sx FROM %Base%" },
    { "sql", "sdeg", "SELECT id, out('%E1%').size() AS d, in('%E1%').size() AS di, both('%E2%').size() AS db FROM %Base% ORDER BY id" },
    { "sql", "sexp", "SELECT count(*) AS c FROM (SELECT expand(out('%E1%')) FROM %A%)" },
    { "sql", "smatch", "MATCH {type: %Base%, as: a}-%E1%->{as: b}-%E1%->{as: c} RETURN count(*) AS c" },
    { "sql", "smatchw", "MATCH {type: %Base%, as: a}-%E1%->{as: b, where: (w > 1.0)} RETURN count(*) AS c" },
    { "sql", "strav", "SELECT count(*) AS c FROM (TRAVERSE out('%E1%') FROM (SELECT FROM %A%) MAXDEPTH 2)" },
    { "sql", "ssp", "SELECT shortestPath((SELECT FROM %Base% WHERE id = 0), (SELECT FROM %Base% WHERE id = 13), 'OUT', '%E1%').size() AS c" },
    { "cy", "wcc", "CALL algo.wcc() YIELD node, componentId RETURN count(DISTINCT componentId) AS c, count(*) AS n" },
    { "cy", "wccE", "CALL algo.wcc(['%E1%', '%E1S%']) YIELD node, componentId RETURN count(DISTINCT componentId) AS c, count(*) AS n" },
    { "cy", "algoDeg", "CALL algo.degree() YIELD node, inDegree, outDegree, degree RETURN count(*) AS n, sum(inDegree) AS i, sum(outDegree) AS o" },
  };

  static final Pattern PH = Pattern.compile("%(\\w+)%");
  static Map<String, String> roles, ren;
  static Database db;
  static DatabaseFactory f;

  static String res(String s, Map<String, String> renames) {
    final Matcher m = PH.matcher(s); final StringBuilder sb = new StringBuilder();
    while (m.find()) {
      String k = m.group(1), v;
      if (k.startsWith("BK")) { // BK0_LV: bucket 0 of the type playing the role
        final String role = k.substring(4); final String t = roles.get(role);
        final var bs = db.getSchema().getType(t).getBuckets(false); v = bs.get(Integer.parseInt(k.substring(2, 3))).getName();
      } else {
        v = roles.getOrDefault(k, k);
        v = renames.getOrDefault(v, v);
      }
      m.appendReplacement(sb, Matcher.quoteReplacement(v));
    }
    m.appendTail(sb); return sb.toString();
  }

  static String trunc(String s) { s = s == null ? "null" : s.replace('\n', ' ').replace('\r', ' '); return s.length() > 400 ? s.substring(0, 400) : s; }

  static void exec(String sql) { db.command("sql", sql).close(); }
  static void tx(String sql) { db.begin(); try { exec(sql); db.commit(); } catch (Throwable e) { if (db.isTransactionActive()) db.rollback(); throw e; } }

  static void build(String cfg) {
    f = new DatabaseFactory(dir + "/c"); if (f.exists()) f.open().drop(); db = f.create();
    for (String s : new String[] { "CREATE VERTEX TYPE Root", "CREATE VERTEX TYPE Base BUCKETS 2", "CREATE PROPERTY Base.id INTEGER", "CREATE PROPERTY Base.w DOUBLE", "CREATE PROPERTY Base.s STRING",
        "CREATE VERTEX TYPE A EXTENDS Base BUCKETS 2", "CREATE VERTEX TYPE B EXTENDS Base BUCKETS 2", "CREATE VERTEX TYPE U BUCKETS 2", "CREATE PROPERTY U.id INTEGER", "CREATE PROPERTY U.w DOUBLE",
        "CREATE EDGE TYPE E1 BUCKETS 2", "CREATE PROPERTY E1.ep INTEGER", "CREATE EDGE TYPE E1S EXTENDS E1 BUCKETS 2", "CREATE EDGE TYPE E2 LIGHTWEIGHT BUCKETS 2", "CREATE EDGE TYPE E3 BUCKETS 2",
        "CREATE INDEX ON Base (id) NOTUNIQUE" }) exec(s);
    db.begin();
    for (int i = 0; i < 6; i++) { exec("INSERT INTO A SET id = " + i + ", w = " + (i * 0.75) + ", s = 'a" + i + "', x = " + i);
      exec("INSERT INTO B SET id = " + (10 + i) + ", w = " + (i * 1.25 + 0.5) + ", s = 'b" + i + "', x = " + (10 + i)); }
    for (int i = 0; i < 3; i++) exec("INSERT INTO Base SET id = " + (20 + i) + ", w = " + (i + 0.25) + ", s = 'base" + i + "', x = " + (20 + i));
    for (int i = 0; i < 4; i++) exec("INSERT INTO U SET id = " + (30 + i) + ", w = " + i);
    final int[][] e1 = { { 0, 10 }, { 1, 11 }, { 2, 12 }, { 3, 13 }, { 4, 14 }, { 5, 15 }, { 10, 1 }, { 11, 2 }, { 12, 3 }, { 20, 21 }, { 21, 22 }, { 0, 10 }, { 13, 20 } };
    for (int i = 0; i < e1.length; i++) exec("CREATE EDGE E1 FROM (SELECT FROM Base WHERE id = " + e1[i][0] + ") TO (SELECT FROM Base WHERE id = " + e1[i][1] + ") SET ep = " + (i + 1));
    final int[][] e1s = { { 0, 1 }, { 1, 2 }, { 2, 3 }, { 3, 4 }, { 4, 0 } };
    for (int i = 0; i < e1s.length; i++) exec("CREATE EDGE E1S FROM (SELECT FROM A WHERE id = " + e1s[i][0] + ") TO (SELECT FROM A WHERE id = " + e1s[i][1] + ") SET ep = " + (i + 20));
    final int[][] e2 = { { 0, 10 }, { 1, 11 }, { 2, 12 }, { 3, 13 }, { 10, 11 }, { 11, 12 }, { 12, 13 } };
    for (int[] p : e2) exec("CREATE EDGE E2 FROM (SELECT FROM Base WHERE id = " + p[0] + ") TO (SELECT FROM Base WHERE id = " + p[1] + ")");
    final int[][] e3 = { { 30, 31 }, { 31, 32 }, { 32, 33 }, { 0, 30 }, { 1, 31 } };
    for (int[] p : e3) exec("CREATE EDGE E3 FROM (SELECT FROM Base WHERE id = " + p[0] + ") TO (SELECT FROM U WHERE id = " + p[1] + ")");
    db.commit();
    exec("CREATE GRAPH ANALYTICAL VIEW g " + VIEW.get(cfg) + " PROPERTIES (id, w, x) EDGE PROPERTIES (ep) UPDATE MODE " + mode);
    if (!await(30000)) System.out.println("RESULT note view not ready after create: " + status());
  }

  static String status() {
    try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) { return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none"; }
    catch (Throwable e) { return "ERR " + trunc(e.getMessage()); }
  }
  static boolean await(long ms) {
    final long end = System.currentTimeMillis() + ms, pendEnd = System.currentTimeMillis() + 2500; // hasPendingChanges() can stay true for good (seen in GavLightFuzz): cap it
    while (System.currentTimeMillis() < end) {
      if (status().equals("READY")) {
        boolean pend = false;
        if (!mode.equals("SYNCHRONOUS")) try { final GraphAnalyticalView v = GraphAnalyticalViewRegistry.get(db, "g"); pend = v != null && v.hasPendingChanges() && System.currentTimeMillis() < pendEnd; } catch (Throwable e) {}
        if (!pend) return true;
      }
      try { Thread.sleep(20); } catch (Exception e) {}
    }
    return false;
  }

  static Map<String, String> reads() {
    final Map<String, String> out = new LinkedHashMap<>();
    for (String[] q : READS) {
      String s = res(q[2], ren);
      try (ResultSet rs = db.query(q[0].equals("cy") ? "opencypher" : "sql", s)) {
        final List<String> rows = new ArrayList<>();
        while (rs.hasNext()) { final Result r = rs.next(); final StringBuilder sb = new StringBuilder(); final List<String> names = new ArrayList<>(r.getPropertyNames()); Collections.sort(names);
          for (String n : names) sb.append(n).append('=').append(String.valueOf(r.<Object>getProperty(n))).append(';'); rows.add(sb.toString()); }
        Collections.sort(rows); out.put(q[1], rows.toString());
      } catch (Throwable e) { out.put(q[1], "ERR:" + e.getClass().getSimpleName() + ":" + trunc(e.getMessage())); }
    }
    return out;
  }
  static List<String> diff(Map<String, String> a, Map<String, String> b) {
    final List<String> d = new ArrayList<>(); for (String k : a.keySet()) if (!a.get(k).equals(b.get(k))) d.add(k); return d;
  }

  // -Dprobe=1: after the post-write batch, poll the view for up to 60 s, log when hasPendingChanges() turns false, list the algo.wcc nodes live,
  // commit one unrelated write, poll again, list again; after DROP VIEW list the oracle nodes and print the nodes the live answer misses.
  static Set<String> liveNodes1, liveNodes2;
  static Set<String> wccNodes() {
    final Set<String> out = new TreeSet<>();
    try (ResultSet rs = db.query("opencypher", res("CALL algo.wcc(['%E1%', '%E1S%']) YIELD node, componentId RETURN node.id AS pid, componentId AS c", ren))) {
      while (rs.hasNext()) { final Result r = rs.next(); out.add(String.valueOf(r.<Object>getProperty("pid"))); }
    } catch (Throwable e) { out.add("ERR " + trunc(e.getMessage())); }
    return out;
  }
  static void pollPending(String label) {
    final long t0 = System.currentTimeMillis(); String last = "";
    while (System.currentTimeMillis() - t0 < Long.getLong("probems", 60000)) {
      boolean pend = true; String st = status();
      try { final GraphAnalyticalView v = GraphAnalyticalViewRegistry.get(db, "g"); pend = v == null || v.hasPendingChanges(); } catch (Throwable e) {}
      if (!pend && st.equals("READY")) { System.out.println("RESULT   probe " + label + " pending=false status=READY after " + (System.currentTimeMillis() - t0) + " ms"); return; }
      last = "pending=" + pend + " status=" + st;
      try { Thread.sleep(50); } catch (Exception e) {}
    }
    System.out.println("RESULT   probe " + label + " NEVER caught up in " + Long.getLong("probems", 60000) + " ms (last " + last + ")");
  }

  static final String[] POST = { "INSERT INTO %A% SET id = 100, w = 1.5, s = 'z', x = 7", "INSERT INTO %A% SET id = 101, w = 2.5, s = 'z', x = 8", "INSERT INTO %A% SET id = 102, w = 3.5, s = 'z', x = 9",
    "INSERT INTO %B% SET id = 110, w = 1.5, s = 'z', x = 7", "INSERT INTO %B% SET id = 111, w = 3.5, s = 'z', x = 7", "INSERT INTO %B% SET id = 112, w = 4.5, s = 'z', x = 7",
    "INSERT INTO %Base% SET id = 120, w = 1.5, s = 'z', x = 7", "INSERT INTO %Base% SET id = 121, w = 1.5, s = 'z', x = 7", "INSERT INTO %U% SET id = 130, w = 1", "INSERT INTO %U% SET id = 131, w = 2",
    "CREATE EDGE %E1% FROM (SELECT FROM %A% WHERE id = 100) TO (SELECT FROM %B% WHERE id = 110) SET ep = 40", "CREATE EDGE %E1% FROM (SELECT FROM %B% WHERE id = 111) TO (SELECT FROM %A% WHERE id = 101) SET ep = 41",
    "CREATE EDGE %E1S% FROM (SELECT FROM %A% WHERE id = 100) TO (SELECT FROM %A% WHERE id = 101) SET ep = 42", "CREATE EDGE %E1S% FROM (SELECT FROM %A% WHERE id = 101) TO (SELECT FROM %A% WHERE id = 102) SET ep = 43",
    "CREATE EDGE %E2% FROM (SELECT FROM %A% WHERE id = 100) TO (SELECT FROM %B% WHERE id = 110)", "CREATE EDGE %E2% FROM (SELECT FROM %B% WHERE id = 110) TO (SELECT FROM %B% WHERE id = 111)",
    "CREATE EDGE %E3% FROM (SELECT FROM %U% WHERE id = 130) TO (SELECT FROM %U% WHERE id = 131)", "CREATE EDGE %E3% FROM (SELECT FROM %A% WHERE id = 100) TO (SELECT FROM %U% WHERE id = 130)",
    "UPDATE %B% SET w = 9.5, x = 99 WHERE id = 10", "UPDATE %A% SET w = 8.5 WHERE id = 2", "DELETE VERTEX FROM %A% WHERE id = 1", "DELETE FROM %E1% WHERE ep = 3" };

  public static void main(String[] a) throws Exception {
    dir = a[0]; mode = a[1]; final String only = a.length > 2 ? a[2] : null;
    final Handler h = new Handler() { public void publish(LogRecord r) { if (r.getLevel().intValue() >= Level.WARNING.intValue() || String.valueOf(r.getMessage()).contains("joined the view")) { String m = r.getMessage(); try { if (r.getParameters() != null && r.getParameters().length > 0) m = String.format(m, r.getParameters()); } catch (Throwable t) {}
        LOGS.add(r.getLevel() + " " + trunc(m) + (r.getThrown() != null ? " | " + trunc(r.getThrown().toString()) : "")); } } public void flush() {} public void close() {} };
    Logger.getLogger("").addHandler(h);
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " mode " + mode + " java " + System.getProperty("java.version"));
    int n = 0, flagged = 0;
    for (String cfg : CFG.keySet()) {
      roles = CFG.get(cfg);
      for (Case c : cases(cfg)) {
        final String tag = c.change + " | " + c.role + "=" + (roles.getOrDefault(c.role, "-")) + " | " + cfg + " | " + mode + (System.getProperty("race") != null ? " | race" : "");
        if (only != null && !tag.contains(only)) continue;
        for (int rep = 0; rep < Integer.getInteger("rep", 1); rep++) { n++; LOGS.clear(); ren = new HashMap<>(); String verdict = "accepted", msg = "";
        String st0 = "", st1 = "", st2 = "", rebuild = "-"; List<String> dLive = List.of(), dRe = List.of(); int postErrs = 0; List<String> postMsgs = new ArrayList<>(); final StringBuilder tm = new StringBuilder();
        try {
          long T0 = System.currentTimeMillis(); build(cfg); final long tBuild = System.currentTimeMillis() - T0; T0 = System.currentTimeMillis();
          for (String s : c.setup) { try { exec(res(s, Map.of())); } catch (Throwable e) { msg += "[setup failed: " + trunc(e.getMessage()) + "]"; } }
          final Map<String, String> pre = new HashMap<>(); // resolve all statement names BEFORE any rename of this case
          try { for (String s : c.stmts) { final String r = res(s, Map.of()); exec(r); } } catch (Throwable e) { verdict = "refused"; msg += trunc(e.getClass().getSimpleName() + ": " + e.getMessage()); }
          if (verdict.equals("accepted") && c.ren != null) ren.put(roles.get(c.ren[0]), c.ren[1]);
          if (Long.getLong("settle", 0) > 0) try { Thread.sleep(Long.getLong("settle")); } catch (Exception e) {}
          if (System.getProperty("askfirst") != null) { reads(); await(30000); } // the first coverage check right after the change, before any write
          if (System.getProperty("race") == null) await(30000); st0 = status(); tm.append("change=").append(System.currentTimeMillis() - T0).append(" "); T0 = System.currentTimeMillis(); tm.append("build=").append(tBuild).append(" ");
          if (!st0.equals("READY")) await(1);
          for (String s : concat(POST, c.post)) { try { tx(res(s, ren)); } catch (Throwable e) { postErrs++; if (postMsgs.size() < 2) postMsgs.add(trunc(e.getMessage())); } }
          if (System.getProperty("probe") != null) {
            pollPending("after change+writes"); liveNodes1 = wccNodes(); System.out.println("RESULT   probe live wcc nodes=" + liveNodes1.size() + (liveNodes1.size() < 3 ? " " + liveNodes1 : ""));
            try { tx("INSERT INTO " + res("%U%", ren) + " SET id = 900, w = 1"); } catch (Throwable e) { System.out.println("RESULT   probe extra write ERR " + trunc(e.getMessage())); }
            pollPending("after extra commit"); liveNodes2 = wccNodes(); System.out.println("RESULT   probe live wcc nodes after extra commit=" + liveNodes2.size());
          }
          tm.append("post=").append(System.currentTimeMillis() - T0).append(" "); T0 = System.currentTimeMillis(); await(30000); st1 = status(); tm.append("wait=").append(System.currentTimeMillis() - T0).append(" "); T0 = System.currentTimeMillis();
          if (System.getProperty("explain") != null) for (String q : new String[] { "MATCH (x:%Base%)-[:%E1%]->(y)-[:%E1%]->(z) RETURN count(*) AS c", "MATCH (x:%A%)-[:%E1S%]->(y) RETURN x.id, y.w", "CALL algo.wcc() YIELD node, componentId RETURN count(*)" }) { try (ResultSet rs = db.query("opencypher", "EXPLAIN " + res(q, ren))) { while (rs.hasNext()) System.out.println("RESULT   explain " + trunc(String.valueOf(rs.next().toJSON()))); } catch (Throwable e) { System.out.println("RESULT   explain ERR " + trunc(e.getMessage())); } }
          final Map<String, String> r1 = reads(); tm.append("r1=").append(System.currentTimeMillis() - T0).append(" "); T0 = System.currentTimeMillis();
          db.close(); db = f.open(); tm.append("reopen=").append(System.currentTimeMillis() - T0).append(" ");
          final boolean ok2 = await(30000); st2 = status();
          final Map<String, String> r2 = reads();
          if (!st2.equals("READY")) { try { exec("REBUILD GRAPH ANALYTICAL VIEW g"); rebuild = await(20000) ? "ok" : "notready:" + status(); } catch (Throwable e) { rebuild = "ERR " + trunc(e.getMessage()); } }
          try { exec("DROP GRAPH ANALYTICAL VIEW g"); } catch (Throwable e) { msg += "[drop view: " + trunc(e.getMessage()) + "]"; }
          final Map<String, String> r3 = reads();
          dLive = diff(r1, r3); dRe = diff(r2, r3);
          if (System.getProperty("probe") != null) { final Set<String> orc = wccNodes(); final Set<String> m1 = new TreeSet<>(orc); m1.removeAll(liveNodes1); final Set<String> x1 = new TreeSet<>(liveNodes1); x1.removeAll(orc);
            final Set<String> m2 = new TreeSet<>(orc); m2.removeAll(liveNodes2);
            System.out.println("RESULT   probe oracle nodes=" + orc.size() + " ids missing from the live answer after the extra commit (oracle minus live)=" + m2 + ", live minus oracle=" + new TreeSet<>(liveNodes2) {{ removeAll(orc); }}); }
          if (System.getProperty("dump") != null) for (String k : r3.keySet()) System.out.println("RESULT   dump " + k + " r1=" + r1.get(k) + " r2=" + r2.get(k) + " r3=" + r3.get(k));
          if (!dLive.isEmpty() && System.getProperty("show") != null) for (String k : dLive) System.out.println("RESULT   detail " + k + " view=" + r1.get(k) + " oracle=" + r3.get(k));
        } catch (Throwable e) { verdict = "HARNESS-ERR"; msg += trunc(e.getClass().getSimpleName() + ": " + e.getMessage()); }
        finally { try { db.close(); } catch (Throwable e) {} try { new DatabaseFactory(dir + "/c").open().drop(); } catch (Throwable e) {} }
        final List<String> flags = new ArrayList<>();
        if (!dLive.isEmpty()) flags.add("DIFF-LIVE"); if (!dRe.isEmpty()) flags.add("DIFF-REOPEN");
        if (verdict.equals("accepted") && !st2.equals("READY") && !st2.isEmpty()) flags.add("DEAD-AFTER-REOPEN");
        if (verdict.equals("accepted") && !st1.equals("READY")) flags.add("NOT-READY-AFTER-CHANGE");
        if (verdict.equals("refused") && (c.role.startsWith("U") || c.role.equals("PS") || c.role.equals("PU"))) flags.add("REFUSED-UNRELATED");
        if (verdict.equals("HARNESS-ERR")) flags.add("HARNESS-ERR");
        final long sev = LOGS.stream().filter(s -> s.startsWith("SEVERE")).count(); if (sev > 0) flags.add("SEVERE-LOG");
        if (!flags.isEmpty() && !verdict.equals("refused")) flagged++;
        System.out.printf("RESULT %s | %s | live=%s reopen=%s | view after change=%s reopen=%s rebuild=%s | postErrs=%d | logs=%d | flags=%s%s%s%s | t: %s%n", tag, verdict + (msg.isEmpty() ? "" : " (" + msg + ")"),
            dLive.isEmpty() ? "same" : "DIFF" + dLive.subList(0, Math.min(4, dLive.size())), dRe.isEmpty() ? "same" : "DIFF" + dRe.subList(0, Math.min(4, dRe.size())), st1, st2, rebuild, postErrs, LOGS.size(),
            flags.isEmpty() ? "-" : String.join(",", flags), postMsgs.isEmpty() ? "" : " | post: " + postMsgs, LOGS.isEmpty() ? "" : " | log: " + LOGS.get(0), "", tm);
        }
      }
    }
    System.out.println("RESULT SUMMARY cases=" + n + " flaggedAccepted=" + flagged);
    System.out.println("RESULT DONE"); System.exit(0);
  }
  static List<String> concat(String[] a, List<String> b) { final List<String> l = new ArrayList<>(Arrays.asList(a)); l.addAll(b); return l; }
}
