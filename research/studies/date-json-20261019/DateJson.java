// REMOVE WHEN: the DATE-in-JSON change (#10253 maps LocalDate to DATE) found by the 2026-10-19 sync (test_bridge_fixes date test) is explained or filed.
// An undeclared property set to a LocalDate (and to a java.util.Date) through a SQL parameter, then Result.toJSON() and the
// property's Java class.   java DateJson.java <dir>
import com.arcadedb.database.*;
import java.time.*;
import java.util.*;

public class DateJson {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Event").close();
    db.command("sql", "CREATE DOCUMENT TYPE Typed").close(); db.command("sql", "CREATE PROPERTY Typed.day DATE").close(); db.command("sql", "CREATE PROPERTY Typed.ts DATETIME").close();
    db.transaction(() -> {
      db.command("sql", "INSERT INTO Event SET kind = 'LocalDate', day = ?", LocalDate.of(2024, 1, 2)).close();
      db.command("sql", "INSERT INTO Event SET kind = 'util.Date', day = ?", Date.from(LocalDate.of(2024, 1, 2).atStartOfDay(ZoneOffset.UTC).toInstant())).close();
      db.command("sql", "INSERT INTO Typed SET kind = 'declared DATE from LocalDate', day = ?", LocalDate.of(2024, 1, 2)).close();
      db.command("sql", "INSERT INTO Typed SET kind = 'declared DATE from text', day = '2024-01-02'").close();
    });
    try (var rs = db.query("sql", "SELECT FROM Typed ORDER BY kind")) {
      while (rs.hasNext()) { var r = rs.next(); Object v = r.getProperty("day"); System.out.println("RESULT " + r.getProperty("kind") + " | class " + v.getClass().getName() + " | toJSON day " + r.toJSON().get("day")); }
    }
    try (var rs = db.query("sql", "SELECT FROM Event WHERE kind = 'LocalDate'")) { var r = rs.next(); System.out.println("RESULT undeclared LocalDate, SQL day.format('yyyy-MM-dd') " + db.query("sql", "SELECT day.format('yyyy-MM-dd') AS f FROM Event WHERE kind = 'LocalDate'").next().getProperty("f") + " | record JSON " + r.toElement().toJSON().get("day")); }
    try (var rs = db.query("sql", "SELECT FROM Event ORDER BY kind")) {
      while (rs.hasNext()) { var r = rs.next(); Object v = r.getProperty("day"); System.out.println("RESULT " + r.getProperty("kind") + " | class " + v.getClass().getName() + " | toJSON day " + r.toJSON().get("day")); }
    }
    db.close();
  }
}
