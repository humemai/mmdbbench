// REMOVE WHEN: the SQL MATCH view candidate (sqlmatch-diff-20261018 with a view, 2026-10-20) is filed and verified.
// Vertex types V > A > B and V > C, 60 vertices, 180 random R edges (seed 3), a Graph Analytical View over V and R. Each SQL MATCH chain is
// answered with the view, then after DROP GRAPH ANALYTICAL VIEW; the count, and how many returned rows break the pattern's node types.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class SqlMatchGav {
  static boolean FLAT;
  static final String[] Q = {
    "MATCH {type: V, as: a}.out('R'){type: C, as: b} RETURN a, b",
    "MATCH {type: V, as: a}.out('R'){as: b}.out('R'){type: C, as: c} RETURN a, b, c",
    "MATCH {type: V, as: a}.out('R'){as: b}.out('R'){as: c}.out('R'){type: C, as: d} RETURN a, b, c, d",
    "MATCH {type: V, as: a}.out('R'){as: b}.out('R'){as: c}.out('R'){as: d}.out('R'){type: C, as: e} RETURN a, b, c, d, e",
    "MATCH {type: V, as: a}.out('R'){type: C, as: b}.out('R'){as: c}.out('R'){as: d} RETURN a, b, c, d",
    "MATCH {type: V, as: a}.out('R'){as: b}.out('R'){type: C, as: c}.out('R'){as: d} RETURN a, b, c, d",
    "MATCH {type: V, as: a}.in('R'){as: b}.in('R'){as: c}.in('R'){type: C, as: d} RETURN a, b, c, d",
    "MATCH {type: V, as: a}.both('R'){as: b}.both('R'){as: c}.both('R'){type: C, as: d} RETURN a, b, c, d",
    "MATCH {type: V, as: a}.out('R'){as: b}.out('R'){as: c}.out('R'){type: A, as: d} RETURN a, b, c, d",
    "MATCH {type: V, as: a}.out('R'){as: b}.out('R'){as: c}.out('R'){as: d, where: (k = 1)} RETURN a, b, c, d",
    "MATCH {type: C, as: a}.out('R'){type: C, as: b}.out('R'){type: C, as: c}.out('R'){type: C, as: d} RETURN a, b, c, d",
  };
  public static void main(String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0] + "/m"); if (f.exists()) f.open().drop(); final Database db = f.create();
    final String variant = args.length > 2 ? args[2] : "sub"; final boolean flat = variant.equals("flat"); FLAT = flat;
    for (String s : flat ? new String[]{"CREATE VERTEX TYPE V", "CREATE VERTEX TYPE A", "CREATE VERTEX TYPE B", "CREATE VERTEX TYPE C", "CREATE EDGE TYPE R"}
                         : new String[]{"CREATE VERTEX TYPE V", "CREATE VERTEX TYPE A EXTENDS V", "CREATE VERTEX TYPE B EXTENDS A", "CREATE VERTEX TYPE C EXTENDS V", "CREATE PROPERTY V.k LONG", "CREATE EDGE TYPE R"}) db.command("sql", s);
    Random r = new Random(3); List<RID> v = new ArrayList<>(); Map<RID, String> type = new HashMap<>(); String[] T = {"V", "A", "B", "C"};
    db.transaction(() -> { for (int i = 0; i < 60; i++) { var x = db.newVertex(T[i % 4]).set("k", (long) (i % 3)).save(); v.add(x.getIdentity()); type.put(x.getIdentity(), T[i % 4]); }
      for (int i = 0; i < 180; i++) v.get(r.nextInt(60)).asVertex().newEdge("R", v.get(r.nextInt(60)).asVertex()); });
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES " + (variant.equals("sub") ? "(V)" : "(V, A, B, C)") + " EDGE TYPES (R) PROPERTIES (k) UPDATE MODE " + args[1]);
    String st = "?"; for (int i = 0; i < 300 && !st.equals("READY"); i++) { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews")) { st = String.valueOf(rs.next().<Object>getProperty("status")); } if (!st.equals("READY")) Thread.sleep(100); }
    System.out.println("RESULT view " + st + " " + args[1] + " variant " + variant);
    List<long[]> with = new ArrayList<>(); for (String q : Q) with.add(run(db, q, type));
    // the rows of the two failing shapes, kept to check every hop against the records after the view is dropped
    Map<String, List<List<RID>>> keep = new HashMap<>(); for (int k : new int[]{4, 10}) keep.put(Q[k], rows(db, Q[k]));
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
    for (int k = 0; k < Q.length; k++) { long[] w = with.get(k), wo = run(db, Q[k], type);
      System.out.printf("RESULT %-5s with %5d rows (%4d break a type)  without %5d rows (%4d)  %s%n", w[0] == wo[0] && w[1] == wo[1] ? "same" : "DIFF", w[0], w[1], wo[0], wo[1], Q[k]); }
    for (var e : keep.entrySet()) {
      List<List<RID>> w = e.getValue(), wo = rows(db, e.getKey()); Map<List<RID>, Integer> cw = count(w), cwo = count(wo);
      long extra = 0, dup = 0, noEdge = 0; for (var x : cw.entrySet()) { int d = x.getValue() - cwo.getOrDefault(x.getKey(), 0); if (d <= 0) continue; extra += d;
        if (cwo.containsKey(x.getKey())) dup += d; else { boolean all = true; List<RID> p = x.getKey(); for (int i = 0; i + 1 < p.size(); i++) { boolean found = false; for (Vertex n : p.get(i).asVertex().getVertices(Vertex.DIRECTION.OUT, "R")) if (n.getIdentity().equals(p.get(i + 1))) found = true; all &= found; } if (!all) noEdge += d; } }
      long missing = 0; for (var x : cwo.entrySet()) missing += Math.max(0, x.getValue() - cw.getOrDefault(x.getKey(), 0));
      System.out.printf("RESULT rows of %s: %d extra with the view (%d copies of a correct row, %d with a hop that has no edge), %d missing%n", e.getKey(), extra, dup, noEdge, missing);
    }
    db.drop();
  }
  static List<List<RID>> rows(Database db, String q) { List<List<RID>> out = new ArrayList<>(); String[] al = q.replaceAll(".*RETURN ", "").split(", ");
    try (ResultSet rs = db.query("sql", q)) { while (rs.hasNext()) { Result r = rs.next(); List<RID> row = new ArrayList<>(); for (String a : al) row.add(((Identifiable) r.getProperty(a.trim())).getIdentity()); out.add(row); } } return out; }
  static Map<List<RID>, Integer> count(List<List<RID>> l) { Map<List<RID>, Integer> m = new HashMap<>(); for (var x : l) m.merge(x, 1, Integer::sum); return m; }
  // returns {rows, rows whose node of a typed alias is not of that type or a sub-type}
  static long[] run(Database db, String q, Map<RID, String> type) {
    Map<String, String> want = new LinkedHashMap<>(); java.util.regex.Matcher m = java.util.regex.Pattern.compile("\\{type: (\\w+), as: (\\w+)").matcher(q); while (m.find()) want.put(m.group(2), m.group(1));
    long n = 0, bad = 0;
    try (ResultSet rs = db.query("sql", q)) { while (rs.hasNext()) { Result row = rs.next(); n++; boolean ok = true;
      for (var e : want.entrySet()) { Object o = row.getProperty(e.getKey()); RID rid = o instanceof Identifiable id ? id.getIdentity() : null; String t = rid == null ? "?" : type.get(rid);
        if (!(t != null && (t.equals(e.getValue()) || (!FLAT && e.getValue().equals("V")) || (!FLAT && e.getValue().equals("A") && t.equals("B"))))) ok = false; }
      if (!ok) bad++; } }
    return new long[]{n, bad};
  }
}
