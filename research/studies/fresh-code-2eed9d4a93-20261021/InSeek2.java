// REMOVE WHEN: see run.sh. InSeek2: PR #10353 scenarios: is the seek used (EXPLAIN), uncommitted writes, same-statement writes, chained/OPTIONAL MATCH with row-dependent lists,
// hierarchy, multi-label, other index families, many keys with LIMIT. Oracle: a twin type with no index.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class InSeek2 {
  static Database db; static int bad = 0, ok = 0;
  static String q(String cy, Map<String, Object> p) {
    try (ResultSet rs = db.query("opencypher", cy, p)) { List<String> out = new ArrayList<>(); while (rs.hasNext()) { Result r = rs.next(); out.add(r.toJSON().toString()); } Collections.sort(out); return out.toString(); }
    catch (Throwable e) { return "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
  }
  static String cmd(String cy, Map<String, Object> p) {
    try (ResultSet rs = db.command("opencypher", cy, p)) { List<String> out = new ArrayList<>(); while (rs.hasNext()) { Result r = rs.next(); out.add(r.toJSON().toString()); } Collections.sort(out); return out.toString(); }
    catch (Throwable e) { return "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
  }
  static void rep(String label, String a, String b, String query) {
    if (a.equals(b)) { ok++; System.out.println("OK   " + label + (a.startsWith("ERR") ? " (both " + a + ")" : "")); }
    else { bad++; System.out.println("DIFF " + label + "\n     indexed : " + a + "\n     plain   : " + b + "\n     query   : " + query); }
  }
  static void cmp(String label, String cy, Map<String, Object> p) { rep(label, q(cy, p), q(cy.replace("IX", "PL"), p), cy); }
  static void sql(String s) { try { db.command("sql", s).close(); } catch (Throwable e) { System.out.println("SQLERR " + s + " -> " + String.valueOf(e.getMessage()).split("\n")[0]); } }
  static void ins(String t, int id, Object... kv) { MutableVertex x = db.newVertex(t); x.set("id", id); for (int i = 0; i < kv.length; i += 2) x.set((String) kv[i], kv[i + 1]); x.save(); }
  static void both(String base, int id, Object... kv) { ins(base.replace("IX", "IX"), id, kv); ins(base.replace("IX", "PL"), id, kv); }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); db = f.create();
    // EXPLAIN: is the seek used
    sql("CREATE VERTEX TYPE E1"); sql("CREATE PROPERTY E1.p INTEGER"); sql("CREATE INDEX ON E1 (p) NOTUNIQUE");
    for (String ex : new String[]{"MATCH (n:E1) WHERE n.p IN [1,2] RETURN n", "MATCH (n:E1) WHERE n.p IN $l RETURN n", "MATCH (a:E1) OPTIONAL MATCH (b:E1) WHERE b.p IN [1,2] RETURN a, b"})
      try (ResultSet rs = db.query("opencypher", "EXPLAIN " + ex, Map.of("l", List.of(1, 2)))) { StringBuilder sb = new StringBuilder(); while (rs.hasNext()) sb.append(rs.next().toJSON()); System.out.println("EXPLAIN " + ex + " -> " + sb.toString().replace("\\n", " | ")); } catch (Throwable e) { System.out.println("EXPLAIN-ERR " + e); }
    // pair types
    for (String pre : new String[]{"IX", "PL"}) {
      sql("CREATE VERTEX TYPE " + pre + "A"); sql("CREATE PROPERTY " + pre + "A.p INTEGER"); sql("CREATE PROPERTY " + pre + "A.q STRING");
      sql("CREATE VERTEX TYPE " + pre + "B EXTENDS " + pre + "A");
      sql("CREATE VERTEX TYPE " + pre + "C"); sql("CREATE PROPERTY " + pre + "C.p INTEGER");
      sql("CREATE VERTEX TYPE " + pre + "S"); sql("CREATE VERTEX TYPE " + pre + "M BUCKETS 4"); sql("CREATE PROPERTY " + pre + "M.p INTEGER");
      sql("CREATE EDGE TYPE " + pre + "E");
    }
    sql("CREATE INDEX ON IXA (p) NOTUNIQUE");           // parent indexed (covers subtype B)
    sql("CREATE INDEX ON IXC (p) UNIQUE");
    sql("CREATE INDEX ON IXM (p) NOTUNIQUE");
    db.transaction(() -> {
      for (int i = 0; i < 10; i++) { both("IXA", i, "p", i % 4, "q", "s" + i); both("IXB", 100 + i, "p", i % 4, "q", "b" + i); both("IXC", i, "p", i); }
      for (int i = 0; i < 3000; i++) both("IXM", i, "p", i % 1500);
      both("IXS", 0, "vals", List.of(1, 2)); both("IXS", 1, "vals", List.of()); both("IXS", 2); both("IXS", 3, "vals", Arrays.asList(3, null)); both("IXS", 4, "vals", List.of(0, 1, 2, 3, 99)); both("IXS", 5, "vals", List.of(7), "other", List.of(2));
    });
    String[] qs = {
      "MATCH (n:IXA) WHERE n.p IN [1,2] RETURN n.id AS id",
      "MATCH (n:IXB) WHERE n.p IN [1,2] RETURN n.id AS id",
      "MATCH (n:IXA:IXB) WHERE n.p IN [1,2] RETURN n.id AS id",
      "MATCH (n:IXA) WHERE n.p IN $l AND n.q IN ['s1','b1','s2'] RETURN n.id AS id",
      "MATCH (n:IXA) WHERE n.p IN [0,1] AND n.p IN [1,2] RETURN n.id AS id",
      "MATCH (n:IXC) WHERE n.p IN range(0,20) RETURN n.id AS id",
      "MATCH (n:IXC) WHERE n.p IN $l RETURN n.id AS id ORDER BY n.id DESC SKIP 1 LIMIT 3",
      "MATCH (n:IXC) WHERE n.p IN [1,1,1,2,2] RETURN count(n) AS c",
      "MATCH (n:IXC) WHERE n.p IN [1,2] RETURN DISTINCT n.p AS p",
      "MATCH (n:IXM) WHERE n.p IN range(0,1499) RETURN count(n) AS c",
      "MATCH (n:IXM) WHERE n.p IN range(0,1499) RETURN n.id AS id LIMIT 7",
      "MATCH (n:IXM) WHERE n.p IN range(0,1499) WITH n LIMIT 5 RETURN count(n) AS c",
      "MATCH (n:IXM) WHERE n.p IN range(0,20000) RETURN count(DISTINCT n.p) AS c",
      "MATCH (s:IXS) OPTIONAL MATCH (b:IXC) WHERE b.p IN s.vals RETURN s.id AS sid, collect(b.id) AS bs",
      "MATCH (s:IXS) MATCH (b:IXC) WHERE b.p IN s.vals RETURN s.id AS sid, b.id AS bid",
      "MATCH (s:IXS) MATCH (b:IXC) WHERE b.p IN s.vals OR s.id = 2 RETURN s.id AS sid, b.id AS bid",
      "MATCH (s:IXS) MATCH (b:IXC) WHERE b.p IN s.vals + s.other RETURN s.id AS sid, b.id AS bid",
      "MATCH (s:IXS) MATCH (b:IXC) WHERE b.p IN [s.id, s.id + 1] RETURN s.id AS sid, b.id AS bid",
      "MATCH (s:IXS) MATCH (b:IXC) WHERE b.p IN [b.id, s.id] RETURN s.id AS sid, b.id AS bid",
      "MATCH (s:IXS) MATCH (b:IXC) WHERE b.p IN [x IN s.vals WHERE x > 0] RETURN s.id AS sid, b.id AS bid",
      "MATCH (s:IXS) MATCH (b:IXC) WHERE b.p IN [x IN range(0,5) WHERE x = s.id] RETURN s.id AS sid, b.id AS bid",
      "UNWIND [[1,2],[3],[],null,[1,1]] AS l MATCH (b:IXC) WHERE b.p IN l RETURN l, b.id AS bid",
      "UNWIND [1,2,3] AS k MATCH (b:IXC) WHERE b.p IN [k] RETURN k, b.id AS bid",
      "UNWIND [1,2,3] AS k MATCH (b:IXC)-[:IXE]->(c:IXC) WHERE b.p IN [k] RETURN k, b.id AS bid",
      "MATCH (a:IXC) MATCH (b:IXC) WHERE b.p IN [a.p + 1] AND a.p < 3 RETURN a.id AS aid, b.id AS bid",
      "MATCH (a:IXC), (b:IXC) WHERE b.p IN [a.p + 1] AND a.p < 3 RETURN a.id AS aid, b.id AS bid",
      "MATCH (a:IXC) WHERE a.p < 3 WITH a MATCH (b:IXC) WHERE b.p IN [a.p, a.p + 1, null] RETURN a.id AS aid, b.id AS bid",
      "MATCH (a:IXC) WHERE a.p < 3 OPTIONAL MATCH (b:IXC) WHERE b.p IN [a.p, a.p + 5] AND b.id <> a.id RETURN a.id AS aid, collect(b.id) AS bs",
      "MATCH (a:IXC) WHERE a.p IN [1,2] OPTIONAL MATCH (b:IXC) WHERE b.p IN [a.p, a.p + 5] RETURN a.id AS aid, count(b) AS c",
      "MATCH (n:IXA) WHERE n.p IN [1,2] RETURN n.p AS p, count(*) AS c",
      "MATCH (n:IXA) WHERE n.p IN $l RETURN labels(n) AS lbl, n.id AS id",
      "MATCH (n) WHERE n.p IN [1,2] RETURN count(n) AS c",
      "MATCH (n:IXC) WHERE n.p IN null RETURN n.id AS id",
      "MATCH (n:IXC) WHERE n.p IN 5 RETURN n.id AS id",
      "MATCH (n:IXC) WHERE n.p IN 'abc' RETURN n.id AS id",
      "MATCH (n:IXC) WHERE n.p IN [[1],[2]] RETURN n.id AS id",
      "MATCH (n:IXC) WHERE n.p IN [{a:1}] RETURN n.id AS id",
    };
    for (String s : qs) cmp(s, s, Map.of("l", List.of(1, 2, 3)));
    System.out.println("READ PHASE ok=" + ok + " diff=" + bad);
    // transactional scenarios: apply the same mutations to the indexed and plain type, then query before commit
    String[] muts = {
      "CREATE (:XX {id: 100, p: 7})",
      "MATCH (n:XX {id: 3}) SET n.p = 8",
      "MATCH (n:XX {id: 3}) DELETE n",
      "MATCH (n:XX) WHERE n.p = 1 SET n.p = 9",
      "MATCH (n:XX {id: 3}) REMOVE n.p",
      "MERGE (n:XX {id: 100}) SET n.p = 7",
      "MATCH (n:XX {id: 3}) SET n.p = 9 WITH n MATCH (m:XX) WHERE m.p IN [1, 9] RETURN count(m) AS inner",
      "CREATE (:XX {id: 100, p: 7}) WITH 1 AS x MATCH (m:XX) WHERE m.p IN [7, 3] RETURN count(m) AS inner",
      "MATCH (n:XX {id: 3}) DETACH DELETE n WITH 1 AS x MATCH (m:XX) WHERE m.p IN [3] RETURN count(m) AS inner",
      "MATCH (n:XX {id: 3}) SET n.p = null WITH 1 AS x MATCH (m:XX) WHERE m.p IN [3, null] RETURN count(m) AS inner",
    };
    int mi = 0;
    for (String mut : muts) {
      mi++;
      String[] res = new String[2];
      for (int k = 0; k < 2; k++) {
        String T = k == 0 ? "IXT" : "PLT"; String m = mut.replace("XX", T);
        sql("CREATE VERTEX TYPE " + T + mi); sql("CREATE PROPERTY " + T + mi + ".p INTEGER"); if (k == 0) sql("CREATE INDEX ON " + T + mi + " (p) NOTUNIQUE");
        m = m.replace(T, T + mi);
        final String mm = m, TT = T + mi;
        db.transaction(() -> { for (int i = 0; i < 6; i++) ins(TT, i, "p", i % 4); });
        db.begin();
        StringBuilder sb = new StringBuilder();
        sb.append("mut=").append(cmd(mm, Map.of()));
        sb.append(" in-tx IN[1,9,7,8,3]=").append(q("MATCH (n:" + TT + ") WHERE n.p IN [1,9,7,8,3] RETURN n.id AS id, n.p AS p", Map.of()));
        sb.append(" in-tx IN$l=").append(q("MATCH (n:" + TT + ") WHERE n.p IN $l RETURN n.id AS id", Map.of("l", List.of(0, 7, 8, 9))));
        db.rollback();
        sb.append(" after-rollback=").append(q("MATCH (n:" + TT + ") WHERE n.p IN [1,9,7,8,3,0] RETURN n.id AS id", Map.of()));
        db.begin(); cmd(mm, Map.of()); db.commit();
        sb.append(" after-commit=").append(q("MATCH (n:" + TT + ") WHERE n.p IN [1,9,7,8,3,0] RETURN n.id AS id", Map.of()));
        res[k] = sb.toString();
      }
      rep("tx " + mi + " " + mut, res[0], res[1], mut);
    }
    // other index families on a STRING property
    String[][] fam = {{"FULL_TEXT", "FULL_TEXT"}, {"NOTUNIQUE", "NOTUNIQUE"}};
    for (String[] fm : fam) {
      String ti = "FI" + fm[0], tn = "FN" + fm[0];
      for (String t : new String[]{ti, tn}) { sql("CREATE VERTEX TYPE " + t); sql("CREATE PROPERTY " + t + ".s STRING"); }
      sql("CREATE INDEX ON " + ti + " (s) " + fm[1]);
      db.transaction(() -> { String[] v = {"hello world", "hello", "world", "Hello World", "the quick brown fox", "quick", "", "a b"}; for (int i = 0; i < v.length; i++) { ins(ti, i, "s", v[i]); ins(tn, i, "s", v[i]); } });
      for (String lst : new String[]{"['hello world']", "['hello']", "['world','quick']", "['Hello World']", "['a b']", "['the quick brown fox','x']", "['']"})
        rep("family " + fm[0] + " " + lst, q("MATCH (n:" + ti + ") WHERE n.s IN " + lst + " RETURN n.id AS id", Map.of()), q("MATCH (n:" + tn + ") WHERE n.s IN " + lst + " RETURN n.id AS id", Map.of()), lst);
    }
    // list index BY ITEM and multi-property index
    sql("CREATE VERTEX TYPE LI1"); sql("CREATE VERTEX TYPE LN1"); sql("CREATE PROPERTY LI1.tags LIST"); sql("CREATE PROPERTY LN1.tags LIST"); sql("CREATE INDEX ON LI1 (tags BY ITEM) NOTUNIQUE");
    sql("CREATE VERTEX TYPE CI1"); sql("CREATE VERTEX TYPE CN1"); for (String t : new String[]{"CI1", "CN1"}) { sql("CREATE PROPERTY " + t + ".a INTEGER"); sql("CREATE PROPERTY " + t + ".b INTEGER"); } sql("CREATE INDEX ON CI1 (a, b) NOTUNIQUE");
    db.transaction(() -> { for (int i = 0; i < 6; i++) { ins("LI1", i, "tags", List.of("x" + i, "y")); ins("LN1", i, "tags", List.of("x" + i, "y")); ins("CI1", i, "a", i % 2, "b", i % 3); ins("CN1", i, "a", i % 2, "b", i % 3); } });
    rep("by-item IN ['y']", q("MATCH (n:LI1) WHERE n.tags IN ['y'] RETURN n.id AS id", Map.of()), q("MATCH (n:LN1) WHERE n.tags IN ['y'] RETURN n.id AS id", Map.of()), "");
    rep("by-item IN [['x1','y']]", q("MATCH (n:LI1) WHERE n.tags IN [['x1','y']] RETURN n.id AS id", Map.of()), q("MATCH (n:LN1) WHERE n.tags IN [['x1','y']] RETURN n.id AS id", Map.of()), "");
    rep("composite a IN", q("MATCH (n:CI1) WHERE n.a IN [0] AND n.b IN [1,2] RETURN n.id AS id", Map.of()), q("MATCH (n:CN1) WHERE n.a IN [0] AND n.b IN [1,2] RETURN n.id AS id", Map.of()), "");
    // heap budget: many LIMIT queries over a large IN list, then a full one: still works
    String last = "";
    try { for (int i = 0; i < 300; i++) last = q("MATCH (n:IXM) WHERE n.p IN range(0,1499) RETURN n.id AS id LIMIT 1", Map.of()); for (int i = 0; i < 300; i++) { try (ResultSet rs = db.query("opencypher", "MATCH (n:IXM) WHERE n.p IN range(0,1499) RETURN n.id AS id", Map.of())) { rs.next(); } } last = q("MATCH (n:IXM) WHERE n.p IN range(0,1499) RETURN count(n) AS c", Map.of()); } catch (Throwable e) { last = "ERR " + e; }
    System.out.println("HEAP after 600 abandoned seeks: " + last);
    System.out.println("TOTAL ok=" + ok + " diff=" + bad);
    db.close(); f.close();
  }
}
