import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.query.sql.executor.Result;
import java.io.*;
import java.nio.file.*;
import java.util.*;

/** REMOVE WHEN: the gap-triage-20261013 findings are filed or closed.
 *  args: csvDir gav(0|1) mode key [reps]. csvDir = LDBC SF1 social network dynamic dir (person_0_0.csv, person_knows_person_0_0.csv).
 *  modes: plan (EXPLAIN + PROFILE of the query for the first pick id), time (warm pass untimed, then reps timed passes over the 30 ids; prints "VALUE key ms-per-pass"),
 *  answers (prints the answer per id). The database is built under /w/db, with GraphBatch-free plain inserts as the other repros of this campaign. */
public class Q {
  static final String H3F = "MATCH (p:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(x:Person) WHERE p.id = $id AND x.age > 41 RETURN count(DISTINCT x) AS n";
  static final String H3 = "MATCH (p:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(x:Person) WHERE p.id = $id RETURN count(DISTINCT x) AS n";
  static final String TRI = "MATCH (a:Person)-[:KNOWS]-(b:Person)-[:KNOWS]-(c:Person)-[:KNOWS]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n";
  static final String COLD = "MATCH (p:Person) WHERE p.id = $id RETURN p.age AS age";
  static Map<String, String> qs() {
    Map<String, String> m = new LinkedHashMap<>();
    m.put("h3f", H3F); m.put("h3", H3); m.put("tri", TRI); m.put("point", COLD);
    return m;
  }
  static long run(Database db, String text, long id) {
    Map<String, Object> p = new HashMap<>(); if (text.contains("$id")) p.put("id", id);
    ResultSet rs = db.query("opencypher", text, p);
    long n = ((Number) rs.next().getProperty("n", 0)).longValue();
    rs.close();
    return n;
  }
  public static void main(String[] a) throws Exception {
    Path dir = Paths.get(a[0]);
    boolean gav = a[1].equals("1");
    String mode = a[2], key = a[3];
    int reps = a.length > 4 ? Integer.parseInt(a[4]) : 2;
    Database db = new DatabaseFactory("/w/db").create();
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
      for (int i = 0; i < 240; i++) {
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
    String q = qs().get(key);
    boolean perId = q.contains("$id");
    System.out.println("#META java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getVersion() + " gav=" + gav + " persons=" + ids.size() + " edges=" + edges);
    if (mode.equals("plan")) {
      for (String pre : new String[] {"EXPLAIN ", "PROFILE "}) {
        run(db, q, picks[0]);
        Map<String, Object> p = new HashMap<>(); if (perId) p.put("id", picks[0]);
        ResultSet rs = db.query("opencypher", pre + q, p);
        System.out.println("=== " + pre + key);
        while (rs.hasNext()) { Result r = rs.next(); System.out.println(r.toJSON()); }
      }
    } else if (mode.equals("answers")) {
      if (perId) for (long id : picks) System.out.println("ANS " + key + " " + id + " " + run(db, q, id)); else System.out.println("ANS " + key + " " + run(db, q, 0));
    } else if (mode.equals("time")) {
      if (perId) {
        for (long id : picks) run(db, q, id);
        double sum = 0;
        for (int ps = 0; ps < reps; ps++) for (long id : picks) { long t = System.nanoTime(); run(db, q, id); sum += (System.nanoTime() - t) / 1e6; }
        System.out.printf("VALUE %s %.3f%n", key, sum / reps);
      } else {
        long n = run(db, q, 0);          // warm
        double sum = 0;
        for (int ps = 0; ps < reps; ps++) { long t = System.nanoTime(); n = run(db, q, 0); sum += (System.nanoTime() - t) / 1e6; }
        System.out.printf("VALUE %s %.3f%n", key, sum / reps);
        System.out.println("ANS " + key + " " + n);
      }
    }
    db.drop();
  }
}
