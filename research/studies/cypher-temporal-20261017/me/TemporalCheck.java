// REMOVE WHEN: the Cypher temporal candidates of 2026-10-17 are filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.nio.file.*;
import java.util.*;

/** TemporalCheck DIR CASES_TSV: runs each Cypher statement (id, template, query) on a fresh database and prints the rows' values or the error. */
public class TemporalCheck {
  public static void main(String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(new File(a[0], "db").getPath());
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    for (final String line : Files.readAllLines(Path.of(a[1]))) {
      final String[] c = line.split("\t", 3);
      String out;
      try {
        final List<String> rows = new ArrayList<>();
        db.begin();
        try (ResultSet rs = db.command("opencypher", c[2])) {
          while (rs.hasNext()) {
            final var r = rs.next();
            final List<String> vals = new ArrayList<>();
            for (final String p : r.getPropertyNames()) { final Object v = r.getProperty(p); vals.add(p + "=" + (v == null ? "null" : v.toString())); }
            rows.add(String.join(", ", vals));
          }
        }
        db.rollback();
        out = rows.toString();
      } catch (Exception e) {
        if (db.isTransactionActive()) db.rollback();
        out = "ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
      }
      System.out.println("RESULT\t" + c[0] + "\t" + out);
    }
    db.drop(); System.exit(0);
  }
}
