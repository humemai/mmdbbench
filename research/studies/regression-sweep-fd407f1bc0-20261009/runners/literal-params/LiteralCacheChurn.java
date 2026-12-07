import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

/**
 * Does a stream of queries that embed their values evict a well-behaved parameterized query from the statement cache?
 *
 * The OpenCypher and SQL statement caches are LRU (300 entries by default) and keyed on the exact query text, so each
 * distinct embedded value adds an entry. The parameterized lookup is timed alone, then with K distinct embedded-value
 * lookups run between each of its calls. Answers checked on every call.
 *
 *   java -cp 'lib/*:cls' LiteralCacheChurn <dbPath>
 */
public class LiteralCacheChurn {
  static final int N = 20_000, CALLS = 300;

  public static void main(String[] a) {
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists()) f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE Person");
      db.command("sql", "CREATE PROPERTY Person.id INTEGER");
      db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
      db.begin();
      for (int i = 0; i < N; i++) {
        db.newVertex("Person").set("id", i).set("name", "p" + i).save();
        if ((i + 1) % 5000 == 0) { db.commit(); db.begin(); }
      }
      db.commit();
      for (final String lang : new String[] { "cypher", "sql" }) {
        final String param = lang.equals("cypher") ? "MATCH (p:Person {id: $id}) RETURN p.name AS n" : "SELECT name AS n FROM Person WHERE id = :id";
        // WARM-UP FIRST: the first pass otherwise measures the JIT, not the cache (seen on the first run of this repro)
        for (int w = 0; w < 5000; w++)
          try (ResultSet rs = db.query(lang, param, Map.of("id", w % N))) { rs.next(); }
        for (final int k : new int[] { 0, 400, 100, 0, 400 }) {
          final Random r = new Random(11);
          final List<Double> lat = new ArrayList<>();
          int litCounter = 0;
          for (int c = 0; c < CALLS + 20; c++) {
            for (int j = 0; j < k; j++) {  // K distinct embedded-value lookups between each parameterized call
              final int id = (litCounter++ * 7919) % N;
              final String q = lang.equals("cypher") ? "MATCH (p:Person {id: " + id + "}) RETURN p.name AS n" : "SELECT name AS n FROM Person WHERE id = " + id;
              try (ResultSet rs = db.query(lang, q)) { rs.next(); }
            }
            final int id = r.nextInt(N);
            final long s = System.nanoTime();
            try (ResultSet rs = db.query(lang, param, Map.of("id", id))) {
              if (!("p" + id).equals(rs.next().getProperty("n"))) throw new IllegalStateException("wrong answer");
            }
            if (c >= 20) lat.add((System.nanoTime() - s) / 1e6);
          }
          Collections.sort(lat);
          System.out.printf("RESULT %-6s parameterized lookup, %3d embedded-value lookups between calls: p50 %.4f ms  p90 %.4f ms%n",
              lang, k, lat.get(lat.size() / 2), lat.get(lat.size() * 9 / 10));
        }
      }
      db.close();
    }
  }
}
