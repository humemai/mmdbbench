import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.*;
import java.nio.file.*;
import java.util.*;

/**
 * The graph lane's interactive reads on LDBC SF1 Persons/KNOWS (the lane's openCypher texts, undirected, $id bound; graph_common.py HOP3_VISITED etc.).
 *   java Hop3b load <csvDir> <dbDir>
 *   java Hop3b run <dbDir> <warmPasses> <passes> <variant>...     RESULT <variant> median_ms <ms for the 30 start ids> checksum <sum of answers>
 *   java Hop3b loop <dbDir> <variant> <seconds>                   one variant in a loop, for JFR
 * Variants: h1 h2 h3 h3f h3paths (undirected); point (Person by id).  30 start ids = Random(42) over the sorted ids, as the 2026-10-08 hunt.
 */
public class Hop3b {
  static final String F = " WHERE p.id = $id AND x.age > 41 RETURN count(DISTINCT x) AS n";
  static String chain(int hops, String tail) {
    final StringBuilder sb = new StringBuilder("MATCH (p:Person)");
    for (int i = 0; i < hops - 1; i++)
      sb.append("-[:KNOWS]-(:Person)");
    sb.append("-[:KNOWS]-(x:Person)").append(tail);
    return sb.toString();
  }
  static final Map<String, String> V = new LinkedHashMap<>();
  static {
    V.put("h1", chain(1, " WHERE p.id = $id RETURN count(x) AS n"));
    V.put("h2", chain(2, " WHERE p.id = $id RETURN count(DISTINCT x) AS n"));
    V.put("h3", chain(3, " WHERE p.id = $id RETURN count(DISTINCT x) AS n"));
    V.put("h3f", chain(3, F));
    V.put("h3paths", chain(3, " WHERE p.id = $id RETURN count(*) AS n"));
    V.put("point", "MATCH (p:Person) WHERE p.id = $id RETURN p.id AS n");
  }
  public static void main(String[] a) throws Exception {
    System.out.println("ENGINE " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java "
        + System.getProperty("java.version") + " cpus " + Runtime.getRuntime().availableProcessors());
    final DatabaseFactory f = new DatabaseFactory(a[a[0].equals("load") ? 2 : 1]);
    if (a[0].equals("load")) {
      load(f, Paths.get(a[1]));
      return;
    }
    try (Database db = f.open()) {
      final List<Long> ids = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT id FROM Person ORDER BY id")) {
        while (rs.hasNext())
          ids.add(((Number) rs.next().getProperty("id")).longValue());
      }
      final Random rnd = new Random(42);
      final long[] picks = new long[30];
      for (int i = 0; i < 30; i++)
        picks[i] = ids.get(rnd.nextInt(ids.size()));
      if (a[0].equals("run")) {
        final int warm = Integer.parseInt(a[2]), passes = Integer.parseInt(a[3]);
        for (int k = 4; k < a.length; k++) {
          final String text = V.get(a[k]);
          long sum = 0;
          for (int w = 0; w < warm; w++)
            sum = pass(db, text, picks);
          final double[] ms = new double[passes];
          for (int p = 0; p < passes; p++) {
            final long t0 = System.nanoTime();
            sum = pass(db, text, picks);
            ms[p] = (System.nanoTime() - t0) / 1e6;
          }
          final double[] s = ms.clone();
          Arrays.sort(s);
          System.out.printf("RESULT %s median_ms %.2f checksum %d runs %s%n", a[k], s[passes / 2], sum, Arrays.toString(ms));
        }
      } else {
        final String text = V.get(a[2]);
        for (int w = 0; w < 2; w++)
          pass(db, text, picks);
        final long end = System.nanoTime() + Long.parseLong(a[3]) * 1_000_000_000L;
        System.out.println("LOOP_START");
        int n = 0;
        while (System.nanoTime() < end) {
          pass(db, text, picks);
          n++;
        }
        System.out.println("RESULT loop " + a[2] + " passes " + n);
      }
    }
  }
  static long pass(Database db, String text, long[] picks) {
    long sum = 0;
    for (long id : picks) {
      try (ResultSet rs = db.query("opencypher", text, Map.of("id", id))) {
        sum += ((Number) rs.next().getProperty("n")).longValue();
      }
    }
    return sum;
  }
  static void load(DatabaseFactory f, Path dir) throws IOException {
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE PROPERTY Person.id LONG");
    db.command("sql", "CREATE PROPERTY Person.age INTEGER");
    db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE KNOWS");
    db.command("sql", "CREATE PROPERTY KNOWS.since INTEGER");
    final Map<Long, MutableVertex> byId = new HashMap<>();
    db.begin();
    try (BufferedReader r = Files.newBufferedReader(dir.resolve("person_0_0.csv"))) {
      r.readLine();
      String line;
      while ((line = r.readLine()) != null) {
        final String[] c = line.split("\\|");
        final long id = Long.parseLong(c[0]);
        final int year = 1970 + (int) (Long.parseLong(c[4]) / 31556952000L);
        final MutableVertex v = db.newVertex("Person").set("id", id, "age", 2026 - year);
        v.save();
        byId.put(id, v);
      }
    }
    db.commit();
    long edges = 0;
    db.begin();
    try (BufferedReader r = Files.newBufferedReader(dir.resolve("person_knows_person_0_0.csv"))) {
      r.readLine();
      String line;
      while ((line = r.readLine()) != null) {
        final String[] c = line.split("\\|");
        final MutableVertex s = byId.get(Long.parseLong(c[0])), d = byId.get(Long.parseLong(c[1]));
        if (s == null || d == null)
          continue;
        s.newEdge("KNOWS", d, "since", 2020);
        if (++edges % 20000 == 0) {
          db.commit();
          db.begin();
        }
      }
    }
    db.commit();
    System.out.println("RESULT loaded persons " + byId.size() + " edges " + edges);
    db.close();
  }
}
