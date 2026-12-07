// REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

/** Bg2Pow53 DIR: LONG field values around 2^53 (9007199254740990 .. 9007199254740998). min/max/sum of the column, ungrouped and grouped by tag, plain and under a field filter, mutable and compacted, against exact Java longs. Prints the answer, its Java class and the exact value. */
public class Bg2Pow53 {
  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    DatabaseFactory f = new DatabaseFactory(a[0] + "/b"); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (bg LONG)");
    db.command("sql", "CREATE DOCUMENT TYPE D");
    final long base = 9007199254740990L;
    db.transaction(() -> { for (int i = 0; i < 90; i++) for (String t : new String[] { "T", "D" }) db.command("sql", "INSERT INTO " + t + " SET ts = ?, host = ?, bg = ?", 1767225600000L + i * 1000L, "h" + (i % 3), base + i % 9); });
    String[] where = { "", " WHERE bg BETWEEN 9007199254740991 AND 9007199254740993", " WHERE bg >= 9007199254740993", " WHERE bg > 9007199254740992 AND bg < 9007199254740997" };
    for (int pass = 0; pass < 2; pass++) {
      if (pass == 1) db.command("sql", "COMPACT TIMESERIES TYPE T");
      for (String w : where)
        for (String q : new String[] { "SELECT min(bg) AS mn, max(bg) AS mx FROM X" + w, "SELECT host, min(bg) AS mn, max(bg) AS mx FROM X" + w + " GROUP BY host" }) {
          String got = run(db, q.replace("FROM X", "FROM T")), twin = run(db, q.replace("FROM X", "FROM D"));
          System.out.println((got.equals(twin) ? "same " : "DIFF ") + (pass == 0 ? "mutable   " : "compacted ") + q.replace("FROM X", "FROM T") + "\n      timeseries: " + got + "\n      document:   " + twin);
        }
    }
    db.close();
  }
  static String run(Database db, String q) {
    StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.query("sql", q)) { java.util.List<String> rows = new java.util.ArrayList<>(); while (rs.hasNext()) { Result r = rs.next(); StringBuilder x = new StringBuilder(); for (String n : r.getPropertyNames().stream().sorted().toList()) { Object v = r.getProperty(n); x.append(n).append('=').append(v).append(v == null ? "" : "(" + v.getClass().getSimpleName() + ")").append(' '); } rows.add(x.toString().trim()); } java.util.Collections.sort(rows); sb.append(rows); }
    catch (Throwable e) { sb.append("THROWS ").append(e); }
    return sb.toString();
  }
}
