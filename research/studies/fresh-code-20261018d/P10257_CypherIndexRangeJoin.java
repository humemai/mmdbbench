// REMOVE WHEN: candidates filed or dropped. PR 10257 (last two commits): openCypher index range scans (read first when the statement writes the key), prefix seeks and IndexNestedLoopJoin under SET, and range/join reads. Type A has indexes, type B holds identical data without them; B (and a Java filter for pure ranges) is the oracle.
import com.arcadedb.database.*;
import java.util.*;
import com.arcadedb.graph.*;

public class P10257_CypherIndexRangeJoin {
  static Database db; static int bad = 0, total = 0; static final int N = 60;
  static void res(String name, Object exp, Object got) {
    total++; boolean ok = Objects.equals(String.valueOf(exp), String.valueOf(got)); if (!ok) bad++;
    System.out.println("RESULT " + name + " | " + exp + " | " + got + " | " + (ok ? "ok" : "BAD"));
  }
  static void ddl(String s) { try { db.command("sql", s).close(); } catch (Exception e) { System.out.println("INFO ddl `" + s + "` EXC " + e.getMessage()); } }
  static String cy(String q, Map<String, Object> p, boolean sorted) {
    List<String> out = new ArrayList<>();
    try {
      Object r0 = null;
      try (var rs = p == null ? db.command("opencypher", q) : db.command("opencypher", q, p)) {
        while (rs.hasNext()) { var r = rs.next(); StringBuilder b = new StringBuilder(); for (String n : new TreeSet<>(r.getPropertyNames())) b.append(n).append('=').append(String.valueOf((Object) r.getProperty(n))).append(','); out.add(b.toString()); }
      }
    } catch (Throwable e) { return "EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ").substring(0, Math.min(150, String.valueOf(e.getMessage()).length())); }
    if (sorted) Collections.sort(out);
    return out.toString();
  }
  static void reset() {
    for (String L : new String[]{"A", "B"}) db.transaction(() -> db.command("opencypher", "MATCH (n:" + L + ") DETACH DELETE n").close());
    for (String L : new String[]{"A", "B"}) {
      db.transaction(() -> {
        RID[] r = new RID[N];
        for (int i = 0; i < N; i++) {
          MutableVertex v = db.newVertex(L); v.set("id", i); if (i % 7 != 0) v.set("k", i % 12); v.set("q", i % 9); v.set("m", (i % 10) * 0.5); v.set("g", i % 4); v.set("k2", i % 6); v.set("s", "s" + i % 5); v.save(); r[i] = v.getIdentity();
        }
        for (int i = 0; i < N; i++) { r[i].asVertex().newEdge("R" + L, r[(i * 3 + 1) % N].asVertex()).save(); r[i].asVertex().newEdge("R" + L, r[(i + 5) % N].asVertex()).save(); }
      });
    }
  }
  static String fill(String q, String L) { return q.replace("%L", L).replace("%R", "R" + L); }
  static String state(String L) { return cy("MATCH (n:" + L + ") RETURN n.id AS id, n.k AS k, n.q AS q, n.m AS m, n.k2 AS k2 ORDER BY id", null, false); }

  public static void main(String[] args) {
    DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    for (String L : new String[]{"A", "B"}) {
      ddl("CREATE VERTEX TYPE " + L); ddl("CREATE EDGE TYPE R" + L);
      ddl("CREATE PROPERTY " + L + ".id INTEGER"); ddl("CREATE PROPERTY " + L + ".k INTEGER"); ddl("CREATE PROPERTY " + L + ".q INTEGER"); ddl("CREATE PROPERTY " + L + ".m DOUBLE");
      ddl("CREATE PROPERTY " + L + ".g INTEGER"); ddl("CREATE PROPERTY " + L + ".k2 INTEGER"); ddl("CREATE PROPERTY " + L + ".s STRING");
    }
    ddl("CREATE INDEX ON A (k) NOTUNIQUE"); ddl("CREATE INDEX ON A (q) NOTUNIQUE"); ddl("CREATE INDEX ON A (m) NOTUNIQUE"); ddl("CREATE INDEX ON A (g, k2) NOTUNIQUE"); ddl("CREATE INDEX ON A (id) UNIQUE");
    reset();
    // data copy in Java for the pure-range oracle
    Double[][] data = new Double[N][3]; // k, q, m
    for (int i = 0; i < N; i++) { data[i][0] = i % 7 != 0 ? (double) (i % 12) : null; data[i][1] = (double) (i % 9); data[i][2] = (i % 10) * 0.5; }
    String[] props = { "k", "q", "m" };
    Object[][] los = { {">", 2}, {">=", 2}, {">", 2.5}, {">=", 2.5}, {">=", 0}, {null, null} };
    Object[][] his = { {"<", 8}, {"<=", 8}, {"<", 7.5}, {"<=", 7.5}, {"<", 0}, {null, null} };
    for (int pi = 0; pi < 3; pi++) for (Object[] lo : los) for (Object[] hi : his) {
      if (lo[0] == null && hi[0] == null) continue;
      StringBuilder w = new StringBuilder(); if (lo[0] != null) w.append("n.").append(props[pi]).append(' ').append(lo[0]).append(' ').append(lo[1]); if (hi[0] != null) { if (w.length() > 0) w.append(" AND "); w.append("n.").append(props[pi]).append(' ').append(hi[0]).append(' ').append(hi[1]); }
      TreeSet<Integer> exp = new TreeSet<>();
      for (int i = 0; i < N; i++) { Double v = data[i][pi]; if (v == null) continue;
        boolean ok = true; if (lo[0] != null) { double b = ((Number) lo[1]).doubleValue(); ok &= lo[0].equals(">") ? v > b : v >= b; } if (hi[0] != null) { double b = ((Number) hi[1]).doubleValue(); ok &= hi[0].equals("<") ? v < b : v <= b; }
        if (ok) exp.add(i); }
      String name = "range " + w;
      String qa = "MATCH (n:A) WHERE " + w + " RETURN n.id AS id", qb = qa.replace("(n:A)", "(n:B)");
      String ga = cy(qa, null, true), gb = cy(qb, null, true);
      List<String> es = new ArrayList<>(); for (int i : exp) es.add("id=" + i + ","); Collections.sort(es);
      res(name + " [index vs Java filter]", es, ga); res(name + " [no index vs Java filter]", es, gb);
      // ordered, descending and ascending, tie-break id
      for (String dir : new String[]{"ASC", "DESC"}) {
        String oq = "MATCH (n:%L) WHERE " + w + " RETURN n.id AS id, n." + props[pi] + " AS v ORDER BY n." + props[pi] + " " + dir + ", n.id";
        res(name + " ORDER BY " + dir + " (A vs B)", cy(fill(oq, "B"), null, false), cy(fill(oq, "A"), null, false));
        res(name + " ORDER BY " + dir + " LIMIT 7 (A vs B)", cy(fill(oq + " LIMIT 7", "B"), null, false), cy(fill(oq + " LIMIT 7", "A"), null, false));
      }
    }
    // parameters and null bounds
    for (String[] c : new String[][]{{"n.k > $p", "null"}, {"n.k >= $p AND n.k <= $p2", "null"}, {"n.k < $p", "3.5"}, {"n.q >= $p", "2"}, {"n.m > $p", "2"}}) {
      Map<String, Object> p = new HashMap<>(); p.put("p", c[1].equals("null") ? null : (c[1].contains(".") ? (Object) Double.valueOf(c[1]) : (Object) Integer.valueOf(c[1]))); p.put("p2", 9);
      String q = "MATCH (n:%L) WHERE " + c[0] + " RETURN n.id AS id";
      res("param " + c[0] + " p=" + c[1], cy(fill(q, "B"), p, true), cy(fill(q, "A"), p, true));
    }
    // joins and read patterns
    String[] reads = {
      "MATCH (a:%L)-[:%R]->(b:%L), (c:%L) WHERE c.k = b.k RETURN a.id AS a, b.id AS b, c.id AS c",
      "MATCH (a:%L), (b:%L) WHERE a.k = b.k AND a.id < b.id RETURN a.id AS a, b.id AS b",
      "MATCH (a:%L), (b:%L) WHERE b.k > a.k AND b.k <= a.k + 2 AND a.id < 15 RETURN a.id AS a, b.id AS b",
      "MATCH (a:%L {g: 1}), (b:%L {g: a.g, k2: 3}) RETURN a.id AS a, b.id AS b",
      "MATCH (a:%L), (b:%L {g: a.g}) WHERE a.id < 6 RETURN a.id AS a, b.id AS b",
      "MATCH (a:%L) OPTIONAL MATCH (b:%L) WHERE b.k = a.k + 1 RETURN a.id AS a, b.id AS b",
      "MATCH (a:%L) OPTIONAL MATCH (a)-[:%R]->(b:%L) WHERE b.k > 5 RETURN a.id AS a, b.id AS b",
      "MATCH (a:%L) WHERE a.k >= 2 OPTIONAL MATCH (b:%L {g: a.g, k2: a.k2}) RETURN a.id AS a, b.id AS b",
      "MATCH (a:%L)-[:%R]->(b:%L) WHERE a.k > 2 MATCH (b)-[:%R]->(c:%L) WHERE c.k <= 7 RETURN a.id AS a, b.id AS b, c.id AS c",
      "MATCH (a:%L) WHERE a.k >= 2 MATCH (b:%L) WHERE b.k <= a.k AND b.q = a.q RETURN a.id AS a, b.id AS b",
      "MATCH (a:%L) WHERE a.k > 3 MATCH (b:%L) WHERE b.m >= a.m AND b.id > a.id AND b.q < 2 RETURN a.id AS a, b.id AS b",
      "MATCH (a:%L)-[:%R]->(b:%L) MATCH (c:%L) WHERE c.q = b.q AND c.k > a.k RETURN a.id AS a, b.id AS b, c.id AS c",
      "MATCH (a:%L), (c:%L) WHERE c.m = a.q * 0.5 RETURN a.id AS a, c.id AS c",
      "MATCH (a:%L) WHERE a.q IN [1,2,3] MATCH (b:%L) WHERE b.k IN [a.q, a.q + 1] RETURN a.id AS a, b.id AS b",
      "MATCH (a:%L), (b:%L) WHERE a.k = b.k AND a.k IS NULL RETURN a.id AS a, b.id AS b",
      "MATCH (a:%L) OPTIONAL MATCH (b:%L) WHERE b.k = a.k RETURN a.id AS a, count(b) AS c",
    };
    for (String q : reads) res("read " + q.replace("%L", "L").replace("%R", "R"), cy(fill(q, "B"), null, true), cy(fill(q, "A"), null, true));
    for (String q : new String[]{"MATCH (n:A) WHERE n.k > 2 SET n.k = n.k + 1000", "MATCH (a:A), (c:A {g: a.g}) WHERE a.id < 3 SET c.k2 = c.k2 + 1000", "MATCH (a:A)-[:RA]->(b:A), (c:A) WHERE c.k = b.k RETURN a.id", "MATCH (a:A {g: 1}), (b:A {g: a.g, k2: 3}) RETURN a.id", "MATCH (a:A) WHERE a.k >= 2 MATCH (b:A) WHERE b.k <= a.k AND b.q = a.q RETURN a.id"}) {
      try (var rs = db.command("opencypher", "EXPLAIN " + q)) { StringBuilder b = new StringBuilder(); while (rs.hasNext()) { var r = rs.next(); for (String n : r.getPropertyNames()) b.append(String.valueOf((Object) r.getProperty(n))).append(" "); } System.out.println("INFO explain `" + q + "`: " + b.toString().replace("\n", " / ").replaceAll("\\s+", " ")); } catch (Throwable e) { System.out.println("INFO explain EXC " + e); }
    }
    // write statements: state after, and rows returned
    String[] writes = {
      "MATCH (n:%L) WHERE n.k > 2 SET n.k = n.k + 1000",
      "MATCH (n:%L) WHERE n.k >= 2 AND n.k <= 8 SET n.k = n.k - 100",
      "MATCH (n:%L) WHERE n.k > 2 SET n.k = n.k + 1000 RETURN n.id AS id, n.k AS k",
      "MATCH (n:%L) WHERE n.k > 2 AND n.k < 9 SET n.k = n.k + 1 RETURN count(*) AS c",
      "MATCH (n:%L) WHERE n.k <= 5 SET n.k = n.k - 1 RETURN n.id AS id",
      "MATCH (n:%L) WHERE n.q >= 3 SET n.q = n.q + 1000",
      "MATCH (n:%L) WHERE n.m > 1.0 SET n.m = n.m + 100.5",
      "MATCH (n:%L) WHERE n.k > 2 REMOVE n.k",
      "MATCH (n:%L) WHERE n.k > 2 SET n.k = null",
      "MATCH (n:%L) WHERE n.k > 2 SET n += {k: n.k + 50, q: n.q + 50}",
      "MATCH (n:%L) WHERE n.k > 2 SET n = {id: n.id, k: n.k + 50}",
      "MATCH (n:%L) WHERE n.k IN [1,2,3,4] SET n.k = n.k + 1",
      "MATCH (n:%L) WHERE n.k > 2 WITH n SET n.k = n.k + 1000 RETURN count(n) AS c",
      "MATCH (n:%L) WHERE n.k > 2 SET n.k = n.k + 1000 RETURN n.id AS id ORDER BY n.k DESC, n.id LIMIT 5",
      "MATCH (n:%L) WHERE n.k > 2 WITH n ORDER BY n.k DESC LIMIT 10 SET n.k = n.k + 1000",
      "MATCH (n:%L) WHERE n.k > 2 SET n.k = n.k + 1000, n.q = n.q + 1000",
      "MATCH (n:%L) WHERE n.k > 2 SET n.q = n.k + 1000",
      "MATCH (n:%L) WHERE n.k > 2 SET n.s = 'z'",
      "MATCH (n:%L {g: 1}) SET n.k2 = n.k2 + 1000",
      "MATCH (n:%L {g: 1}) SET n.k2 = n.k2 - 1000",
      "MATCH (n:%L {g: 1, k2: 3}) SET n.k2 = n.k2 + 1000",
      "MATCH (n:%L) WHERE n.g = 2 AND n.k2 > 1 SET n.k2 = n.k2 + 1000",
      "MATCH (a:%L {id: 3})-[:%R]->(b:%L) WHERE b.k > 1 SET b.k = b.k + 1000",
      "MATCH (a:%L)-[:%R]->(b:%L) WHERE b.k > 3 SET b.k = b.k + 1000",
      "MATCH (a:%L)-[:%R]->(b:%L) WHERE a.k > 3 SET a.k = a.k + 1000 RETURN count(*) AS c",
      "MATCH (a:%L {id: 2}), (c:%L {g: a.g}) SET c.k2 = c.k2 + 1000",
      "MATCH (a:%L), (c:%L {g: a.g}) WHERE a.id < 3 SET c.k2 = c.k2 + 1000 RETURN count(*) AS c",
      "MATCH (a:%L) WHERE a.id < 8 MATCH (c:%L {g: a.g, k2: 0}) SET c.k2 = 5",
      "MATCH (a:%L), (c:%L) WHERE c.k = a.k AND a.id < 10 SET c.k = c.k + 1000",
      "MATCH (a:%L), (c:%L) WHERE c.k > a.k AND a.id < 4 SET c.k = c.k + 1000 RETURN count(*) AS c",
      "MATCH (a:%L) WHERE a.id < 8 OPTIONAL MATCH (c:%L {g: a.g}) SET c.k2 = coalesce(c.k2, 0) + 1000",
      "MATCH (a:%L) WHERE a.k > 2 MATCH (b:%L) WHERE b.k <= a.k + 1 AND b.id < 5 SET b.k = b.k + 1000",
      "MERGE (n:%L {id: 5}) ON MATCH SET n.k = n.k + 1000 ON CREATE SET n.k = 1",
      "MATCH (n:%L) WHERE n.k > 2 MERGE (m:%L {id: n.id + 1000}) ON CREATE SET m.k = n.k + 1000",
      "MATCH (n:%L) WHERE n.k > 6 SET n.k = n.k + 1000 WITH n MATCH (m:%L) WHERE m.k > 2 AND m.id < 5 SET m.k = m.k + 1",
      "MATCH (n:%L) WHERE n.k > 2 CALL { WITH n SET n.k = n.k + 1000 }",
      "MATCH (n:%L) WHERE n.k > 2 FOREACH (x IN [1] | SET n.k = n.k + 1000)",
      "MATCH (n:%L) WHERE n.k > 2 SET n.k = CASE WHEN n.id % 2 = 0 THEN n.k + 1000 ELSE n.k - 1000 END",
      "MATCH (n:%L) WHERE n.k > 2 AND n.k < 5 CREATE (m:%L {id: n.id + 2000, k: n.k + 1})",
      "MATCH (n:%L) WHERE n.k > 2 DETACH DELETE n",
      "MATCH (n:%L) WHERE n.k >= 0 SET n.k = n.k + 1 SET n.k = n.k + 1",
    };
    for (String w : writes) {
      String name = "write " + w.replace("%L", "L").replace("%R", "R");
      String[] st = new String[2], rows = new String[2];
      for (int v = 0; v < 2; v++) { String L = v == 0 ? "A" : "B"; reset(); long t0 = System.currentTimeMillis();
        final String q = fill(w, L); final String[] rr = new String[1];
        try { db.transaction(() -> rr[0] = cy(q, null, true)); } catch (Throwable e) { rr[0] = "EXC tx " + e.getClass().getSimpleName(); }
        rows[v] = rr[0]; st[v] = state(L); if (System.currentTimeMillis() - t0 > 20000) System.out.println("INFO slow " + name + " " + L + " " + (System.currentTimeMillis() - t0) + " ms"); }
      res(name + " [rows A vs B]", rows[1], rows[0]); res(name + " [state A vs B]", st[1], st[0]);
    }
    // auto-commit (no explicit tx) variant of the main write forms
    for (String w : new String[]{ "MATCH (n:%L) WHERE n.k > 2 SET n.k = n.k + 1000", "MATCH (n:%L {g: 1}) SET n.k2 = n.k2 + 1000", "MATCH (a:%L), (c:%L {g: a.g}) WHERE a.id < 3 SET c.k2 = c.k2 + 1000" }) {
      String[] st = new String[2];
      for (int v = 0; v < 2; v++) { String L = v == 0 ? "A" : "B"; reset(); cy(fill(w, L), null, true); st[v] = state(L); }
      res("autocommit " + w.replace("%L", "L"), st[1], st[0]);
    }
    System.out.println("SUMMARY total=" + total + " bad=" + bad);
    db.close();
  }
}
