// REMOVE WHEN: see run.sh. InSeek: PR #10353 (Cypher legacy MATCH seeks an index for WHERE n.p IN <list>). Oracle: the same data in a twin type with no index.
// One line per (property type, index kind, list): OK, or DIFF with the ids the indexed and the unindexed type return. Then tx, chained, hierarchy and index-family scenarios.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

public class InSeek {
  static Database db; static int bad = 0, ok = 0;
  static String q(String cy, Map<String, Object> p) {
    try (ResultSet rs = db.query("opencypher", cy, p)) { List<String> out = new ArrayList<>(); while (rs.hasNext()) { Result r = rs.next(); out.add(r.toJSON().toString()); } Collections.sort(out); return out.toString(); }
    catch (Throwable e) { return "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
  }
  static void cmp(String label, String cyIdx, String cyPlain, Map<String, Object> p) {
    String a = q(cyIdx, p), b = q(cyPlain, p);
    if (a.equals(b)) { ok++; System.out.println("OK   " + label + (a.startsWith("ERR") ? "  (both " + a + ")" : "")); }
    else { bad++; System.out.println("DIFF " + label + "\n     indexed : " + a + "\n     plain   : " + b + "\n     query   : " + cyIdx + "  params=" + p); }
  }
  static void sql(String s) { try { db.command("sql", s).close(); } catch (Throwable e) { System.out.println("SQLERR " + s + " -> " + String.valueOf(e.getMessage()).split("\n")[0]); } }
  static void ins(String t, int id, Object v) { db.transaction(() -> { MutableVertex x = db.newVertex(t); x.set("id", id); if (v != null) x.set("p", v); x.save(); }); }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); db = f.create();
    Map<String, List<Object>> data = new LinkedHashMap<>();
    data.put("INTEGER", List.of(0, 1, 2, 3, -1, 2147483647, 1, 2));
    data.put("LONG", List.of(0L, 1L, 2L, 3000000000L, 4294967297L, 9007199254740993L, 1L));
    data.put("SHORT", List.of((short) 0, (short) 1, (short) 2, (short) -1, (short) 1));
    data.put("BYTE", List.of((byte) 0, (byte) 1, (byte) 2, (byte) -1, (byte) 1));
    data.put("DOUBLE", List.of(0.0, 1.0, 1.5, -0.0, 2.0, 1.0, 1e300));
    data.put("FLOAT", List.of(0.0f, 1.0f, 1.1f, 1.5f, 2.0f, 1.5f));
    data.put("DECIMAL", List.of(new BigDecimal("0"), new BigDecimal("1.0"), new BigDecimal("1.50"), new BigDecimal("2"), new BigDecimal("1.5")));
    data.put("STRING", List.of("a", "B", "ab", "", "A", "1", "2", "a", "true", "2020-01-01"));
    data.put("BOOLEAN", List.of(true, false, true));
    data.put("DATE", List.of(LocalDate.of(2020, 1, 1), LocalDate.of(2020, 1, 2), LocalDate.of(1970, 1, 1), LocalDate.of(2020, 1, 1)));
    data.put("DATETIME", List.of(LocalDateTime.of(2020, 1, 1, 0, 0), LocalDateTime.of(2020, 1, 1, 12, 30, 15), LocalDateTime.of(1970, 1, 1, 0, 0), LocalDateTime.of(2020, 1, 1, 12, 30, 15)));
    Map<String, List<List<Object>>> lists = new LinkedHashMap<>();
    List<Object> nul = new ArrayList<>(); nul.add(null);
    List<Object> oneNul = new ArrayList<>(Arrays.asList(1, null));
    lists.put("INTEGER", List.of(List.of(1, 2), List.of(1.0, 2.0), List.of(2.5), List.of("1"), nul, oneNul, List.of(3000000000L), List.of(4294967297L), List.of(true), List.of(), List.of(1, List.of(2)), List.of(1, 1, 1), List.of(-0.0), List.of(2147483647L), List.of(2147483648L), List.of(1L, 2.0f), List.of(new BigDecimal("2.0"), new BigDecimal("3"))));
    lists.put("LONG", List.of(List.of(1, 2), List.of(1.0), List.of(3000000000L), List.of(3000000000.0), List.of(4294967297L), List.of(1L), List.of("1"), List.of(9007199254740993L), List.of(9007199254740992.0), List.of(new BigDecimal("3000000000"))));
    lists.put("SHORT", List.of(List.of(1, 2), List.of(1.0), List.of(65537), List.of(-1L), List.of("1"), List.of((short) 1), List.of(65536)));
    lists.put("BYTE", List.of(List.of(1, 2), List.of(1.0), List.of(257), List.of(-1L), List.of("1"), List.of(256)));
    lists.put("DOUBLE", List.of(List.of(1, 2), List.of(1.0), List.of(1.5), List.of(0), List.of("1.0"), List.of(-0.0), List.of(0.0), List.of(1.5f), List.of(new BigDecimal("1.5")), List.of(Double.NaN), List.of(1e300), List.of(Long.MAX_VALUE)));
    lists.put("FLOAT", List.of(List.of(1.1), List.of(1.1f), List.of(1.5), List.of(1), List.of(2L), List.of(0.0), List.of(new BigDecimal("1.5")), List.of(1.100000023841858)));
    lists.put("DECIMAL", List.of(List.of(1.5), List.of(new BigDecimal("1.5")), List.of(new BigDecimal("1.500")), List.of(1), List.of(1L, 2L), List.of("1.5"), List.of(0), List.of(1.0), List.of(new BigDecimal("2.00"))));
    lists.put("STRING", List.of(List.of("a"), List.of("A"), List.of(1), Arrays.asList("a", null), List.of(""), List.of("a", "B"), List.of(true), List.of("true"), List.of("1"), List.of(1.0), List.of("2020-01-01"), List.of(LocalDate.of(2020, 1, 1)), List.of("ab", "a")));
    lists.put("BOOLEAN", List.of(List.of(true), List.of(false), List.of("true"), List.of(1), List.of(true, false), List.of(0)));
    lists.put("DATE", List.of(List.of(LocalDate.of(2020, 1, 1)), List.of("2020-01-01"), List.of(18262), List.of(18262L), List.of(LocalDateTime.of(2020, 1, 1, 0, 0)), List.of(LocalDate.of(1970, 1, 1)), List.of(0L), List.of(LocalDate.of(2020, 1, 1), LocalDate.of(2020, 1, 2)), List.of(ZonedDateTime.of(2020, 1, 1, 0, 0, 0, 0, ZoneId.of("UTC")))));
    lists.put("DATETIME", List.of(List.of(LocalDateTime.of(2020, 1, 1, 12, 30, 15)), List.of("2020-01-01T12:30:15"), List.of(LocalDate.of(2020, 1, 1)), List.of(ZonedDateTime.of(2020, 1, 1, 12, 30, 15, 0, ZoneId.of("UTC"))), List.of(ZonedDateTime.of(2020, 1, 1, 14, 30, 15, 0, ZoneId.of("+02:00"))), List.of(1577881815000L), List.of(1577881815L), List.of(LocalDateTime.of(2020, 1, 1, 12, 30, 15, 500_000_000)), List.of(LocalDateTime.of(1970, 1, 1, 0, 0)), List.of(Instant.parse("2020-01-01T12:30:15Z")), List.of(new Date(1577881815000L))));
    String[] kinds = {"NOTUNIQUE", "UNIQUE", "NOTUNIQUE_HASH", "UNIQUE_HASH"};
    for (var e : data.entrySet()) {
      String T = e.getKey();
      for (String kind : kinds) {
        String ti = "I_" + T + "_" + kind, tn = "N_" + T + "_" + kind; boolean uniq = kind.startsWith("UNIQUE");
        for (String t : new String[]{ti, tn}) { sql("CREATE VERTEX TYPE " + t); sql("CREATE PROPERTY " + t + ".id INTEGER"); sql("CREATE PROPERTY " + t + ".p " + T); }
        sql("CREATE INDEX ON " + ti + " (p) " + kind);
        try {
          Set<Object> seen = new HashSet<>(); int id = 0;
          for (Object v : e.getValue()) { id++; if (uniq && !seen.add(v)) continue; ins(ti, id, v); ins(tn, id, v); }
          ins(ti, 900, null); ins(tn, 900, null);
        } catch (Throwable x) { System.out.println("LOADERR " + ti + " " + x); continue; }
        int li = 0;
        for (List<Object> l : lists.get(T)) {
          li++;
          cmp(ti + " list#" + li + " " + l, "MATCH (n:" + ti + ") WHERE n.p IN $l RETURN n.id AS id", "MATCH (n:" + tn + ") WHERE n.p IN $l RETURN n.id AS id", Map.of("l", l));
        }
      }
    }
    System.out.println("TYPES PHASE ok=" + ok + " diff=" + bad);
    // literal lists, text forms
    sql("CREATE VERTEX TYPE LI"); sql("CREATE PROPERTY LI.p INTEGER"); sql("CREATE INDEX ON LI (p) NOTUNIQUE"); sql("CREATE VERTEX TYPE LN"); sql("CREATE PROPERTY LN.p INTEGER");
    for (int i = 0; i < 12; i++) { ins("LI", i, i % 5); ins("LN", i, i % 5); }
    String[] lits = {"[1,2]", "[1.0]", "[1.5]", "['1']", "[1, null]", "[]", "[null]", "[1,[2]]", "[1] + [2]", "range(0,2)", "[x IN range(0,3) WHERE x > 1]", "[2-1, 1+1]", "[toInteger('3')]", "[abs(-2)]", "[toFloat(2)]", "[2^1]", "['a','b']", "[true]", "[1] + [null]", "list_concat", "$l"};
    for (String lit : lits) {
      cmp("literal " + lit, "MATCH (n:LI) WHERE n.p IN " + lit + " RETURN n.id AS id", "MATCH (n:LN) WHERE n.p IN " + lit + " RETURN n.id AS id", Map.of("l", List.of(1, 2)));
      cmp("NOT " + lit, "MATCH (n:LI) WHERE NOT n.p IN " + lit + " RETURN n.id AS id", "MATCH (n:LN) WHERE NOT n.p IN " + lit + " RETURN n.id AS id", Map.of("l", List.of(1, 2)));
      cmp("OR/AND " + lit, "MATCH (n:LI) WHERE (n.p IN " + lit + " OR n.id = 7) AND n.id > 1 RETURN n.id AS id", "MATCH (n:LN) WHERE (n.p IN " + lit + " OR n.id = 7) AND n.id > 1 RETURN n.id AS id", Map.of("l", List.of(1, 2)));
      cmp("AND-chain " + lit, "MATCH (n:LI) WHERE n.id > 1 AND n.p IN " + lit + " AND n.id < 10 RETURN n.id AS id", "MATCH (n:LN) WHERE n.id > 1 AND n.p IN " + lit + " AND n.id < 10 RETURN n.id AS id", Map.of("l", List.of(1, 2)));
      cmp("props-map " + lit, "MATCH (n:LI {id: 3}) WHERE n.p IN " + lit + " RETURN n.id AS id", "MATCH (n:LN {id: 3}) WHERE n.p IN " + lit + " RETURN n.id AS id", Map.of("l", List.of(1, 2)));
      cmp("p-in-map " + lit, "MATCH (n:LI {p: 1}) WHERE n.p IN " + lit + " RETURN n.id AS id", "MATCH (n:LN {p: 1}) WHERE n.p IN " + lit + " RETURN n.id AS id", Map.of("l", List.of(1, 2)));
      cmp("LIMIT " + lit, "MATCH (n:LI) WHERE n.p IN " + lit + " RETURN count(n) AS c", "MATCH (n:LN) WHERE n.p IN " + lit + " RETURN count(n) AS c", Map.of("l", List.of(1, 2)));
    }
    System.out.println("LITERAL PHASE ok=" + ok + " diff=" + bad);
    db.close(); f.close();
  }
}
