import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.query.sql.executor.Result;
import java.io.*;
import java.nio.file.*;
import java.util.*;

/** args: csvDir dbPath gav(0|1) mode [variant]. modes: survey | plan | time <variant> */
public class Hop3 {
  static final String F = " WHERE p.id = $id AND x.age > 41 RETURN count(DISTINCT x) AS n";
  static String chain(String arrow, int hops, String tail) {
    StringBuilder sb = new StringBuilder("MATCH (p:Person)");
    for (int i = 0; i < hops - 1; i++) sb.append("-[:KNOWS]").append(arrow).append("(:Person)");
    sb.append("-[:KNOWS]").append(arrow).append("(x:Person)").append(tail);
    return sb.toString();
  }
  static String[] DIRS = {"->", "-"};
  static Map<String, String> variants() {
    Map<String, String> m = new LinkedHashMap<>();
    for (String d : new String[] {"dir", "und"}) {
      String a = d.equals("dir") ? "->" : "-";
      m.put(d + "_h1", chain(a, 1, " WHERE p.id = $id RETURN count(x) AS n"));
      m.put(d + "_h2", chain(a, 2, " WHERE p.id = $id RETURN count(DISTINCT x) AS n"));
      m.put(d + "_h3f", chain(a, 3, F));                       // the lane's hop3f text
      m.put(d + "_h3paths", chain(a, 3, " WHERE p.id = $id RETURN count(*) AS n"));   // every path, no filter, no distinct
      m.put(d + "_h3fpaths", chain(a, 3, " WHERE p.id = $id AND x.age > 41 RETURN count(*) AS n"));
    }
    return m;
  }
  /** the undirected h3f rewritten as the 8 directed patterns, UNION (distinct x). returns row count as n via Java. */
  static String union8() {
    StringBuilder sb = new StringBuilder();
    for (int mask = 0; mask < 8; mask++) {
      if (mask > 0) sb.append(" UNION ");
      sb.append("MATCH (p:Person)");
      for (int h = 0; h < 3; h++) {
        boolean fwd = ((mask >> h) & 1) == 0;
        sb.append(fwd ? "-[:KNOWS]->" : "<-[:KNOWS]-").append(h < 2 ? "(:Person)" : "(x:Person)");
      }
      sb.append(" WHERE p.id = $id AND x.age > 41 RETURN x.id AS x");
    }
    return sb.toString();
  }
  static long run(Database db, String text, long id) {
    Map<String, Object> p = new HashMap<>(); p.put("id", id);
    ResultSet rs = db.query("opencypher", text, p);
    long n = 0;
    if (text.contains(" UNION ")) { while (rs.hasNext()) { rs.next(); n++; } }
    else n = ((Number) rs.next().getProperty("n")).longValue();
    rs.close();
    return n;
  }
  public static void main(String[] a) throws Exception {
    String csv = a[0], dbPath = a[1];
    boolean gav = a[2].equals("1");
    String mode = a[3];
    Path dir = Paths.get(csv);
    Database db = new DatabaseFactory(dbPath).create();
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE PROPERTY Person.id LONG");
    db.command("sql", "CREATE PROPERTY Person.age INTEGER");
    db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE KNOWS");
    db.command("sql", "CREATE PROPERTY KNOWS.since INTEGER");
    Map<Long, MutableVertex> byId = new HashMap<>();
    List<Long> ids = new ArrayList<>();
    db.begin();
    try (BufferedReader r = Files.newBufferedReader(dir.resolve("person_0_0.csv"))) {
      r.readLine(); String line;
      while ((line = r.readLine()) != null) {
        String[] c = line.split("\\|");
        long id = Long.parseLong(c[0]);
        int year = 1970 + (int) (Long.parseLong(c[4]) / 31556952000L);
        MutableVertex v = db.newVertex("Person").set("id", id, "age", 2026 - year);
        v.save(); byId.put(id, v); ids.add(id);
      }
    }
    db.commit();
    long edges = 0;
    db.begin();
    try (BufferedReader r = Files.newBufferedReader(dir.resolve("person_knows_person_0_0.csv"))) {
      r.readLine(); String line;
      while ((line = r.readLine()) != null) {
        String[] c = line.split("\\|");
        MutableVertex s = byId.get(Long.parseLong(c[0])), d = byId.get(Long.parseLong(c[1]));
        if (s == null || d == null) continue;
        s.newEdge("KNOWS", d, "since", 2020);
        if (++edges % 20000 == 0) { db.commit(); db.begin(); }
      }
    }
    db.commit();
    if (gav) {
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (Person) EDGE TYPES (KNOWS) PROPERTIES (id, age) EDGE PROPERTIES (since) UPDATE MODE OFF");
      for (int i = 0; i < 120; i++) {
        ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = 'gav'");
        String st = rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none";
        if (st.equals("READY")) break;
        Thread.sleep(500);
      }
    }
    Collections.sort(ids);
    Random rnd = new Random(42);
    long[] picks = new long[30];
    for (int i = 0; i < 30; i++) picks[i] = ids.get(rnd.nextInt(ids.size()));
    Map<String, String> vs = variants();
    vs.put("union8_h3f", union8());
    System.out.println("#META java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getVersion() + " gav=" + gav + " persons=" + ids.size() + " edges=" + edges);
    if (mode.equals("plan")) {
      long id = picks[0];
      for (String k : new String[] {"dir_h3f", "und_h3f"}) {
        for (String pre : new String[] {"EXPLAIN ", "PROFILE "}) {
          Map<String, Object> p = new HashMap<>(); p.put("id", id);
          // warm once so PROFILE shows steady state
          run(db, vs.get(k), id);
          ResultSet rs = db.query("opencypher", pre + vs.get(k), p);
          System.out.println("=== " + pre + k + " id=" + id);
          while (rs.hasNext()) { Result r = rs.next(); System.out.println(r.toJSON()); }
        }
      }
    } else if (mode.equals("survey")) {
      System.out.println("variant\tid\tms\tanswer");
      for (Map.Entry<String, String> e : vs.entrySet()) {
        for (long id : picks) run(db, e.getValue(), id);       // warm
        for (long id : picks) {
          double best = 1e18; long n = 0;
          for (int ps = 0; ps < 3; ps++) { long t = System.nanoTime(); n = run(db, e.getValue(), id); best = Math.min(best, (System.nanoTime() - t) / 1e6); }
          System.out.printf("%s\t%d\t%.3f\t%d%n", e.getKey(), id, best, n);
        }
      }
    } else if (mode.equals("time")) {
      String q = vs.get(a[4]);
      for (long id : picks) run(db, q, id);                    // warm, untimed
      double sum = 0;
      for (int ps = 0; ps < 2; ps++) for (long id : picks) { long t = System.nanoTime(); run(db, q, id); sum += (System.nanoTime() - t) / 1e6; }
      System.out.printf("VALUE %.3f%n", sum / 2);
    }
    db.drop();
  }
}
