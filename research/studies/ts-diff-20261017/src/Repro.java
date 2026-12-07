// REMOVE WHEN: the candidates in out/summary.txt are filed or dropped.
// Repro DBDIR SCRIPT : line commands.  S sql | Q sql (prints rows) | A type ts|c1|c2|... (engine.appendSamples of one sample per line; empty = null; NaN ok;
// columns in declared order, tags first) | REOPEN | COMPACT type | # comment
import com.arcadedb.database.*;
import com.arcadedb.engine.timeseries.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import java.nio.file.*;
import java.util.*;

public class Repro {
  public static void main(String[] a) throws Exception {
    String dir = a[0];
    if (Files.exists(Path.of(dir))) try (var s = Files.walk(Path.of(dir))) { s.sorted(Comparator.reverseOrder()).forEach(p -> p.toFile().delete()); }
    DatabaseFactory f = new DatabaseFactory(dir); Database db = f.create();
    for (String line : Files.readAllLines(Path.of(a[1]))) {
      if (line.isBlank() || line.startsWith("#")) continue;
      String c = line.substring(0, line.indexOf(' ') < 0 ? line.length() : line.indexOf(' ')), rest = line.length() > c.length() ? line.substring(c.length() + 1) : "";
      switch (c) {
        case "S": if (rest.matches("(?i)^(INSERT|UPDATE|DELETE).*")) { db.begin(); db.command("sql", rest).close(); db.commit(); } else db.command("sql", rest).close(); break;
        case "Q":
          try (ResultSet rs = db.query("sql", rest)) { StringBuilder b = new StringBuilder(); int n = 0; while (rs.hasNext()) { b.append(rs.next().toJSON()).append(' '); n++; } System.out.println("Q " + rest + "\n   -> " + n + " rows: " + b); }
          catch (Exception e) { System.out.println("Q " + rest + "\n   -> ERROR " + e); }
          break;
        case "A": {
          String[] t = rest.split(" ", 2); String[] p = t[1].split("\\|", -1);
          LocalTimeSeriesType ty = (LocalTimeSeriesType) db.getSchema().getType(t[0]);
          List<ColumnDefinition> cols = ty.getTsColumns(); Object[][] vals = new Object[cols.size() - 1][1]; int k = 0;
          for (ColumnDefinition cd : cols) { if (cd.getRole() == ColumnDefinition.ColumnRole.TIMESTAMP) continue; String s = p[1 + k];
            Object v = s.isEmpty() ? null : cd.getDataType() == Type.STRING ? s : cd.getDataType() == Type.LONG ? (Object) Long.valueOf(s) : (Object) Double.valueOf(s); vals[k++][0] = v; }
          ty.getEngine().appendSamples(new long[] { Long.parseLong(p[0]) }, vals); break; }
        case "REOPEN": db.close(); f = new DatabaseFactory(dir); db = f.open(); break;
        case "COMPACT": db.command("sql", "COMPACT TIMESERIES TYPE " + rest).close(); break;
        default: throw new IllegalArgumentException(line);
      }
    }
    db.close();
  }
}
