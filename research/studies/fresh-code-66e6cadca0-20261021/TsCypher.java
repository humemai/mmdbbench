// REMOVE WHEN: see run.sh. TsCypher: (A) every Cypher temporal value into ts.timeBucket, against floor arithmetic on the epoch and against the same instant sent as a Java value;
// (B) Cypher statements that name a TIMESERIES type in every clause position: refused (THROWS) or answered (rows).
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.time.*;
import java.util.*;

public class TsCypher {
  static Database db; static boolean CMD;
  static String norm(Object o) {
    if (o == null) return "null";
    if (o instanceof Date d) return "epoch=" + d.getTime();
    if (o instanceof Instant i) return "epoch=" + i.toEpochMilli();
    if (o instanceof ZonedDateTime z) return "epoch=" + z.toInstant().toEpochMilli();
    if (o instanceof OffsetDateTime z) return "epoch=" + z.toInstant().toEpochMilli();
    if (o instanceof LocalDateTime l) return "epoch=" + l.toInstant(ZoneOffset.UTC).toEpochMilli();
    if (o instanceof Number n) return "epoch=" + n.longValue();
    return o.getClass().getSimpleName() + ":" + o;
  }
  static String run(String lang, String q, Object... p) {
    try (ResultSet rs = CMD ? db.command(lang, q, p) : db.query(lang, q, p)) { List<String> out = new ArrayList<>(); while (rs.hasNext()) { Result r = rs.next(); Object v = r.getPropertyNames().isEmpty() ? r.toElement() : r.getProperty(r.getPropertyNames().iterator().next()); out.add(norm(v)); } return out.toString(); }
    catch (Throwable e) { return "THROWS " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ').substring(0, Math.min(120, String.valueOf(e.getMessage()).length())); }
  }
  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    db.command("sqlscript", "CREATE TIMESERIES TYPE Ev TIMESTAMP ts PRECISION MILLISECOND TAGS (k STRING) FIELDS (v DOUBLE); CREATE TIMESERIES TYPE Ev2 TIMESTAMP ts PRECISION MILLISECOND TAGS (k STRING) FIELDS (v DOUBLE);"
        + "INSERT INTO Ev SET ts = 1792396800000, k = 'a', v = 1.0; INSERT INTO Ev SET ts = 1792396860000, k = 'b', v = 2.0; INSERT INTO Ev2 SET ts = 1792396800000, k = 'a', v = 1.0;"
        + "CREATE VERTEX TYPE V; CREATE EDGE TYPE E; CREATE PROPERTY V.id INTEGER;").close();
    db.transaction(() -> { var x = db.newVertex("V").set("id", 1).save(); var y = db.newVertex("V").set("id", 2).save(); x.newEdge("E", y).save(); });
    // ---------- A
    String[][] temporals = {
      {"datetime +02:00", "datetime('2026-10-20T10:30:15.250+02:00')"}, {"datetime Z", "datetime('2026-10-20T10:30:15Z')"}, {"datetime zone Amsterdam", "datetime('2026-10-20T10:30:15[Europe/Amsterdam]')"},
      {"datetime DST gap", "datetime('2026-03-29T02:30:00[Europe/Amsterdam]')"}, {"datetime DST overlap", "datetime('2026-10-25T02:30:00+01:00[Europe/Amsterdam]')"}, {"datetime -05:00 pre1970", "datetime('1960-01-01T00:30:00-05:00')"},
      {"datetime 1969-12-31T23:59:59.999Z", "datetime('1969-12-31T23:59:59.999Z')"}, {"datetime epoch -1", "datetime({epochMillis: -1})"}, {"datetime exactly on 1h", "datetime('2026-10-20T10:00:00Z')"}, {"datetime 1ms before 1h", "datetime('2026-10-20T09:59:59.999Z')"},
      {"datetime 1900", "datetime('1900-06-15T12:34:56Z')"}, {"datetime nanos", "datetime('2026-10-20T10:30:15.123456789Z')"}, {"localdatetime", "localdatetime('2026-10-20T10:30:15.250')"}, {"localdatetime pre1970", "localdatetime('1969-12-31T23:30:00')"},
      {"localdatetime negative-boundary", "localdatetime('1969-12-31T23:59:59.999')"}, {"date", "date('2026-10-20')"}, {"date 1969-12-31", "date('1969-12-31')"}, {"date 1970-01-01", "date('1970-01-01')"}, {"date 1800", "date('1800-01-01')"},
      {"localtime", "localtime('10:30')"}, {"time", "time('10:30+02:00')"}, {"duration", "duration('PT1H')"}, {"datetime truncated", "datetime.truncate('hour', datetime('2026-10-20T10:30:15Z'))"}, {"datetime arithmetic", "datetime('2026-10-20T10:30:15Z') + duration('P1M')"}, {"date arithmetic", "date('2026-10-20') + duration('P1D')"},
      {"datetime.fromepoch", "datetime.fromepoch(1792396800, 0)"}, {"datetime()", "datetime({year: 2026, month: 10, day: 20, hour: 10, timezone: '+02:00'})"}};
    long[] iv = {1000L, 60000L, 900000L, 3600000L, 86400000L};  String[] ivs = {"1s", "1m", "15m", "1h", "1d"};
    for (String[] t : temporals) { String exprEpoch = run("opencypher", "RETURN (" + t[1] + ").epochMillis AS e");
      for (int i = 0; i < iv.length; i++) {
        String cy = run("opencypher", "RETURN ts.timeBucket('" + ivs[i] + "', " + t[1] + ") AS b");
        String oracle = exprEpoch.startsWith("[epoch=") ? "[epoch=" + Math.multiplyExact(Math.floorDiv(Long.parseLong(exprEpoch.substring(7, exprEpoch.length() - 1)), iv[i]), iv[i]) + "]" : "n/a(" + exprEpoch + ")";
        boolean ok = cy.equals(oracle); boolean refused = cy.startsWith("THROWS");
        System.out.println("RESULT A | " + t[0] + " | " + ivs[i] + " | " + (ok ? "OK" : refused ? "REFUSED" : "MISMATCH") + " | cypher=" + cy + " | floor=" + oracle);
      } }
    // read back through a stored property and the backtick forms
    for (String q : new String[] {"CREATE (n:V {id: 9, t: datetime('2026-10-20T10:30:15+02:00')}) RETURN ts.timeBucket('1h', n.t) AS b", "MATCH (n:V {id: 9}) RETURN ts.timeBucket('1h', n.t) AS b",
        "RETURN sql.`ts.timeBucket`('1h', datetime('2026-10-20T10:30:15Z')) AS b", "RETURN `ts`.`timeBucket`('1h', datetime('2026-10-20T10:30:15Z')) AS b", "RETURN ts.`timeBucket`('1h', datetime('2026-10-20T10:30:15Z')) AS b",
        "RETURN ts.timeBucket('1h', [datetime('2026-10-20T10:30:15Z')][0]) AS b", "UNWIND [datetime('2026-10-20T10:30:15Z'), date('2026-10-20')] AS d RETURN ts.timeBucket('1d', d) AS b",
        "RETURN ts.timeBucket('1h', datetime('2026-10-20T10:30:15Z'), 'x') AS b", "RETURN ts.timeBucket('1h', null) AS b"}) {
      db.begin(); String r = run("opencypher", q); db.rollback(); System.out.println("RESULT A2 | " + q + " | " + r); }
    CMD = true; // ---------- B
    String[] stmts = {
      "MATCH (e:Ev) RETURN count(e)", "OPTIONAL MATCH (e:Ev) RETURN e", "MATCH (n:V:Ev) RETURN n", "MATCH (n:V|Ev) RETURN n", "MATCH (n:Ev|Ev2) RETURN n", "MATCH (n:!V) RETURN count(n)", "MATCH (n) WHERE n:Ev RETURN n", "MATCH (n) WHERE NOT n:Ev RETURN count(n)",
      "MATCH (n) WHERE n:Ev OR n.id = 1 RETURN count(n)", "MATCH (n:V) RETURN n:Ev AS x", "MATCH (n:V)-[:Ev]->(m) RETURN n", "MATCH (n:V)-[:E|Ev]->(m) RETURN n", "MATCH (n:V)-[:Ev*1..2]->(m) RETURN n", "MATCH (n:V)<-[:Ev]-(m) RETURN n", "MATCH (n:V)-[:Ev]-(m) RETURN n",
      "MATCH (n:V)-[r:Ev]->(m) RETURN r", "MATCH (a:V {id:1}), (b:V {id:2}) MATCH p = shortestPath((a)-[:Ev*..3]-(b)) RETURN p", "MATCH (a:V {id:1}), (b:V {id:2}) MATCH p = allShortestPaths((a)-[:Ev|E*..3]-(b)) RETURN p",
      "MATCH (n:V) RETURN [(n)-[:Ev]->(x) | x]", "MATCH (n:V) RETURN [(n)-[:E]->(x:Ev) | x]", "MATCH (n:V) WHERE EXISTS { (n)-[:Ev]->() } RETURN n", "MATCH (n:V) WHERE (n)-[:Ev]->() RETURN n", "MATCH (n:V) WHERE NOT (n)-[:Ev]->() RETURN n",
      "MATCH (n:V) RETURN COUNT { (n)-[:Ev]->() } AS c", "MATCH (n:V) RETURN COLLECT { MATCH (n)-[:Ev]->(x) RETURN x } AS c", "CALL { MATCH (e:Ev) RETURN e } RETURN count(*)", "MATCH (n:V) CALL { WITH n MATCH (n)-[:Ev]->(x) RETURN x } RETURN n",
      "CREATE (:Ev {x: 1})", "MERGE (:Ev {x: 1})", "MATCH (n:V) SET n:Ev", "MATCH (n:V) REMOVE n:Ev", "MATCH (n:V) CREATE (n)-[:Ev]->(n)", "MATCH (n:V) MERGE (n)-[:Ev]->(n)", "FOREACH (x IN [1] | CREATE (:Ev {x: x}))", "FOREACH (x IN [1] | MERGE (:Ev {x: x}))",
      "UNWIND [1] AS x MATCH (e:Ev) RETURN e", "MATCH (e:`Ev`) RETURN e", "MATCH (n:$(\"Ev\")) RETURN n", "WITH 'Ev' AS l MATCH (n:$(l)) RETURN n", "MATCH (a:V), (e:Ev) RETURN count(*)", "MATCH (a:V) OPTIONAL MATCH (a)-[r:Ev]->(x) RETURN a.id, r",
      "RETURN 1 AS x UNION MATCH (e:Ev) RETURN 1 AS x", "MATCH (n:V) RETURN CASE WHEN EXISTS { (n)-[:Ev]->() } THEN 1 ELSE 0 END AS c", "MATCH (n:V) RETURN [x IN [1] | EXISTS { (:Ev) }] AS c", "MATCH (n:V) WITH n ORDER BY COUNT { (n)-[:Ev]->() } RETURN n",
      "MATCH (n:V) UNWIND [(n)-[:Ev]->() | 1] AS z RETURN z", "MATCH (n:V) DELETE n:Ev", "MATCH (e:ev) RETURN e", "MATCH (n:V) WHERE n.id IN [x IN [1] WHERE EXISTS { MATCH (:Ev) }] RETURN n", "MATCH (n:V) RETURN n { .id, ev: [(n)-[:Ev]->(x) | x.v] } AS m",
      "MATCH (n:V) WHERE any(x IN [1] WHERE EXISTS { (n)-[:Ev]->() }) RETURN n", "MATCH (n:V) RETURN reduce(s = 0, x IN [1] | s + COUNT { (n)-[:Ev]->() }) AS c", "MATCH p = (n:V)-[:E]->(:V) RETURN [r IN relationships(p) WHERE type(r) = 'Ev'] AS c",
      "MATCH (n:V) RETURN size([(n)-[:Ev]->(x) | x]) AS c", "LOAD CSV FROM 'file:///x' AS row MATCH (e:Ev) RETURN e", "MATCH (n) RETURN labels(n) AS l", "CALL db.labels() YIELD label RETURN label", "CALL db.relationshipTypes() YIELD relationshipType RETURN relationshipType"};
    for (String s : stmts) { db.begin(); String r = run("opencypher", s); if (r.startsWith("[]") || r.startsWith("[") ) { /* maybe write; */ } db.rollback();
      String r2 = r.startsWith("THROWS") ? r : null;
      if (r2 == null) { db.begin(); try (ResultSet rs = db.command("opencypher", s)) { int c = 0; while (rs.hasNext()) { rs.next(); c++; } r2 = "rows=" + c; } catch (Throwable e) { r2 = "THROWS " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ').substring(0, Math.min(100, String.valueOf(e.getMessage()).length())); } db.rollback(); }
      System.out.println("RESULT B | " + s + " | " + (r2.startsWith("THROWS") ? (r2.contains("TIMESERIES") ? "REFUSED(timeseries)" : "THROWS-other") : "ANSWERED") + " | " + r2); }
    db.close();
  }
}
