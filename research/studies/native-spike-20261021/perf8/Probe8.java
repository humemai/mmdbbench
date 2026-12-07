import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
/** Phase 8: the nv.py `sql` INSERT loop with no bridge at all, on a JVM (JIT) over a given engine jar. args: dir N passes [mode]
 *  mode sql (default): db.command per row; mode doc: db.newDocument(type).set(..).save() per row (no SQL parse/plan). */
public class Probe8 {
  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final int n = Integer.parseInt(a[1]); final int passes = Integer.parseInt(a[2]);
    final String mode = a.length > 3 ? a[3] : "sql";
    new File(dir).mkdirs();
    final Database db = new DatabaseFactory(dir + "/p8j").create();
    final StringBuilder out = new StringBuilder("P8J mode=" + mode + " n=" + n + " us/row:");
    if (mode.equals("edge")) {
      // nv.py graph workload: vertices with a unique index, then per-row CREATE EDGE FROM (SELECT) TO (SELECT); n = edges, 100k vertices
      db.command("sql", "CREATE VERTEX TYPE V").close(); db.command("sql", "CREATE PROPERTY V.id INTEGER").close();
      db.command("sql", "CREATE INDEX ON V (id) UNIQUE").close(); db.command("sql", "CREATE EDGE TYPE E").close();
      final int nv = 100_000;
      for (int s = 0; s < nv; s += 10000) { db.begin(); for (int i = s; i < s + 10000; i++) db.command("sql", "CREATE VERTEX V SET id = ?", i).close(); db.commit(); }
      final java.util.Random rng = new java.util.Random(2);
      for (int k = 0; k < passes; k++) {
        final long t0 = System.nanoTime();
        for (int s = 0; s < n; s += 10000) {
          db.begin();
          for (int i = s; i < s + 10000 && i < n; i++)
            try (ResultSet rs = db.command("sql", "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)", rng.nextInt(nv), rng.nextInt(nv))) { }
          db.commit();
        }
        out.append(String.format(" %.2f", (System.nanoTime() - t0) / 1e3 / n));
      }
      System.out.println(out); db.close(); System.exit(0);
    }
    for (int k = 0; k < passes; k++) {
      final String t = "T" + k;
      db.command("sql", "CREATE DOCUMENT TYPE " + t).close();
      db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER").close();
      db.command("sql", "CREATE PROPERTY " + t + ".grp INTEGER").close();
      db.command("sql", "CREATE PROPERTY " + t + ".cat STRING").close();
      db.command("sql", "CREATE PROPERTY " + t + ".val DOUBLE").close();
      final String stmt = "INSERT INTO " + t + " SET id = ?, grp = ?, cat = ?, val = ?";
      final long t0 = System.nanoTime();
      for (int s = 0; s < n; s += 10000) {
        db.begin();
        for (int i = s; i < s + 10000 && i < n; i++) {
          if (mode.equals("doc"))
            db.newDocument(t).set("id", i, "grp", i % 1000, "cat", "c" + (i % 20), "val", (i * 37 % 10007) / 7.0).save();
          else
            try (ResultSet rs = db.command("sql", stmt, i, i % 1000, "c" + (i % 20), (i * 37 % 10007) / 7.0)) { }
        }
        db.commit();
      }
      out.append(String.format(" %.2f", (System.nanoTime() - t0) / 1e3 / n));
    }
    System.out.println(out);
    db.close();
    System.exit(0);
  }
}
