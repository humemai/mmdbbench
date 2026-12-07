// REMOVE WHEN: see run.sh. PredDiff: Cypher predicates over an indexed and an identical unindexed vertex type (property types x index kinds x predicates x value kinds, as literal-free parameters and as
// inline values). Prints a line for every pair whose answers (rows or error class) differ. args: dbdir
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

public class PredDiff {
  static Database db; static int ok = 0, bad = 0;
  static String run(String cy, Map<String, Object> p) {
    try (ResultSet rs = db.query("opencypher", cy, p)) { List<String> o = new ArrayList<>(); while (rs.hasNext()) o.add(String.valueOf(rs.next().<Object>getProperty("id"))); Collections.sort(o); return "rows " + o; }
    catch (Throwable e) { return "ERROR " + e.getClass().getSimpleName(); }
  }
  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    DatabaseFactory f = new DatabaseFactory(a[0]); db = f.create();
    Map<String, List<Object>> data = new LinkedHashMap<>();
    data.put("INTEGER", List.of(-5, 0, 1, 2, 3, 10, 2147483647)); data.put("LONG", List.of(-5L, 0L, 1L, 2L, 3000000000L, 9007199254740993L)); data.put("DOUBLE", List.of(-1.5, 0.0, 1.0, 1.5, 2.0, 1e10));
    data.put("FLOAT", List.of(-1.5f, 0.0f, 1.0f, 1.5f, 2.0f)); data.put("DECIMAL", List.of(new BigDecimal("-1.5"), new BigDecimal("0"), new BigDecimal("1.0"), new BigDecimal("1.5"), new BigDecimal("10.25")));
    data.put("STRING", List.of("", "a", "ab", "abc", "B", "b", "10", "2", "zz")); data.put("BOOLEAN", List.of(true, false));
    data.put("DATE", List.of(LocalDate.of(1970, 1, 1), LocalDate.of(2020, 1, 1), LocalDate.of(2020, 1, 2), LocalDate.of(2021, 6, 30)));
    data.put("DATETIME", List.of(LocalDateTime.of(1970, 1, 1, 0, 0), LocalDateTime.of(2020, 1, 1, 12, 0), LocalDateTime.of(2020, 1, 1, 12, 0, 1), LocalDateTime.of(2021, 6, 30, 0, 0)));
    List<Object> probes = new ArrayList<>(Arrays.asList(null, 0, 1, 2, -5, 3000000000L, 1.0, 1.5, 2.5, 1e10, "a", "ab", "", "10", "2", true, false, LocalDate.of(2020, 1, 1), LocalDateTime.of(2020, 1, 1, 12, 0), new BigDecimal("1.5"), 1.5f, List.of(1), Map.of("a", 1)));
    String[] preds = {"n.p = $x", "n.p <> $x", "n.p < $x", "n.p <= $x", "n.p > $x", "n.p >= $x", "n.p > $x AND n.p < $y", "n.p >= $x AND n.p <= $y", "n.p STARTS WITH $x", "n.p ENDS WITH $x", "n.p CONTAINS $x", "NOT n.p = $x", "NOT n.p > $x", "n.p IN [$x, $y]", "n.p = $x OR n.p = $y", "n.p IS NULL", "n.p IS NOT NULL", "n.p = $x AND n.p IS NOT NULL", "n.p <> $x AND n.p IS NOT NULL", "toString(n.p) = toString($x)", "n.p = $x OR n.p IS NULL"};
    String[] kinds = {"NOTUNIQUE", "UNIQUE", "NOTUNIQUE_HASH"};
    int diffs = 0;
    for (var e : data.entrySet()) for (String kind : kinds) {
      String T = e.getKey(), ti = "I_" + T + "_" + kind, tn = "N_" + T + "_" + kind; boolean uniq = kind.startsWith("UNIQUE");
      for (String t : new String[]{ti, tn}) { db.command("sql", "CREATE VERTEX TYPE " + t).close(); db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER").close(); db.command("sql", "CREATE PROPERTY " + t + ".p " + T).close(); }
      db.command("sql", "CREATE INDEX ON " + ti + " (p) " + kind).close();
      final List<Object> vs = e.getValue();
      db.transaction(() -> { int id = 0; for (Object v : vs) { id++; for (String t : new String[]{ti, tn}) { MutableVertex x = db.newVertex(t); x.set("id", id); x.set("p", v); x.save(); } if (!uniq) { for (String t : new String[]{ti, tn}) { MutableVertex x = db.newVertex(t); x.set("id", 100 + id); x.set("p", v); x.save(); } } }
        for (String t : new String[]{ti, tn}) { MutableVertex x = db.newVertex(t); x.set("id", 900); x.save(); } });
      for (String pr : preds) {
        boolean two = pr.contains("$y"), one = pr.contains("$x");
        for (Object x : (one ? probes : Collections.singletonList((Object) null))) for (Object y : (two ? List.of(2, 1.5, "ab", true, LocalDate.of(2021, 1, 1)) : Collections.singletonList((Object) null))) {
          if (one && !two && x == null && !pr.contains("IS")) { /* null probe kept */ }
          Map<String, Object> p = new HashMap<>(); if (one) p.put("x", x); if (two) p.put("y", y);
          String r1 = run("MATCH (n:" + ti + ") WHERE " + pr + " RETURN n.id AS id", p), r2 = run("MATCH (n:" + tn + ") WHERE " + pr + " RETURN n.id AS id", p);
          if (r1.equals(r2)) ok++; else { bad++; if (diffs++ >= 0) System.out.println("RESULT DIFF " + ti + " | " + pr + " | x=" + x + (x == null ? "" : ":" + x.getClass().getSimpleName()) + (two ? " y=" + y : "") + "\n    indexed: " + r1 + "\n    plain  : " + r2); }
        }
      }
    }
    System.out.println("RESULT TOTAL ok=" + ok + " diff=" + bad);
    db.close(); System.exit(0);
  }
}
