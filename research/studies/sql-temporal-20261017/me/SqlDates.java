// REMOVE WHEN: the SQL temporal candidates of 2026-10-17 are filed or dropped.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.nio.file.*;
import java.time.*;
import java.util.*;

/** SqlDates DIR CASES_TSV: typed DATE/DATETIME rows, then each SQL statement (id, template, query); prints the values or the error. */
public class SqlDates {
  public static void main(String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(new File(a[0], "db").getPath());
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE E").close();
    for (String c : new String[] { "id LONG", "d1 DATE", "t1 DATETIME", "t2 DATETIME_MICROS", "t3 DATETIME_NANOS", "s STRING" }) db.command("sql", "CREATE PROPERTY E." + c).close();
    db.transaction(() -> {
      db.newDocument("E").set("id", 1L, "d1", LocalDate.parse("2021-02-03"), "t1", LocalDateTime.parse("2021-02-03T12:00:00"), "t2", LocalDateTime.parse("2021-02-03T12:00:00"), "s", "2021-02-03").save();
      db.newDocument("E").set("id", 2L, "d1", LocalDate.parse("2021-02-28"), "s", "2021-02-30").save();
      db.newDocument("E").set("id", 3L, "s", "2021-04-31").save();
      db.newDocument("E").set("id", 4L, "s", "2021-02-03 24:00:00").save();
      db.newDocument("E").set("id", 5L, "s", "0000-01-01").save();
      db.newDocument("E").set("id", 6L, "d1", LocalDate.parse("2021-02-03"), "t2", LocalDateTime.parse("1700-03-01T00:00:00"), "t3", LocalDateTime.parse("1700-03-01T00:00:00.000000001")).save();
    });
    for (final String line : Files.readAllLines(Path.of(a[1]))) {
      final String[] c = line.split("\t", 3);
      String out;
      try (ResultSet rs = db.query("sql", c[2])) {
        final List<String> rows = new ArrayList<>();
        while (rs.hasNext()) { final var r = rs.next(); final List<String> v = new ArrayList<>(); for (String p : r.getPropertyNames()) v.add(String.valueOf((Object) r.getProperty(p))); rows.add(String.join(",", v)); }
        out = rows.toString();
      } catch (Exception e) { out = "error " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
      System.out.println("RESULT\t" + c[0] + "\t" + out);
    }
    db.drop(); System.exit(0);
  }
}
