// verify-10572: cheap probe of the #10346 claim (a failed statement inside a transaction the caller keeps is undone on its own and the transaction goes on).
// usage: java Tx10346.java DIR. Each shape: 3 committed rows (id 1..3, u 1000..3000, both unique), then begin; INSERT id 10; <failing statement>; INSERT id 11; commit.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class Tx10346 {
  static void res(String s) { System.out.println("RESULT " + s); }
  static String msg(Throwable e) { String m = String.valueOf(e.getMessage()).replace("\n", " "); return e.getClass().getSimpleName() + ": " + (m.length() > 110 ? m.substring(0, 110) + "..." : m); }
  static String rows(Database db) { StringBuilder sb = new StringBuilder(); try (ResultSet rs = db.query("sql", "SELECT id, u FROM Doc ORDER BY id")) { while (rs.hasNext()) { Result r = rs.next(); sb.append(r.<Object>getProperty("id")).append(':').append(r.<Object>getProperty("u")).append(' '); } } return sb.toString().trim(); }
  static void shape(String base, String name, String failing) throws Exception {
    String dir = base + "-" + name;
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      Database db = f.create();
      try {
        db.command("sql", "CREATE DOCUMENT TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.u INTEGER");
        db.command("sql", "CREATE INDEX ON Doc (id) UNIQUE"); db.command("sql", "CREATE INDEX ON Doc (u) UNIQUE");
        db.transaction(() -> { for (int i = 1; i <= 3; i++) db.command("sql", "INSERT INTO Doc SET id = " + i + ", u = " + (i * 1000)); });
        String fail = "no exception", commit = "OK";
        db.begin();
        db.command("sql", "INSERT INTO Doc SET id = 10, u = 10000");
        try { db.command("sql", failing); } catch (Throwable e) { fail = msg(e); }
        try { db.command("sql", "INSERT INTO Doc SET id = 11, u = 11000"); } catch (Throwable e) { commit = "second INSERT refused: " + msg(e); }
        try { db.commit(); } catch (Throwable e) { commit = "commit refused: " + msg(e); try { if (db.isTransactionActive()) db.rollback(); } catch (Throwable e2) { } }
        String chk; try (ResultSet rs = db.command("sql", "CHECK DATABASE")) { Result r = rs.next(); chk = "" + r.getProperty("totalErrors"); }
        res(name + " | failing statement: " + failing + " | its exception: " + fail + " | commit: " + commit + " | rows (id:u) after: " + rows(db) + " | count(*) " + db.countType("Doc", true) + " | CHECK DATABASE totalErrors " + chk);
      } finally { db.close(); }
    }
  }
  public static void main(String[] a) throws Exception {
    res("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    shape(a[0], "dup_insert", "INSERT INTO Doc SET id = 1, u = 5");
    shape(a[0], "multirow_insert", "INSERT INTO Doc (id, u) VALUES (30, 30000), (31, 31000), (1, 5), (32, 32000)");
    shape(a[0], "update_fails_midway", "UPDATE Doc SET u = 77 WHERE id IN [2, 3]");
    shape(a[0], "multirow_insert_conversion_fails", "INSERT INTO Doc (id, u) VALUES (40, 40000), (41, 'abc'), (42, 42000)");
  }
}
