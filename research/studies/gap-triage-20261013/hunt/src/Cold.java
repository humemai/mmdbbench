import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

/** REMOVE WHEN: the gap-triage-20261013 findings are filed or closed.
 *  Cold first statement after open. args: dbPath build|run first(cypher|sql). build creates 10k Person vertices + 100k KNOWS edges and closes;
 *  run opens the database in this fresh JVM and prints the time of the first 5 statements and the 20th, and the class count before and after. */
public class Cold {
  static long q(Database db, String lang, String text, long id) {
    long t0 = System.nanoTime();
    Map<String, Object> p = new HashMap<>(); p.put("id", id);
    try (ResultSet rs = db.query(lang, text, p)) { while (rs.hasNext()) rs.next(); }
    return System.nanoTime() - t0;
  }
  public static void main(String[] a) throws Exception {
    String path = a[0];
    if (a[1].equals("build")) {
      DatabaseFactory f = new DatabaseFactory(path);
      if (f.exists()) f.open().drop();
      Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE Person"); db.command("sql", "CREATE PROPERTY Person.id LONG");
      db.command("sql", "CREATE PROPERTY Person.age INTEGER"); db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
      db.command("sql", "CREATE EDGE TYPE KNOWS");
      Random r = new Random(1); int n = 10000; MutableVertex[] v = new MutableVertex[n];
      db.begin();
      for (int i = 0; i < n; i++) { v[i] = db.newVertex("Person").set("id", (long) i, "age", 20 + r.nextInt(60)); v[i].save(); }
      for (int i = 0; i < 100000; i++) { int x = r.nextInt(n), y = r.nextInt(n); if (x != y) v[x].newEdge("KNOWS", v[y]).save(); }
      db.commit(); db.close();
      return;
    }
    int cls0 = java.lang.management.ManagementFactory.getClassLoadingMXBean().getLoadedClassCount();
    long t0 = System.nanoTime();
    Database db = new DatabaseFactory(path).open();
    double openMs = (System.nanoTime() - t0) / 1e6;
    int cls1 = java.lang.management.ManagementFactory.getClassLoadingMXBean().getLoadedClassCount();
    String cy = "MATCH (p:Person) WHERE p.id = $id RETURN p.age AS age";
    String sq = "SELECT age FROM Person WHERE id = :id";
    boolean cypherFirst = a[2].equals("cypher");
    StringBuilder sb = new StringBuilder("first=" + a[2] + " open_ms=" + String.format("%.1f", openMs) + " classes_after_open=" + (cls1 - cls0));
    String l1 = cypherFirst ? "opencypher" : "sql", t1 = cypherFirst ? cy : sq;
    for (int i = 1; i <= 20; i++) {
      long ns = q(db, l1, t1, 100 + i);
      if (i <= 5 || i == 20) sb.append(String.format(" %s#%d=%.2f", cypherFirst ? "cy" : "sql", i, ns / 1e6));
    }
    int cls2 = java.lang.management.ManagementFactory.getClassLoadingMXBean().getLoadedClassCount();
    sb.append(" classes_after_20=" + (cls2 - cls1));
    // then the other language, first call
    String l2 = cypherFirst ? "sql" : "opencypher", t2 = cypherFirst ? sq : cy;
    sb.append(String.format(" then_%s#1=%.2f", l2, q(db, l2, t2, 500) / 1e6));
    System.out.println(sb);
    db.close();
  }
}
