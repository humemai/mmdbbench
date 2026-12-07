import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

public class Ts10137 {
  static String ins(Database db, String sql) {
    try { db.command("sql", sql); return "stored"; }
    catch (Throwable t) { return "REFUSED(" + t.getClass().getSimpleName() + ")"; }
  }
  static String row(Database db, long ts) {
    try (ResultSet rs = db.query("sql", "SELECT * FROM M WHERE ts=" + ts)) {
      return rs.hasNext() ? rs.next().toJSON().toString() : "none";
    }
  }
  public static void main(String[] a) {
    try (DatabaseFactory f = new DatabaseFactory(a[0] + "/ts")) {
      if (f.exists()) f.open().drop();
      Database db = f.create();
      db.command("sql", "CREATE TIMESERIES TYPE M TIMESTAMP ts FIELDS (i INTEGER, d DOUBLE, s STRING, bo BOOLEAN, b BYTE, l LONG) SHARDS 1");
      String[][] cases = {
        {"SET bo=7", "INSERT INTO M SET ts=%d, i=1, bo=7"},
        {"SET bo=1", "INSERT INTO M SET ts=%d, i=1, bo=1"},
        {"SET bo=0", "INSERT INTO M SET ts=%d, i=1, bo=0"},
        {"SET s=42", "INSERT INTO M SET ts=%d, i=1, s=42"},
        {"SET s=4.25", "INSERT INTO M SET ts=%d, i=1, s=4.25"},
        {"SET s=true", "INSERT INTO M SET ts=%d, i=1, s=true"},
        {"SET i=true", "INSERT INTO M SET ts=%d, i=true"},
        {"SET d='2.5'", "INSERT INTO M SET ts=%d, d='2.5'"},
        {"SET bo='TRUE'", "INSERT INTO M SET ts=%d, bo='TRUE'"},
        {"SET b=300", "INSERT INTO M SET ts=%d, b=300"},
        {"SET l=5 (control)", "INSERT INTO M SET ts=%d, l=5"},
        {"VALUES bo=7", "INSERT INTO M (ts, i, bo) VALUES (%d, 1, 7)"},
        {"VALUES s=42", "INSERT INTO M (ts, i, s) VALUES (%d, 1, 42)"},
        {"CONTENT bo=7", "INSERT INTO M CONTENT {\"ts\":%d,\"i\":1,\"bo\":7}"},
        {"CONTENT s=42", "INSERT INTO M CONTENT {\"ts\":%d,\"i\":1,\"s\":42}"},
        {"full issue repro", "INSERT INTO M SET ts=%d, i=1, d=1, s=42, bo=7"},
      };
      long ts = 7000;
      for (String[] c : cases) {
        ts += 10;
        String r = ins(db, String.format(c[1], ts));
        System.out.println("RESULT " + c[0] + ": " + r + (r.equals("stored") ? " " + row(db, ts) : ""));
      }
      db.close();
    }
  }
}
