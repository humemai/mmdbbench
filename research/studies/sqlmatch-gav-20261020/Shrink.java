// REMOVE WHEN: see SqlMatchGav.java. Finds the smallest random graph (flat vertex types V, A, C; edges R) on which case 1's query answers
// differently with the view, then removes edges one by one while it still does; prints the graph as one Cypher CREATE and both answers.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class Shrink {
  static final String Q = "SELECT count(*) AS n FROM (MATCH {type: V, as: a}.out('R'){as: b}.out('R'){as: c}.out('R'){type: C, as: d} RETURN a, b, c, d)";
  static String dir; static int runs = 0;
  public static void main(String[] a) throws Exception {
    dir = a[0]; System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    String[] T = {"V", "A", "C"};
    for (int n = 4; n <= 40; n += 2) for (long seed = 1; seed <= 30; seed++) {
      Random r = new Random(seed); String[] types = new String[n]; for (int i = 0; i < n; i++) types[i] = T[r.nextInt(3)];
      List<int[]> e = new ArrayList<>(); for (int i = 0; i < 2 * n; i++) e.add(new int[]{r.nextInt(n), r.nextInt(n)});
      long[] ans = test(types, e); if (ans[0] == ans[1]) continue;
      boolean ch = true; while (ch) { ch = false; for (int i = e.size() - 1; i >= 0; i--) { List<int[]> c = new ArrayList<>(e); c.remove(i); long[] x = test(types, c); if (x[0] != x[1]) { e = c; ch = true; } } }
      Set<Integer> used = new TreeSet<>(); for (int[] x : e) { used.add(x[0]); used.add(x[1]); }
      StringBuilder sb = new StringBuilder("CREATE "); for (int v : used) sb.append("(v").append(v).append(':').append(types[v]).append("), ");
      for (int[] x : e) sb.append("(v").append(x[0]).append(")-[:R]->(v").append(x[1]).append("), ");
      long[] f = test(types, e);
      System.out.println("RESULT n=" + n + " seed=" + seed + " edges=" + e.size() + " vertices used=" + used.size() + " runs=" + runs);
      System.out.println("RESULT " + sb.substring(0, sb.length() - 2));
      System.out.println("RESULT without view " + f[0] + ", with view " + f[1]);
      return;
    }
    System.out.println("RESULT none found");
  }
  static long[] test(String[] types, List<int[]> e) throws Exception {
    runs++; DatabaseFactory f = new DatabaseFactory(dir + "/s"); if (f.exists()) f.open().drop(); Database db = f.create();
    try {
      for (String s : new String[]{"CREATE VERTEX TYPE V", "CREATE VERTEX TYPE A", "CREATE VERTEX TYPE C", "CREATE EDGE TYPE R"}) db.command("sql", s);
      List<RID> v = new ArrayList<>(); db.transaction(() -> { for (String t : types) v.add(db.newVertex(t).save().getIdentity()); for (int[] x : e) v.get(x[0]).asVertex().newEdge("R", v.get(x[1]).asVertex()); });
      long without = c(db);
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (V, A, C) EDGE TYPES (R) UPDATE MODE SYNCHRONOUS");
      for (int i = 0; i < 300; i++) { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews")) { if ("READY".equals(String.valueOf(rs.next().<Object>getProperty("status")))) break; } Thread.sleep(20); }
      return new long[]{without, c(db)};
    } finally { db.drop(); }
  }
  static long c(Database db) { try (ResultSet rs = db.query("sql", Q)) { return ((Number) rs.next().getProperty("n")).longValue(); } }
}
